# -*- coding: utf-8 -*-
"""changying/services/arena_self_study.py

超本级自学机制 - 服务层
提供 build_self_study_card(subject, target_kind, target_key, grade, *, db=None, student_id=None) -> dict
三段式卡片：
  ① 概念+易错 (优先 CURATED_STUDY_GUIDES，缺省用节点 name/detail/tags 生成，1-6 年级零空页)
  ② 2 道示范例题 (确定性种子、附 answer/explanation，与正式题池隔离)
  ③ prereqs + 该生 *_node_mastery 未点亮提示
预留 extraResources；grade <= 2 附 ttsText。
"""

from __future__ import annotations

import copy
from typing import Any

from changying.services import arena_grade_profiles as agp
from changying.services import chinese_builtin_map as cbm
from changying.services import chinese_exam_sprints as ces
from changying.services import english_builtin_map as ebm
from changying.services import english_exam_sprints as ees
from changying.services import exam_sprints as mes
from changying.services import math_builtin_map as mbm


# 核心精选自学导引指南，按 (subject, target_key) 精准匹配；未命中则自适应生成兜底
CURATED_STUDY_GUIDES: dict[tuple[str, str], dict[str, Any]] = {
    ("数学", "G5-DEC-01"): {
        "concept": "小数乘法的关键是按整数乘法算出积，再看因数中一共有几位小数，就从积的右边起数出几位点上小数点。",
        "pitfalls": ["乘积末尾有0时，必须先点上小数点，再根据小数的性质去掉末尾的0，切勿颠倒顺序！"],
        "summary": "一算（按整数算）、二数（数小数总位数）、三点（点小数点）、四化简（去末尾0）。",
    },
    ("数学", "G5-GEO-01"): {
        "concept": "平行四边形的面积可以通过割补平移转化成长方形，公式为 S = 底 × 高 (S = ah)。",
        "pitfalls": ["计算面积时，底必须与对应的高相乘，切勿将底与邻边或不对应的高相乘！"],
        "summary": "转化思想：平行四边形沿高剪开平移成矩形，底不变，高不变。",
    },
    ("数学", "G6-M2-1"): {
        "concept": "描述物体位置必须具备三要素：观测点、方向（偏角）和距离。例如“小岛在轮船的北偏东30°方向1000米处”。",
        "pitfalls": [
            "方向说反：搞混观测点（“A在B的…”是以B为观测点，“B在A的…”是以A为观测点）。",
            "偏角量错：北偏东30°是以“正北”为基准向东偏转30°，不要看成东偏北60°或混淆起始边。",
            "相对位置与返程混淆：两物体互为观测点时，距离不变，方向正好完全相反（东↔西，南↔北，偏角角度相同，如北偏东30° ↔ 南偏西30°）。",
        ],
        "summary": "确定位置看三样：观测中心、偏转角度、实际距离；相对观测互看时：距离不变，偏向倒转。",
    },
    ("数学", "G6-M3-2"): {
        "concept": "表示两个比相等的式子叫作比例（如 a:b = c:d）。比例的基本性质：在比例里，两个外项的积等于两个内项的积（a×d = b×c）。解比例就是利用这一性质把比例转化为方程来求解未知项。",
        "pitfalls": [
            "外项与内项看错：写成 a:b = c:d 时，外项是两端的 a 和 d，内项是中间的 b 和 c；写成分数形式 a/b = c/d 时，记住“交叉相乘积相等”。",
            "含分数或小数的比例忘记先化简或统一格式，导致计算过程繁琐出错；建议先交叉相乘，再约分求解。",
            "解出未知数后忘记代回原比例检验左右两边比值是否相等。",
        ],
        "summary": "解比例口诀：两内项积等于两外项积，分数形式交叉乘，转化方程细心算，代入检验保准确。",
    },
    ("数学", "G6-M4-2"): {
        "concept": "分数工程问题的核心是把工作总量看作单位“1”。核心数量关系：工作效率 = 1 ÷ 工作时间；合作效率 = 各自效率之和；合作时间 = 1 ÷ (效率之和)。",
        "pitfalls": [
            "把合修时间错误地计算为两人时间的和或平均数（如 20天 + 30天 = 50天，或除以2得25天，这是绝对错误的！合做必定比任何一人单独做都要快！）。",
            "混淆效率与时间：甲单独做20天，每天完成 1/20；乙单独做30天，每天完成 1/30；合作一天完成 (1/20 + 1/30) = 1/12，两队合修需要 1 ÷ 1/12 = 12天。",
            "受具体修路长度多余数据干扰：不论修路是600米还是1200米，分率推导出的合作天数完全相同。",
        ],
        "summary": "工程问题抓三量：总量设为1、效率是倒数、合作用和除。两队合修天数一定少于任一队的单独天数！",
    },
    ("英语", "G5-EN-01"): {
        "concept": "现在进行时表示现在正在进行的动作，基本结构为：主语 + be动词(am/is/are) + 动词-ing形式。",
        "pitfalls": ["容易遗漏 be 动词，或者写错动词 ing 变化规则（如双写尾字母、去不发音e等）。"],
        "summary": "牢记口诀：进行时，be + ing，动作正在发生中，be 随主语变动型。",
    },
    ("语文", "G5-CN-01"): {
        "concept": "把握文章主要内容：通常抓住时间、地点、人物、起因、经过、结果六要素，或者采用段落大意合并法。",
        "pitfalls": ["切忌流水账抄写全文，抓不住关键词；概括时要语言精炼、要点完整。"],
        "summary": "六要素法与段落大意合并法是梳理叙事类文章脉络的基本工具。",
    },
}


