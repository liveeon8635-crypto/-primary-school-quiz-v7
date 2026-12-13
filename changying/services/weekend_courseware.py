"""Interactive weekend courseware: reviewed templates filled with validated parameters.

AI (or the teacher) only supplies structured parameters; the page code is fixed and reviewed. Nothing
here produces HTML or script from AI output, and playing a courseware in class never calls AI.

rotation  数学·图形旋转：grid, shape points, centre, direction, angle -> original and rotated figure
reading   语文·文本依据：an excerpt of the lesson's own reading text split into sentences, the question,
          supplementary material and a written-explanation prompt; evidence sentences and the reference
          answer stay teacher-only.
clock     数学·钟面指针旋转：start number, direction, angle (multiple of 30°) -> the number the hand points to
steps     通用·分步讲解：the page's own worked example revealed step by step, then the answer; fits any example.
          It may carry one figure drawn by the page (never an image from AI): points on a segment, a program
          flowchart (with up to two branches), a labelled shape, or a small table.

A lesson may have one courseware per slide/example page; the AI picks the best fitting template per page.
"""
from __future__ import annotations

import json
import re
from typing import Any

TEMPLATES = {
    "数学": ("slide", "rotation", "clock", "steps"),
    "语文": ("slide", "reading", "steps"),
    "英语": ("slide", "reading", "steps"),
}
KIND_LABEL = {"rotation": "数学·图形旋转", "reading": "语文·阅读与文本依据", "clock": "数学·钟面指针旋转", "steps": "分步讲解", "slide": "图文幻灯片"}
ANGLES = (90, 180, 270)
LETTERS = "ABCDEF"


def _text(value: Any, limit: int) -> str:
    text = str(value or "")
    # 模型有时会把中文写成字面量转义（白砖），先还原成真正的中文。
    # 只定向替换 \uXXXX，不能对整串用 unicode_escape，否则正常中文会被破坏。
    # 双重转义（\\u84dd）先去掉一层反斜杠，再走同一套还原。
    text = text.replace("\\\\u", "\\u")
    text = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), text)
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text).strip()[:limit]


def _int(value: Any) -> int:
    if isinstance(value, bool):
        raise ValueError("坐标必须是整数")
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError("坐标必须是整数")
    if number != int(number):
        raise ValueError("坐标必须是整数")
    return int(number)