def _resolve_target_info(subject: str, target_kind: str, target_key: str, grade: int) -> dict[str, Any]:
    """根据学科和目标获取对应的元数据（节点/专项对象、名称、详情、标签、前置条件列表）."""
    info: dict[str, Any] = {
        "key": target_key,
        "name": target_key,
        "detail": "",
        "tags": [],
        "prereqs": [],
        "node_keys": [target_key],
    }

    if subject in ("数学", "math"):
        if target_kind == "sprint":
            sp_list = mes.list_sprints(grade)
            sp = next((s for s in sp_list if s.get("slug") == target_key), None)
            if sp:
                info["name"] = sp.get("title") or target_key
                info["detail"] = sp.get("summary") or sp.get("description") or ""
                info["tags"] = [f"专项·{sp.get('grade', grade)}年级", f"{len(sp.get('nodeKeys', []))}个考点"]
                info["node_keys"] = list(sp.get("nodeKeys") or [target_key])
        else:
            m = mbm.get_builtin_math_map(grade)
            all_nodes = mbm.get_all_math_nodes()
            n = next((item for item in m.get("nodes", []) if item.get("key") == target_key), None) or all_nodes.get(target_key)
            if n:
                info["name"] = n.get("name") or target_key
                info["detail"] = n.get("detail") or ""
                info["tags"] = list(n.get("tags") or [])
                info["prereqs"] = list(n.get("prereqs") or [])
                info["node_keys"] = [target_key]

    elif subject in ("英语", "english"):
        if target_kind == "sprint":
            sp_list = ees.list_sprints(grade)
            sp = next((s for s in sp_list if s.get("slug") == target_key), None)
            if sp:
                info["name"] = sp.get("title") or target_key
                info["detail"] = sp.get("summary") or sp.get("description") or ""
                info["tags"] = [f"专项·{sp.get('grade', grade)}年级"]
                info["node_keys"] = list(sp.get("nodeKeys") or [target_key])
        else:
            bp = ebm.get_map_blueprint(grade)
            n = next((item for item in bp.get("nodes", []) if item.get("key") == target_key), None)
            if n:
                info["name"] = n.get("name") or target_key
                info["detail"] = n.get("detail") or ""
                info["tags"] = list(n.get("tags") or [])
                info["prereqs"] = list(n.get("prereqs") or [])
                info["node_keys"] = [target_key]

    elif subject in ("语文", "chinese"):
        if target_kind == "sprint":
            sp_list = ces.list_sprints(grade)
            sp = next((s for s in sp_list if s.get("slug") == target_key), None)
            if sp:
                info["name"] = sp.get("title") or target_key
                info["detail"] = sp.get("summary") or sp.get("description") or ""
                info["tags"] = [f"专项·{sp.get('grade', grade)}年级"]
                info["node_keys"] = list(sp.get("nodeKeys") or [target_key])
        else:
            bp = cbm.get_map_blueprint(grade)
            n = next((item for item in bp.get("nodes", []) if item.get("key") == target_key), None)
            if n:
                info["name"] = n.get("name") or target_key
                info["detail"] = n.get("detail") or ""
                info["tags"] = list(n.get("tags") or [])
                info["prereqs"] = list(n.get("prereqs") or [])
                info["node_keys"] = [target_key]

    return info