def rotate_point(point: list[int], center: list[int], direction: str, angle: int) -> list[int]:
    """Exact rotation on the grid (y axis pointing up); angle is a multiple of 90."""
    x, y = point[0] - center[0], point[1] - center[1]
    turns = (angle // 90) % 4
    if direction == "ccw":
        turns = (4 - turns) % 4
    for _ in range(turns):          # one clockwise quarter turn: (x, y) -> (y, -x)
        x, y = y, -x
    return [center[0] + x, center[1] + y]


def clean_rotation(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("课件参数格式不正确")
    try:
        width, height = _int(raw.get("width", 10)), _int(raw.get("height", 10))
    except ValueError:
        raise ValueError("网格大小必须是整数")
    if not (6 <= width <= 12 and 6 <= height <= 12):
        raise ValueError("网格大小需在 6—12 格之间")
    points = raw.get("shape")
    if not isinstance(points, list) or not 3 <= len(points) <= 6:
        raise ValueError("原图需要 3—6 个顶点")
    shape = []
    for p in points:
        if not isinstance(p, (list, tuple)) or len(p) != 2:
            raise ValueError("每个顶点需要两个坐标")
        x, y = _int(p[0]), _int(p[1])
        if not (0 <= x <= width and 0 <= y <= height):
            raise ValueError("顶点超出网格")
        shape.append([x, y])
    if len({tuple(p) for p in shape}) != len(shape):
        raise ValueError("顶点不能重复")
    c = raw.get("center")
    if not isinstance(c, (list, tuple)) or len(c) != 2:
        raise ValueError("请给出旋转中心")
    center = [_int(c[0]), _int(c[1])]
    if not (0 <= center[0] <= width and 0 <= center[1] <= height):
        raise ValueError("旋转中心超出网格")
    direction = str(raw.get("direction") or "")
    if direction not in ("cw", "ccw"):
        raise ValueError("旋转方向只能是顺时针或逆时针")
    try:
        angle = _int(raw.get("angle"))
    except ValueError:
        raise ValueError("旋转角度只能是 90°、180° 或 270°")
    if angle not in ANGLES:
        raise ValueError("旋转角度只能是 90°、180° 或 270°")
    rotated = [rotate_point(p, center, direction, angle) for p in shape]
    if any(not (0 <= x <= width and 0 <= y <= height) for x, y in rotated):
        raise ValueError("旋转后的图形超出网格，请调整中心或图形位置")
    steps = [_text(s, 80) for s in (raw.get("steps") or []) if _text(s, 80)][:5]
    return {"title": _text(raw.get("title"), 40) or "图形的旋转", "width": width, "height": height, "shape": shape,
            "center": center, "direction": direction, "angle": angle, "rotated": rotated,
            "steps": steps or ["找准旋转中心", "看清旋转方向", "确定旋转角度", "逐个顶点旋转后连线"],
            "question": _text(raw.get("question"), 200) or "写出旋转后各顶点的坐标，并说明你是怎样确定的。",
            "reference": _text(raw.get("reference"), 1000)}


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", str(text or ""))


def sentences(passage: str) -> list[str]:
    parts = re.findall(r"[^。！？；!?;\n]+[。！？；!?;]?[”」』]?", passage)
    return [p.strip() for p in parts if p.strip()][:60]


def clean_reading(raw: Any, source_text: str) -> dict[str, Any]:
    """The passage must be the lesson's own reading text, word for word (whitespace aside)."""
    if not isinstance(raw, dict):
        raise ValueError("课件参数格式不正确")
    passage = _text(raw.get("passage"), 3000)
    if len(_squash(passage)) < 40:
        raise ValueError("请从原文中摘取不少于40字的阅读材料")
    if not source_text.strip() or _squash(passage) not in _squash(source_text):
        raise ValueError("阅读材料必须是本课教案原文中的连续段落，不能改写或编造")
    parts = sentences(passage)
    if len(parts) < 2:
        raise ValueError("阅读材料至少需要两句")
    evidence = sorted({_int(i) for i in (raw.get("evidence") or [])})
    if not evidence or any(not 0 <= i < len(parts) for i in evidence):
        raise ValueError("请在原文中选出至少一句文本依据")
    question = _text(raw.get("question"), 200)
    if not question:
        raise ValueError("请填写阅读问题")
    return {"title": _text(raw.get("title"), 40) or "找文本依据", "passage": passage, "sentences": parts, "question": question,
            "evidence": evidence, "material": _text(raw.get("material"), 600),
            "writingPrompt": _text(raw.get("writingPrompt"), 200) or "摘录你找到的原文依据，再用自己的话写出解释。",
            "reference": _text(raw.get("reference"), 1000)}


def clock_end(start: int, direction: str, angle: int) -> int:
    turns = (angle // 30) * (1 if direction == "cw" else -1)
    return (start - 1 + turns) % 12 + 1


def clean_clock(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("课件参数格式不正确")
    try:
        start, angle = _int(raw.get("start")), _int(raw.get("angle"))
    except ValueError:
        raise ValueError("起始数字和角度必须是整数")
    if not 1 <= start <= 12:
        raise ValueError("起始数字需在 1—12 之间")
    if angle % 30 or not 30 <= angle <= 360:
        raise ValueError("钟面旋转角度需是 30° 的整数倍（30°—360°）")
    direction = str(raw.get("direction") or "")
    if direction not in ("cw", "ccw"):
        raise ValueError("旋转方向只能是顺时针或逆时针")
    steps = [_text(s, 80) for s in (raw.get("steps") or []) if _text(s, 80)][:5]
    return {"title": _text(raw.get("title"), 40) or "钟面上的旋转", "start": start, "direction": direction, "angle": angle,
            "end": clock_end(start, direction, angle),
            "steps": steps or ["钟面一圈 360°，每两个数字之间 30°", "看清旋转方向", "算出转过几个大格"],
            "question": _text(raw.get("question"), 200) or "指针旋转后指向数字几？写出你的想法。", "reference": _text(raw.get("reference"), 1000)}


FIGURE_SHAPES = {"rectangle": "长方形", "square": "正方形", "triangle": "三角形", "parallelogram": "平行四边形", "trapezoid": "梯形"}
SHAPE_SIDES = ("top", "bottom", "left", "right", "height")


def _boxes(raw: Any, least: int) -> list[str]:
    boxes = [_text(b, 14) for b in (raw if isinstance(raw, list) else []) if _text(b, 14)]
    if not least <= len(boxes) <= 7:
        raise ValueError(f"程序图每一行需要 {least}—7 个框")
    return boxes


def clean_figure(raw: Any) -> dict[str, Any]:
    """One figure for a worked example, as data only; {} when there is none."""
    if raw in (None, {}, ""):
        return {}
    if not isinstance(raw, dict):
        raise ValueError("图示格式不正确")
    kind = str(raw.get("type") or "")
    if kind == "uploaded_image":
        url = str(raw.get("data_url") or "")
        if len(url) > 700000 or not re.fullmatch(r"data:image/(?:jpeg|png);base64,[A-Za-z0-9+/]+={0,2}", url):
            raise ValueError("原卷图片格式不正确")
        return {"type": "uploaded_image", "data_url": url, "alt": _text(raw.get("alt"), 80) or "原卷插图"}
    if kind == "segment":
        points, seen = [], set()
        for p in raw.get("points") if isinstance(raw.get("points"), list) else []:
            if not isinstance(p, dict):
                raise ValueError("线段上的点需要名称和位置")
            name = _text(p.get("name"), 3)
            try:
                at = float(p.get("at"))
            except (TypeError, ValueError):
                raise ValueError(f"点 {name or '?'} 的位置必须是数")
            if not name or name in seen or not 0 <= at <= 1000:
                raise ValueError("线段上的点名称不能为空或重复，位置在 0—1000 之间")
            seen.add(name)
            points.append({"name": name, "at": at})
        if not 2 <= len(points) <= 8:
            raise ValueError("线段图需要 2—8 个点")
        points.sort(key=lambda p: p["at"])
        if points[0]["at"] == points[-1]["at"]:
            raise ValueError("线段图的点不能都在同一位置")
        marks = []
        for m in (raw.get("marks") if isinstance(raw.get("marks"), list) else [])[:6]:
            if not isinstance(m, dict):
                continue
            a, b, label = _text(m.get("from"), 3), _text(m.get("to"), 3), _text(m.get("label"), 12)
            if a not in seen or b not in seen or a == b or not label:
                raise ValueError("线段标注需要两个已有的点和文字")
            marks.append({"from": a, "to": b, "label": label})
        return {"type": "segment", "points": points, "marks": marks}
    if kind == "flow":
        branches = []
        for br in (raw.get("branches") if isinstance(raw.get("branches"), list) else [])[:2]:
            if not isinstance(br, dict) or not _text(br.get("when"), 16):
                raise ValueError("程序图的分支需要写条件")
            branches.append({"when": _text(br.get("when"), 16), "boxes": _boxes(br.get("boxes"), 1)})
        if len(branches) == 1:
            raise ValueError("分支程序需要两种情况")
        return {"type": "flow", "boxes": _boxes(raw.get("boxes"), 1 if branches else 2), "branches": branches}
    if kind == "shape":
        shape = str(raw.get("shape") or "")
        if shape not in FIGURE_SHAPES:
            raise ValueError("图形只能是长方形、正方形、三角形、平行四边形或梯形")
        labels = raw.get("labels") if isinstance(raw.get("labels"), dict) else {}
        return {"type": "shape", "shape": shape, "labels": {k: _text(labels.get(k), 12) for k in SHAPE_SIDES if _text(labels.get(k), 12)}}
    if kind == "obtuse_triangle_height":
        # 钝角三角形画高：高落在底边的延长线上，图上要标垂足。
        values = []
        for key in ("base", "side", "height"):
            value = raw.get(key)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError("钝角三角形画高图的底、斜边和高必须是数字")
            values.append(float(value))
        base, side, height = values
        if not 0 < base <= 100 or not 0 < side <= 100 or not 0 < height <= 100:
            raise ValueError("钝角三角形画高图的底、斜边和高都要大于0且不超过100")
        if side <= base / 2:
            raise ValueError("钝角三角形画高图的斜边要比底边的一半长，否则画不出这个三角形")
        unit = _text(raw.get("unit", "cm"), 4) or "cm"
        if unit not in ("cm", "厘米"):
            raise ValueError("钝角三角形画高图的单位只能写 cm 或 厘米")
        return {"type": "obtuse_triangle_height", "base": base, "side": side, "height": height, "unit": unit}
    if kind == "equal_base_height":
        try:
            base, height = float(raw.get("base")), float(raw.get("height"))
        except (TypeError, ValueError):
            raise ValueError("平行四边形的底和高必须是数")
        if not 0 < base <= 1000 or not 0 < height <= 1000:
            raise ValueError("平行四边形的底和高超出可用范围")
        return {"type": kind, "base": base, "height": height}
    if kind == "parallelogram_thirds":
        try:
            parts, total = _int(raw.get("parts")), float(raw.get("totalArea"))
        except (TypeError, ValueError):
            raise ValueError("分割图需要三等分和有效的原面积")
        if parts != 3 or not 0 < total <= 1_000_000:
            raise ValueError("分割图只支持面积有效的三等分")
        return {"type": kind, "parts": parts, "totalArea": total}
    if kind == "parallelogram_methods":
        # Deterministic SVG generated by the client from a reviewed exercise.
        # No model-supplied image link or external network resource is trusted.
        return {"type": "parallelogram_methods"}
    if kind == "calendar_compare":
        return {"type": "calendar_compare"}
    if kind == "table":
        rows = [[_text(c, 10) for c in r[:8]] for r in (raw.get("rows") if isinstance(raw.get("rows"), list) else [])[:8]
                if isinstance(r, list) and any(_text(c, 10) for c in r)]
        if len(rows) < 2 or len({len(r) for r in rows}) != 1 or len(rows[0]) < 2:
            raise ValueError("表格需要至少 2 行、2 列，并且每行格数相同")
        result = {"type": "table", "rows": rows}
        if raw.get("nineGrid") is True:
            if len(rows) != 3 or any(len(row) != 3 for row in rows):
                raise ValueError("九宫格必须是3行3列")
            result["reveal"] = False
            result["nineGrid"] = True
            try:
                total = _int(raw.get("targetSum")) if raw.get("targetSum") is not None else None
                center = _int(raw.get("center")) if raw.get("center") is not None else None
            except ValueError:
                raise ValueError("九宫格目标和与中心数必须是整数")
            if total is not None and (total <= 0 or total > 1_000_000):
                raise ValueError("九宫格目标和超出可用范围")
            if center is not None and (center <= 0 or center > 100_000):
                raise ValueError("九宫格中心数超出可用范围")
            if total is not None and center is not None and total != 9 * center:
                raise ValueError("九宫格目标和必须是中心数的9倍")
            result["targetSum"] = total
            result["center"] = center
        elif raw.get("reveal") is False:
            result["reveal"] = False
        return result
    if kind == "seating_pattern":
        try:
            sample_counts = [_int(v) for v in raw.get("sampleCounts", [])]
        except (TypeError, ValueError):
            raise ValueError("方桌人数样例必须是整数")
        if not 2 <= len(sample_counts) <= 4 or sample_counts[0] != 8 or any(
                sample_counts[i] - sample_counts[i - 1] != 4 for i in range(1, len(sample_counts))):
            raise ValueError("方桌图需从 1 张桌 8 人开始，每增加 1 张桌增加 4 人")
        return {"type": "seating_pattern", "sampleCounts": sample_counts}
    if kind == "alternating_triangle":
        try:
            rows = _int(raw.get("rows", 6))
        except ValueError:
            raise ValueError("棋子三角形层数必须是整数")
        symbol = _text(raw.get("differenceSymbol", "m"), 1) or "m"
        if rows < 4 or rows > 8 or rows % 2:
            raise ValueError("棋子三角形示意层数需为 4、6 或 8 层")
        if not re.fullmatch(r"[A-Za-z]", symbol):
            raise ValueError("黑白棋子差值只能使用一个英文字母")
        return {"type": "alternating_triangle", "rows": rows, "differenceSymbol": symbol}
    if kind == "running_track":
        try:
            fast = _int(raw.get("fastSpeed"))
            slow = _int(raw.get("slowSpeed"))
        except ValueError:
            raise ValueError("跑步速度必须是整数")
        if not 1 <= slow < fast <= 1000:
            raise ValueError("跑道题需满足 1—1000 的整数速度，且快者速度大于慢者")
        distance_symbol = _text(raw.get("distanceSymbol", "s"), 1) or "s"
        if not re.fullmatch(r"[A-Za-z]", distance_symbol):
            raise ValueError("跑道长度只能使用一个英文字母表示")
        return {"type": "running_track", "fastSpeed": fast, "slowSpeed": slow,
                "distanceSymbol": distance_symbol}
    if kind == "triangular_numbers":
        try:
            terms = [_int(v) for v in raw.get("terms", [1, 3, 6, 10, 15])]
            target_term = _int(raw.get("targetTerm", 10))
        except (TypeError, ValueError):
            raise ValueError("三角形数样例必须是整数")
        if not 3 <= len(terms) <= 6 or any(value != i * (i + 1) // 2 for i, value in enumerate(terms, 1)):
            raise ValueError("三角形数样例必须从 1、3、6、10、15…按规律递增")
        if not 2 <= target_term <= 100:
            raise ValueError("要计算的项数需在 2—100 之间")
        return {"type": "triangular_numbers", "terms": terms, "targetTerm": target_term}
    if kind == "hundred_chart_square":
        try:
            top_left = _int(raw.get("topLeftNumber", 45))
        except ValueError:
            raise ValueError("百数表田字格的示意数字必须是整数")
        if not 1 <= top_left <= 89 or top_left % 10 == 0:
            raise ValueError("田字格左上角需在百数表第1—9列的1—89之间")
        return {"type": "hundred_chart_square", "topLeftNumber": top_left}
    if kind == "square_sticks_pattern":
        try:
            counts = [_int(v) for v in raw.get("sampleCounts", [4, 7, 10])]
            targets = [_int(v) for v in raw.get("targetSquares", [8, 60])]
            target_sticks = _int(raw.get("targetSticks", 100))
        except (TypeError, ValueError):
            raise ValueError("正方形小棒样例必须是整数")
        if len(counts) != 3 or counts[0] != 4 or any(counts[i] - counts[i - 1] != 3 for i in range(1, 3)):
            raise ValueError("连续正方形小棒图需从4根开始，每增加1个正方形增加3根")
        if len(targets) != 2 or any(not 1 <= n <= 1000 for n in targets) or not 4 <= target_sticks <= 10000:
            raise ValueError("正方形小棒题的目标数量超出范围")
        return {"type": "square_sticks_pattern", "sampleCounts": counts,
                "targetSquares": targets, "targetSticks": target_sticks}
    if kind == "tile_pattern":
        try:
            white = [_int(v) for v in raw.get("whiteCounts", [5, 8])]
            blue = [_int(v) for v in raw.get("blueCounts", [4, 7])]
            target_term = _int(raw.get("targetTerm", 10))
            target_blue = _int(raw.get("targetBlue", 100))
        except (TypeError, ValueError):
            raise ValueError("地砖样例数量必须是整数")
        if len(white) != 2 or len(blue) != 2 or any(not 1 <= n <= 100 for n in white + blue):
            raise ValueError("地砖样例需填写前两幅的白砖、蓝砖数量")
        if white[1] <= white[0] or blue[1] <= blue[0]:
            raise ValueError("两种地砖数量都应逐幅增加")
        if not 1 <= target_term <= 100 or not 1 <= target_blue <= 10000:
            raise ValueError("地砖规律题的目标幅数或砖数超出范围")
        return {"type": "tile_pattern", "whiteCounts": white, "blueCounts": blue,
                "targetTerm": target_term, "targetBlue": target_blue}
    if kind == "calendar_cross":
        try:
            center = _int(raw.get("center"))
            days = _int(raw.get("daysInMonth", 31))
            first_weekday = _int(raw.get("firstWeekday", 0))
            total = _int(raw.get("total"))
        except ValueError:
            raise ValueError("月历十字框参数必须是整数")
        if not 28 <= days <= 31 or not 0 <= first_weekday <= 6:
            raise ValueError("月历天数需为 28—31，首日星期需为 0—6")
        if total <= 0 or total % 5:
            raise ValueError("五数和必须是大于零且能被 5 整除的数")
        if center != total // 5:
            raise ValueError("五数和必须是中心数的 5 倍，请核对题目数据")
        if not 8 <= center <= days - 7:
            raise ValueError("十字框中心日期必须有完整的上一周、下一周和相邻日期")
        if (first_weekday + center - 1) % 7 in (0, 6):
            raise ValueError("十字框中心不能位于星期日或星期六")
        return {"type": "calendar_cross", "center": center, "daysInMonth": days,
                "firstWeekday": first_weekday, "total": total}
    raise ValueError("图示类型无效，请选择线段图、程序图、图形、表格、方桌人数规律图、连续正方形小棒图、钝角三角形画高图或其他专用规律图")


def clean_steps(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("课件参数格式不正确")
    steps, dropped = [], 0
    for value in raw.get("steps") or []:
        step = _text(value, 120)
        # 去掉“（第2步，点下一步显示）”这类模板尾巴，只留下真正的讲解内容。
        step = re.sub(r"[（(]\s*第\s*\d+\s*步\s*[，,、:：]?\s*点下一步显示\s*[）)]", "", step).strip()
        if not step or "点下一步显示" in step:
            dropped += 1
            continue
        # 只有“第1步”“第1步……”这类没有正文的步骤是占位，不能算真实讲解。
        core = step.strip(" \t\r\n。，,、；;：:.…")
        if not core or re.fullmatch(r"第\s*\d+\s*步", core):
            dropped += 1
            continue
        steps.append(step)
    if len(steps) < 2 and dropped:
        raise ValueError("分步讲解需要真实的讲解步骤，不能只写“第1步”“第2步”这样的占位")
    if len(steps) < 2:
        raise ValueError("分步讲解需要 2—6 步")
    if len(steps) > 6:
        raise ValueError("分步讲解需要 2—6 步")
    answer = _text(raw.get("answer"), 200)
    if not answer:
        raise ValueError("请填写例题答案")
    figure = clean_figure(raw.get("figure"))
    if figure.get("type") in ("calendar_compare", "calendar_cross", "seating_pattern", "alternating_triangle", "running_track", "triangular_numbers", "tile_pattern", "square_sticks_pattern", "hundred_chart_square", "obtuse_triangle_height") and len(steps) < 4:
        raise ValueError("这类规律题的互动图示需要至少 4 步，才能逐步展示规律和结论")
    frames = raw.get("stepFigures") or []
    if not isinstance(frames, list) or (frames and len(frames) != len(steps) + 1):
        raise ValueError("分步图需要初始图和每一步各一张图")
    frames = [clean_figure(frame) for frame in frames]
    if any(frame.get("type") != "uploaded_image" for frame in frames):
        raise ValueError("分步图必须是有效图片")
    return {"title": _text(raw.get("title"), 40) or "分步讲解", "steps": steps, "answer": answer, "stepFigures": frames,
            "problem": _text(raw.get("problem"), 600),        # the example's own question, without its answer (pupils' task)
            "figure": figure, "sourceFigure": clean_figure(raw.get("sourceFigure")),
            "question": _text(raw.get("question"), 200) or "写出解题过程和答案。", "reference": _text(raw.get("reference"), 1000)}


def clean_slide(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("幻灯片参数格式不正确")
    raw_slides = raw.get("slides")
    if not isinstance(raw_slides, list) or not 1 <= len(raw_slides) <= 12:
        raise ValueError("幻灯片需要 1—12 页")
    slides: list[dict[str, Any]] = []
    for item in raw_slides:
        if not isinstance(item, dict):
            raise ValueError("每页幻灯片必须是对象")
        heading = _text(item.get("heading"), 80)
        body_raw = item.get("body") or []
        if isinstance(body_raw, str):
            body_raw = [x.strip() for x in body_raw.splitlines() if x.strip()]
        body = [_text(x, 500) for x in body_raw if _text(x, 500)][:12]
        layout = str(item.get("layout") or "standard").strip()
        if layout not in ("standard", "cover", "scene", "reading", "characters", "plot", "cards", "steps", "compare"):
            layout = "standard"
        cards_raw = item.get("cards") or []
        cards = []
        if isinstance(cards_raw, list):
            for c in cards_raw[:4]:
                if isinstance(c, dict):
                    ct, ctag, cx = _text(c.get("title"), 60), _text(c.get("tag"), 30), _text(c.get("text"), 320)
                    if ct or cx:
                        cards.append({"title": ct, "tag": ctag, "text": cx})
        steps_raw = item.get("steps") or []
        steps = []
        if isinstance(steps_raw, list):
            for s in steps_raw[:5]:
                if isinstance(s, dict):
                    sl, sd = _text(s.get("label"), 40), _text(s.get("desc"), 220)
                    if sl or sd:
                        steps.append({"label": sl, "desc": sd})
        qa_raw = item.get("qa") or []
        qa = []
        if isinstance(qa_raw, list):
            for q in qa_raw[:4]:
                if isinstance(q, dict):
                    qq, qans = _text(q.get("q"), 260), _text(q.get("a"), 450)
                    if qq:
                        qa.append({"q": qq, "a": qans})
        chars_raw = item.get("characters") or []
        characters = []
        if isinstance(chars_raw, list):
            for ch in chars_raw[:4]:
                if isinstance(ch, dict):
                    cname = _text(ch.get("name"), 30)
                    crole = _text(ch.get("role"), 30)
                    ctraits = [_text(t, 20) for t in (ch.get("traits") or []) if _text(t, 20)][:4]
                    cdetails = _text(ch.get("details"), 320)
                    cemotion = _text(ch.get("emotion"), 200)
                    if cname or cdetails or cemotion:
                        characters.append({
                            "name": cname,
                            "role": crole,
                            "traits": ctraits,
                            "details": cdetails,
                            "emotion": cemotion,
                        })
        plot_raw = item.get("plot") or []
        plot = []
        if isinstance(plot_raw, list):
            for pl in plot_raw[:5]:
                if isinstance(pl, dict):
                    pst = _text(pl.get("stage"), 24)
                    psc = _text(pl.get("scene"), 40)
                    pev = _text(pl.get("event"), 240)
                    pfl = _text(pl.get("feeling"), 80)
                    if pst or psc or pev:
                        plot.append({"stage": pst, "scene": psc, "event": pev, "feeling": pfl})
        figure = item.get("figure")
        if isinstance(figure, dict) and figure.get("type") == "image":
            figure = {**figure, "type": "uploaded_image"}
        fig_cleaned = clean_figure(figure) if figure else {}
        gallery_raw = item.get("gallery") or []
        gallery = []
        if isinstance(gallery_raw, list):
            for g in gallery_raw[:3]:
                if isinstance(g, dict) and g.get("data_url"):
                    g_caption = _text(g.get("caption"), 80)
                    g_alt = _text(g.get("alt") or g_caption, 80) or "课文插图"
                    g_fig = clean_figure({"type": "uploaded_image", "data_url": g.get("data_url"), "alt": g_alt})
                    gallery.append({"data_url": g_fig["data_url"], "caption": g_caption, "alt": g_fig["alt"]})
        audio_scenes_raw = item.get("audioScenes") or []
        audio_scenes: list[dict[str, Any]] = []
        if isinstance(audio_scenes_raw, list):
            for sc in audio_scenes_raw[:6]:
                if isinstance(sc, dict) and sc.get("data_url"):
                    sc_caption = _text(sc.get("caption"), 120)
                    sc_label = _text(sc.get("label"), 32)
                    sc_alt = _text(sc.get("alt") or sc_caption or sc_label, 80) or "课文插图"
                    sc_fig = clean_figure({"type": "uploaded_image", "data_url": sc.get("data_url"), "alt": sc_alt})
                    try:
                        at_val = float(sc.get("at", 0))
                    except (TypeError, ValueError):
                        at_val = 0.0
                    at_val = round(max(0.0, min(3600.0, at_val)), 1) if at_val == at_val else 0.0
                    sc_entry: dict[str, Any] = {
                        "at": at_val,
                        "data_url": sc_fig["data_url"],
                        "caption": sc_caption,
                        "alt": sc_fig["alt"],
                        "label": sc_label,
                    }
                    para_idx = sc.get("paraIndex")
                    if isinstance(para_idx, int) and not isinstance(para_idx, bool) and para_idx >= 0:
                        sc_entry["paraIndex"] = int(para_idx)
                    audio_scenes.append(sc_entry)
            audio_scenes.sort(key=lambda s: float(s["at"]))
        if not heading and not body and not cards and not steps and not qa and not characters and not plot and not fig_cleaned and not gallery and not audio_scenes:
            raise ValueError("每页幻灯片至少需要标题或正文")
        audio_url = str(item.get("audioUrl") or "").strip()
        if audio_url and not (
            audio_url.startswith(("https://", "http://", "/"))
            or re.fullmatch(r"data:audio/(?:mpeg|mp3|ogg|wav|webm);base64,[A-Za-z0-9+/]+={0,2}", audio_url)
        ):
            raise ValueError("音频链接格式不正确")
        if len(audio_url) > 1800000:
            raise ValueError("音频数据过大，请改用音频链接或压缩后上传")
        slide_obj: dict[str, Any] = {
            "layout": layout,
            "badge": _text(item.get("badge"), 40),
            "heading": heading or "幻灯片",
            "subtitle": _text(item.get("subtitle"), 120),
            "caption": _text(item.get("caption"), 120),
            "body": body,
            "characters": characters,
            "plot": plot,
            "cards": cards,
            "steps": steps,
            "qa": qa,
            "highlight": _text(item.get("highlight"), 360),
            "audioLabel": _text(item.get("audioLabel"), 80),
            "audioUrl": audio_url,
            "audioText": _text(item.get("audioText"), 2000),
            "figure": fig_cleaned,
            "gallery": gallery,
            "audioScenes": audio_scenes,
        }
        slides.append(slide_obj)
    return {
        "title": _text(raw.get("title"), 60) or "图文幻灯片",
        "slides": slides,
        "teacherNotes": _text(raw.get("teacherNotes"), 400),
    }


def clean(kind: str, raw: Any, source_text: str = "") -> dict[str, Any]:
    if kind == "rotation":
        return clean_rotation(raw)
    if kind == "reading":
        return clean_reading(raw, source_text)
    if kind == "clock":
        return clean_clock(raw)
    if kind == "slide":
        return clean_slide(raw)
    if kind == "steps":
        result = clean_steps(raw)
        source_problem = str(raw.get('sourceProblem') or '') if isinstance(raw, dict) else ''
        if source_problem:
            from changying.services.weekend_presentation import literal_numbered_questions
            if len(source_problem) > 2000 or not any(source_problem in q for q in literal_numbered_questions(source_text)):
                raise ValueError('原题与教案原文不一致，请重新核对')
            result['sourceProblem'] = source_problem
        return result
    raise ValueError("没有这种课件模板")


def public_params(kind: str, params: dict[str, Any]) -> dict[str, Any]:
    """What the classroom screen receives: no reference answer, no evidence key."""
    if kind == "slide":
        cleaned = {k: v for k, v in params.items() if k != "teacherNotes"}
        if isinstance(cleaned.get("slides"), list):
            cleaned["slides"] = [
                {k: v for k, v in sl.items() if k != "audioText"} if isinstance(sl, dict) else sl
                for sl in cleaned["slides"]
            ]
        return cleaned
    hidden = {"reference", "evidence"} if kind == "reading" else {"reference"}
    return {k: v for k, v in params.items() if k not in hidden}


def clean_view(kind: str, params: dict[str, Any], raw: Any) -> dict[str, Any]:
    """The teacher's live screen state; small, validated, no AI."""
    raw = raw if isinstance(raw, dict) else {}
    if kind == "slide":
        slides = params.get("slides") or [{}]
        try:
            idx = _int(raw.get("slideIndex", 0))
        except ValueError:
            idx = 0
        qa_open = []
        if isinstance(raw.get("qaOpen"), list):
            qa_open = sorted({int(x) for x in raw["qaOpen"] if isinstance(x, int) and not isinstance(x, bool) and 0 <= x < 10})
        return {"slideIndex": max(0, min(len(slides) - 1, idx)), "audioPlaying": bool(raw.get("audioPlaying")), "qaOpen": qa_open}
    try:
        angle, step = _int(raw.get("angle", 0)), _int(raw.get("step", 0))
    except ValueError:
        angle, step = 0, 0
    if kind == "rotation":
        return {"angle": max(0, min(int(params["angle"]), angle)), "showOriginal": bool(raw.get("showOriginal", True)),
                "showResult": bool(raw.get("showResult")), "showCenter": bool(raw.get("showCenter", True)),
                "step": max(0, min(len(params["steps"]), step))}
    if kind == "clock":
        return {"angle": max(0, min(int(params["angle"]), angle)), "showResult": bool(raw.get("showResult")),
                "step": max(0, min(len(params["steps"]), step))}
    if kind == "steps":
        state = {"step": max(0, min(len(params["steps"]), step)), "showAnswer": bool(raw.get("showAnswer"))}
        if params.get("figure", {}).get("type") == "calendar_compare":
            choice = raw.get("calendarChoice", "A")
            state["calendarChoice"] = choice if choice in ("A", "B", "C", "D") else "A"
            state["calendarFeedback"] = bool(raw.get("calendarFeedback"))
        return state
    count = len(params["sentences"])
    marks = []
    for i in raw.get("highlight") or []:
        try:
            i = _int(i)
        except ValueError:
            continue
        if 0 <= i < count and i not in marks:
            marks.append(i)
    return {"highlight": marks[:20], "showMaterial": bool(raw.get("showMaterial")), "showPrompt": bool(raw.get("showPrompt"))}


def written_question(kind: str, params: dict[str, Any], page_text: str = "") -> tuple[str, str]:
    """The pupils' task for the existing written answer flow (text/photo, teacher-reviewed)."""
    if kind == "slide":
        raise ValueError("图文幻灯片不是作答题，请另行配置并审核阅读或写作任务")
    if kind == "clock":
        way = "顺时针" if params["direction"] == "cw" else "逆时针"
        stem = f"钟面上的指针从数字 {params['start']} 出发，{way}旋转 {params['angle']}°。\n\n{params['question']}"
        return stem, f"指向数字 {params['end']}。" + (f"\n{params['reference']}" if params["reference"] else "")
    if kind == "steps":
        # Never the board page itself: worked-example pages often carry their answer.
        if not params.get("problem"):
            raise ValueError("要生成学生作答题，请先填写这道例题的题目原文（不含答案）")
        stem = params["problem"] + "\n\n" + params["question"]
        reference = "；".join(params["steps"]) + f"\n答案：{params['answer']}" + (f"\n{params['reference']}" if params["reference"] else "")
        return stem, reference
    if kind == "rotation":
        names = LETTERS[: len(params["shape"])]
        points = "、".join(f"{n}({x},{y})" for n, (x, y) in zip(names, params["shape"]))
        cx, cy = params["center"]
        way = "顺时针" if params["direction"] == "cw" else "逆时针"
        on = next((n for n, p in zip(names, params["shape"]) if p == params["center"]), "")
        center = f"点 {on}" if on else f"点 O({cx},{cy})"
        stem = (f"在 {params['width']}×{params['height']} 的方格纸上，图形顶点为 {points}。"
                f"把图形绕{center} {way}旋转 {params['angle']}°。\n\n{params['question']}")
        result = "、".join(f"{n}′({x},{y})" for n, (x, y) in zip(names, params["rotated"]))
        reference = f"旋转后顶点：{result}。" + (f"\n{params['reference']}" if params["reference"] else "")
        return stem, reference
    material = f"\n\n补充资料：{params['material']}" if params["material"] else ""
    stem = f"{params['passage']}{material}\n\n{params['question']}{params['writingPrompt']}"
    evidence = "；".join(params["sentences"][i] for i in params["evidence"])
    reference = f"文本依据：{evidence}" + (f"\n{params['reference']}" if params["reference"] else "")
    return stem, reference


def generation_prompt(subject: str, lesson: dict[str, Any]) -> str:
    """Build a source-grounded prompt for a lesson page or a whole lesson stage."""
    try:
        stage_no = int(lesson.get("stageNo") or 0)
    except (TypeError, ValueError):
        stage_no = 0
    activity_stage = subject == "数学" and stage_no not in (0, 3)
    if subject == "数学" and stage_no == 3:
        kinds = ["steps"]
    elif activity_stage:
        kinds = ["slide"]
    else:
        kinds = [k for k in TEMPLATES[subject] if k != "reading" or lesson.get("sourceText", "").strip()]
    spec = {
        "rotation": '方格中的图形旋转（顶点、旋转中心、方向、90/180/270°）：{"template":"rotation","title":"","width":10,"height":10,'
                    '"shape":[[2,2],[5,2],[2,4]],"center":[2,2],"direction":"cw或ccw","angle":90,"steps":["讲解步骤"],"question":"","reference":""}'
                    '；width/height 6—12，坐标为整数且 y 轴向上，旋转后必须仍在网格内。',
        "clock": '钟面指针旋转（从某个数字出发，顺/逆时针转 30° 的整数倍）：{"template":"clock","title":"","start":2,"direction":"cw或ccw",'
                 '"angle":120,"steps":["讲解步骤"],"question":"","reference":""}；一道例题有多个小问时，选第一个小问的数据。',
        "reading": '阅读找文本依据：{"template":"reading","title":"","passage":"从本课原文原样摘取的连续段落（40—600字）","question":"",'
                   '"evidence":[作为依据的句子序号，从0开始],"material":"不超过150字的确定常识，可留空","writingPrompt":"","reference":""}',
        "slide": '图文幻灯片：{"template":"slide","title":"","slides":[{"heading":"页标题","body":["正文段落"],"highlight":"重点或答题模板","audioText":"本页朗读稿"}]}',
        "steps": '分步讲解（任何例题都可用）：{"template":"steps","title":"","problem":"这一页例题的题目原文，不含答案","steps":["先观察哪些条件？","怎样比较/操作？","怎样表示规律？","怎样检验结果？"],'
                 '"answer":"本题答案","figure":{},"question":"学生书面作答的要求","reference":""}；必须写真实讲解内容，禁止只写“第1步”“第2步”这类占位；2—6 步，每步不超过60字，严格按这一页的题目和数据讲解。'
                 '题目里有线段和点、计算程序、图形或数表时，必须用 figure 画出题目给出的条件（只画已知条件，不画答案）：'
                 '线段图 {"type":"segment","points":[{"name":"A","at":0},{"name":"C","at":3},{"name":"B","at":6}],"marks":[{"from":"A","to":"B","label":"x"}]}'
                 '（at 是点在线段上的位置，按题意取大致比例）；'
                 '程序图 {"type":"flow","boxes":["输入 a","÷ 0.5","+ b","输出"]}，分两种情况的程序写 {"type":"flow","boxes":["输入 n"],'
                 '"branches":[{"when":"n 是单数","boxes":["2n + 4"]},{"when":"n 是双数","boxes":["n² + 2"]}]}；'
                 '图形 {"type":"shape","shape":"rectangle|square|triangle|parallelogram|trapezoid","labels":{"top":"a cm","left":"b cm","height":""}}；'
                 '数表 {"type":"table","rows":[["n","1","2","3"],["结果","6","8","10"]]}。没有这类条件时 figure 写 {}。',
    }
    spec["steps"] += ('月历十字框 {"type":"calendar_cross","center":18,"daysInMonth":31,"firstWeekday":0,"total":90}。'
                      'firstWeekday：0=周日，6=周六；中心不能在周末。按题意确定中心和总和；此图为关系示意，不代表真实年月。'
                      '必须讲4步以上：定位中心、看左右差1、看上下差7、列五数和/代入。'
                      '方桌拼接人数规律题必须用 {"type":"seating_pattern","sampleCounts":[8,12,16]}，方桌每排相连，1张8人、每加1张增加4人；图中展示对应桌数的俯视图和外圈座位点，不要只给数表。'
                      '黑白棋子按层交替排成三角形、黑比白多 m 颗时必须用 {"type":"alternating_triangle","rows":6,"differenceSymbol":"m"}；首层白色，偶数层黑色，画 4/6/8 个示意层，逐层显现，最后突出每两层黑比白多1颗、总层数为2m；不能用静态颜色表代替。'
                      '同向环形跑道追及题必须用 {"type":"running_track","fastSpeed":180,"slowSpeed":140,"distanceSymbol":"s"}；画环形跑道、两个不同颜色的跑者和方向箭头，逐步展示每分钟相差的路程，最后说明追一圈需要 s/(快者速度-慢者速度) 分钟；原题图只能折叠作对照，不能代替互动示意图。'
                      '三角形数规律（1、3、6、10、15…）必须用 {"type":"triangular_numbers","terms":[1,3,6,10,15],"targetTerm":10}；逐步加出点阵三角形，并在最后一步把两份相同的三角形拼成 n 行、每行 n+1 个点的长方形，推导 n(n+1)/2；若题目问第10个，明确计算为55。'
                      '地砖颜色/数量规律必须用 {"type":"tile_pattern","whiteCounts":[5,8],"blueCounts":[4,7],"targetTerm":10,"targetBlue":100}；将前两幅按白砖和蓝砖分别画成方块阵列，逐步展示每幅增加的数量、通项和代入/反推结果，不能只显示表格或原题图片。'
                      '连续正方形与小棒规律必须用 {"type":"square_sticks_pattern","sampleCounts":[4,7,10],"targetSquares":[8,60],"targetSticks":100}；必须画1、2、3个边长为1的正方形首尾相连图，两个相邻正方形只画一条共用边，逐次高亮新增的3根小棒，并展示4+3(m−1)=3m+1与题目代入结果，不能只显示数表或原题图片。'
                      '百数表田字形方格题必须用 {"type":"hundred_chart_square","topLeftNumber":45}；画出1—100百数表并高亮一个2×2田字格，明确右边相邻数加1、下边相邻数加10。逐步标出左上角n时四格为n、n+1、n+10、n+11，推导四数和4n+22；再改以右下角m为已知，标出左上m−11、右上m−10、左下m−1、右下m，推导4m−22。不得只显示数表、原题图片或空占位步骤。'
                      '钝角三角形画高题必须用 {"type":"obtuse_triangle_height","base":7,"side":15,"height":7.5,"unit":"cm"}；高落在底边的延长线上，要标出垂足，并标清底边、斜边和高的位置。'
                      '所有步骤预览打开后默认显示第1步及对应图示状态；不得把每一步都留作“点下一步显示”的空占位。对长方形周长/面积题用标注边长的图形，并逐步突出对应边、周长路径或面积区域。')
    if activity_stage:
        stage_rules = {
            5: "第5环节必须逐项覆盖教案指定题号，并严格引用对应的已审核原题；不能改题号、漏题或拿其他题替代。\n",
            6: "第6环节只能从给出的已审核题中按教案要求选择，不得自行编题；教案要求运算和可能性时，两类都要引用对应原题并分别呈现。\n",
            7: "第7环节只演示教案规定的订正与巩固流程；没有真实学生错题时不得虚构错题。\n",
        }.get(stage_no, "")
        text = (
            f"你是小学{subject}教师，为周末课第{stage_no}环节制作一组教师预演课件。"
            "只输出 JSON，不要 HTML、代码或 Markdown。只能使用给出的教案和已审核题目；不得另编题目、答案、学生表现或教学事实。\n"
            f"课题：{lesson['title']}\n教学目标：{lesson['coreTarget']}\n"
            f"当前环节：第{stage_no}环节 {lesson.get('stageName') or ''}\n"
            f"环节目标：{lesson.get('stageGoal') or ''}\n"
            "本环节的教案依据与可用原题：\n"
            + str(lesson.get("stageSource") or "")[:7000]
            + "\n"
            "为本环节生成 1—6 张幻灯片。每张只写标题和学生能看到的正文；原题必须逐字引用给出的题干，"
            "不要显示标准答案、评分答案或教师私下建议。资料不足时如实标出待教师补充，不要补造数据。\n"
            + stage_rules
            + "可选模板：\n"
            + "\n".join(f"- {spec[k]}" for k in kinds)
        )
    else:
        text = (
            f"你是小学{subject}教师，为大屏上的一页例题选择一个互动课件模板并填写参数。"
            "只输出 JSON，不要 HTML、代码或 Markdown。\n"
            f"课题：{lesson['title']}\n教学目标：{lesson['coreTarget']}\n"
        )
        if stage_no:
            text += (
                f"当前环节：第{stage_no}环节 {lesson.get('stageName') or ''}\n"
                f"环节目标：{lesson.get('stageGoal') or ''}\n"
            )
        text += (
            "这一页的内容（课件必须演示这一页本身，图形、数据、问题与之一致，不能另换一道题）：\n"
            + lesson.get("pageText", "")[:1500]
            + "\n"
            "可选模板（优先选最贴合的专用模板；都不贴合时选 steps）：\n"
            + "\n".join(f"- {spec[k]}" for k in kinds)
        )
        if lesson.get("stageSource"):
            text += "\n本环节相关教案依据：\n" + str(lesson["stageSource"])[:3000]
    if subject == "数学" and not activity_stage:
        text += (
            "\\n教学引导质量要求：首步只提出观察或操作问题，不得直接公布规律、公式、正确选项或最终答案。"
            "第二步引导学生比较图形的数量/空间关系，第三步让学生自己表示或推导，最后一步安排检验或解释。"
            "图示只展示原题条件，不得把选择题的正确/错误判断表或计算后的最终答案当作初始图示。"
            "选择专业图示应与题意相符；遇到不明确的图形位置、数据、日期，必须保持原题可核对并标为待教师确认，禁止臆造。"
            "不同例题统一上一步/下一步/重来与教师答案隔离的交互节奏；只在适当阶段显示推导。"
        )
    if "reading" in kinds:
        text += "\n本课原文：\n" + lesson["sourceText"][:6000]
    text += "\n图示必须表达题目本身的数量关系；原卷图片只作对照，不要用它代替课件图示。\n"
    return text