def _build_study_guide(subject: str, target_kind: str, target_key: str, grade: int, target_info: dict[str, Any]) -> dict[str, Any]:
    """生成第一部分：概念与易错分析（优先字典，缺省自适应，零空页）."""
    curated = CURATED_STUDY_GUIDES.get((subject, target_key))
    if curated:
        return {
            "concept": curated["concept"],
            "pitfalls": list(curated.get("pitfalls") or []),
            "summary": curated.get("summary") or "",
            "source": "curated",
        }

    name = target_info.get("name") or target_key
    detail = target_info.get("detail") or ""
    tags_str = "、".join(target_info.get("tags") or [])

    concept_parts: list[str] = []
    concept_parts.append(f"【{name}】是{grade}年级{subject}的核心学习要点。")
    if detail:
        concept_parts.append(f"基本内涵：{detail}。")
    else:
        concept_parts.append(f"理解该概念的关键在于掌握基础运算规律与实际情境应用。")
    if tags_str:
        concept_parts.append(f"重点涵盖：{tags_str}。")

    concept_text = "".join(concept_parts)

    pitfalls: list[str] = [
        f"容易混淆概念边界，未看清题目给出的具体约束或单位要求。",
        f"解题时步骤跳跃或审题不清，导致在细节计算或条件转化时出现粗心失误。",
    ]

    summary_text = f"牢记【{name}】的标准解法与转化思想，先审题、明算理、再细心核验。"

    return {
        "concept": concept_text,
        "pitfalls": pitfalls,
        "summary": summary_text,
        "source": "generated",
    }


def _generate_example_questions(subject: str, target_kind: str, target_key: str, target_info: dict[str, Any], count: int = 2) -> list[dict[str, Any]]:
    """生成第二部分：示范例题（确定性种子 seed=99991，附带标准答案与解析，使用 exclude_ids 与正式测试隔离）."""
    seed = 99991
    examples: list[dict[str, Any]] = []
    primary_node = (target_info.get("node_keys") or [target_key])[0]

    try:
        if subject in ("数学", "math"):
            raw_qs = mbm.generate_node_questions(primary_node, count=count, seed=seed)
        elif subject in ("英语", "english"):
            raw_qs = ebm.generate_node_questions(primary_node, count=count, seed=seed)
        elif subject in ("语文", "chinese"):
            raw_qs = cbm.generate_node_questions(primary_node, count=count, seed=seed)
        else:
            raw_qs = []
    except Exception:
        raw_qs = []

    for idx, q in enumerate(raw_qs[:count]):
        item = copy.deepcopy(q)
        item["id"] = f"example:{item.get('id', f'{subject}:{target_key}:{idx}')}"
        item["isExample"] = True
        if not item.get("explanation"):
            item["explanation"] = f"解析：结合【{target_info.get('name', target_key)}】基础知识，通过标准步骤推导可得正确答案为 {item.get('answer', '')}。"
        examples.append(item)

    while len(examples) < count:
        idx = len(examples)
        examples.append({
            "id": f"example:fallback:{subject}:{target_key}:{idx}",
            "isExample": True,
            "nodeKey": primary_node,
            "level": "medium",
            "questionType": "single_choice",
            "text": f"下列关于【{target_info.get('name', target_key)}】的说法中，最准确的是哪一项？",
            "options": [
                f"A. 掌握核心步骤与基本定义是正确解题的关键",
                f"B. 只要盲目套用公式，不需要理解具体题意",
                f"C. 遇到易错点时可以完全忽略条件限制",
                f"D. 解题步骤越简略越好，不需要规范书写",
            ],
            "correctIndex": 0,
            "answer": "A",
            "acceptableAnswers": ["A"],
            "explanation": f"解析：学习【{target_info.get('name', target_key)}】必须扎实理解基本概念与核心解题逻辑，选项A正确。",
            "marks": 2,
        })

    return examples


def _check_prereqs_status(
    subject: str,
    prereqs: list[str],
    db: Any = None,
    student_id: int | None = None,
) -> list[dict[str, Any]]:
    """生成第三部分：前置依赖及学生是否点亮该前置."""
    if not prereqs:
        return []

    mastery_map: dict[str, bool] = {}
    if db is not None and student_id is not None:
        try:
            table_name = "math_node_mastery"
            if subject in ("英语", "english"):
                table_name = "english_node_mastery"
            elif subject in ("语文", "chinese"):
                table_name = "chinese_node_mastery"

            from sqlalchemy import bindparam, text
            stmt = text(
                f"SELECT node_key, best_quiz_rate_pct FROM {table_name} "
                f"WHERE student_id = :sid AND node_key IN :keys"
            ).bindparams(bindparam("keys", expanding=True))
            if hasattr(db, "begin_nested"):
                with db.begin_nested():
                    res = db.execute(stmt, {"sid": student_id, "keys": list(prereqs)}).fetchall()
            else:
                res = db.execute(stmt, {"sid": student_id, "keys": list(prereqs)}).fetchall()
            for row in res:
                mastery_map[str(row[0])] = bool(int(row[1] or 0) >= 80)
        except Exception:
            mastery_map = {}

    out: list[dict[str, Any]] = []
    for pk in prereqs:
        p_name = pk
        if subject in ("数学", "math"):
            n = mbm.get_all_math_nodes().get(pk)
            if n:
                p_name = n.get("name", pk)
        is_lit = mastery_map.get(pk, False)
        out.append({
            "nodeKey": pk,
            "name": p_name,
            "isLit": is_lit,
            "hint": "已点亮，前置基础牢固" if is_lit else "⚠️ 未点亮，超前学习前建议优先复习掌握",
        })
    return out


def build_self_study_card(
    subject: str,
    target_kind: str,
    target_key: str,
    grade: int,
    *,
    db: Any = None,
    student_id: int | None = None,
) -> dict[str, Any]:
    """生成超本级自学三段式卡片."""
    target_info = _resolve_target_info(subject, target_kind, target_key, grade)
    guide = _build_study_guide(subject, target_kind, target_key, grade, target_info)
    examples = _generate_example_questions(subject, target_kind, target_key, target_info, count=2)
    exclude_ids = [ex["id"] for ex in examples]

    prereqs_status = _check_prereqs_status(subject, target_info.get("prereqs", []), db=db, student_id=student_id)
    has_unlit_prereq = any(not p["isLit"] for p in prereqs_status) if prereqs_status else False

    card: dict[str, Any] = {
        "subject": subject,
        "targetKind": target_kind,
        "targetKey": target_key,
        "targetName": target_info.get("name") or target_key,
        "grade": grade,
        "guide": guide,
        "examples": examples,
        "excludeIds": exclude_ids,
        "prereqs": prereqs_status,
        "hasUnlitPrereq": has_unlit_prereq,
        "extraResources": {
            "audioUrl": None,
            "videoUrl": None,
            "handoutUrl": None,
        },
    }

    if grade <= 2:
        tts_lines: list[str] = [
            f"小朋友你好，今天我们一起来自学【{card['targetName']}】。",
            guide.get("concept", ""),
            "这里有两道精选示范小例题，请仔细看一看哦！",
        ]
        card["ttsText"] = " ".join(line for line in tts_lines if line)

    return card
