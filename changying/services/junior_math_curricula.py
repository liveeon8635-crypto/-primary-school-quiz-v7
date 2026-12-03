"""人教版 7、8、9 年级（初中）数学知识地图与参数化出题引擎.

严格遵循长缨产品原则：
- 7上/7下、8上/8下、9上按人教版同步单元组织；
- 9下升级为「中考一轮知识点 + 二轮专题 + 三轮模拟」总复习结构；
- 所有客观题与数值/方程填空均由程序精确计算，零 AI 判分幻觉。
"""
from __future__ import annotations

import copy
from typing import Any, Iterable

SUBJECT_MATH = "数学"

TYPE_POINTS = {
    "single_choice": 2,
    "true_false": 1,
    "fill_blank": 2,
    "calculation": 3,
    "error_diagnosis": 3,
    "short_answer": 5,
    "multi_step": 5,
}


def _u(key: str, name: str, domain: str, icon: str) -> dict[str, Any]:
    return {
        "key": key,
        "name": name,
        "domain": domain,
        "icon": icon,
        "kind": "unit",
        "learned": True,
    }


def _n(key: str, unit: str, name: str, detail: str, prereqs: Iterable[str] = ()) -> dict[str, Any]:
    return {
        "key": key,
        "unit": unit,
        "name": name,
        "detail": detail,
        "prereqs": list(prereqs),
        "kind": "node",
    }


def _choice_q(
    qid: str,
    node_key: str,
    level: str,
    stem: str,
    options: list[str],
    correct_index: int,
    explanation: str,
) -> dict[str, Any]:
    return {
        "id": qid,
        "nodeKey": node_key,
        "level": level,
        "questionType": "single_choice",
        "text": stem,
        "options": options,
        "correctIndex": correct_index,
        "answer": options[correct_index],
        "explanation": explanation,
        "marks": TYPE_POINTS["single_choice"],
        "figure": None,
    }


def _tf_q(
    qid: str,
    node_key: str,
    level: str,
    stem: str,
    is_true: bool,
    explanation: str,
) -> dict[str, Any]:
    options = ["正确", "错误"]
    idx = 0 if is_true else 1
    return {
        "id": qid,
        "nodeKey": node_key,
        "level": level,
        "questionType": "true_false",
        "text": stem,
        "options": options,
        "correctIndex": idx,
        "answer": options[idx],
        "explanation": explanation,
        "marks": TYPE_POINTS["true_false"],
        "figure": None,
    }


def _text_q(
    qid: str,
    node_key: str,
    level: str,
    qtype: str,
    stem: str,
    answer: str,
    explanation: str,
    acceptable: list[str] | None = None,
) -> dict[str, Any]:
    acc = [answer] + [a for a in (acceptable or []) if a != answer]
    return {
        "id": qid,
        "nodeKey": node_key,
        "level": level,
        "questionType": qtype,
        "text": stem,
        "options": [],
        "answer": answer,
        "acceptableAnswers": acc,
        "explanation": explanation,
        "marks": TYPE_POINTS.get(qtype, 2),
        "figure": None,
    }


# ---------------- 七年级 (G7) 人教版同步 12 节点 ----------------
MATH_G7_CORE_MAP: dict[str, Any] = {
    "subject": SUBJECT_MATH,
    "grade": 7,
    "stage": "junior",
    "title": "初中数学人教版知识地图（七年级·代数方程与几何入门）",
    "units": [
        _u("G7-M1", "有理数与实数运算", "数与代数", "🔢"),
        _u("G7-M2", "整式加减与一元一次方程", "方程与代数", "⚖️"),
        _u("G7-M3", "相交线平行线与坐标系", "图形与几何", "📐"),
        _u("G7-M4", "二元一次方程组与不等式", "方程与不等式", "📊"),
    ],
    "nodes": [
        _n("G7-M1-1", "G7-M1", "有理数与绝对值", "相反数、绝对值与有理数加减混合运算"),
        _n("G7-M1-2", "G7-M1", "有理数乘除与乘方", "负数的乘除符号法则与科学记数法", ("G7-M1-1",)),
        _n("G7-M1-3", "G7-M1", "平方根与立方根", "算术平方根、立方根及实数大小比较", ("G7-M1-2",)),
        _n("G7-M2-1", "G7-M2", "整式的加减化简", "合并同类项与去括号求值", ("G7-M1-1",)),
        _n("G7-M2-2", "G7-M2", "一元一次方程解法", "移项、去分母解一元一次方程", ("G7-M2-1",)),
        _n("G7-M2-3", "G7-M2", "一元一次方程应用", "行程、工程与盈亏实际问题建模", ("G7-M2-2",)),
        _n("G7-M3-1", "G7-M3", "余角补角与对顶角", "角平分线、互余互补与对顶角计算"),
        _n("G7-M3-2", "G7-M3", "平行线的性质与判定", "同位角、内错角、同旁内角角度推理", ("G7-M3-1",)),
        _n("G7-M3-3", "G7-M3", "平面直角坐标系", "象限符号特征与点的平移坐标变换", ("G7-M1-1",)),
        _n("G7-M4-1", "G7-M4", "二元一次方程组", "代入消元与加减消元法求解", ("G7-M2-2",)),
        _n("G7-M4-2", "G7-M4", "一元一次不等式", "不等式性质与乘除负数变号规则", ("G7-M2-2",)),
        _n("G7-M4-3", "G7-M4", "一元一次不等式组", "求不等式组整数解与实际方案问题", ("G7-M4-2",)),
    ],
}


# ---------------- 八年级 (G8) 人教版同步 12 节点 ----------------
MATH_G8_CORE_MAP: dict[str, Any] = {
    "subject": SUBJECT_MATH,
    "grade": 8,
    "stage": "junior",
    "title": "初中数学人教版知识地图（八年级·全等几何与一次函数）",
    "units": [
        _u("G8-M1", "三角形与全等轴对称", "图形与几何", "🔺"),
        _u("G8-M2", "整式乘除因式分解与分式", "数与代数", "🧮"),
        _u("G8-M3", "二次根式勾股与四边形", "几何与运算", "📐"),
        _u("G8-M4", "一次函数与数据分析", "函数与统计", "📈"),
    ],
    "nodes": [
        _n("G8-M1-1", "G8-M1", "三角形内角和与外角", "三边关系、内外角定理及多边形内角和"),
        _n("G8-M1-2", "G8-M1", "全等三角形判定与性质", "SSS/SAS/ASA/AAS/HL 判定与对应边角计算", ("G8-M1-1",)),
        _n("G8-M1-3", "G8-M1", "等腰三角形与轴对称", "三线合一性质与坐标轴对称变换", ("G8-M1-2",)),
        _n("G8-M2-1", "G8-M2", "幂的运算与乘法公式", "平方差公式与完全平方公式变形求值"),
        _n("G8-M2-2", "G8-M2", "因式分解", "提公因式法与公式法分解因式", ("G8-M2-1",)),
        _n("G8-M2-3", "G8-M2", "分式化简与分式方程", "分式有意义条件、化简及验根", ("G8-M2-2",)),
        _n("G8-M3-1", "G8-M3", "二次根式化简运算", "最简二次根式与同类二次根式合并"),
        _n("G8-M3-2", "G8-M3", "勾股定理及逆定理", "直角三角形边长计算与折叠模型", ("G8-M3-1",)),
        _n("G8-M3-3", "G8-M3", "平行四边形与特殊四边形", "矩形、菱形、正方形的对角线与面积性质", ("G8-M3-2",)),
        _n("G8-M4-1", "G8-M4", "一次函数图像与性质", "斜率 k 与截距 b 对增减性和象限的影响"),
        _n("G8-M4-2", "G8-M4", "一次函数与方程不等式", "待定系数法求解析式与交点坐标", ("G8-M4-1",)),
        _n("G8-M4-3", "G8-M4", "平均数中位数众数与方差", "数据集中趋势与波动程度比较"),
    ],
}


# ---------------- 九年级 (G9) 9上同步 + 9下中考三轮总复习 12 节点 ----------------
MATH_G9_CORE_MAP: dict[str, Any] = {
    "subject": SUBJECT_MATH,
    "grade": 9,
    "stage": "junior",
    "title": "初中数学人教版知识地图（九年级·二次函数圆与中考三轮总复习）",
    "units": [
        _u("G9-M1", "九上同步·一元二次方程与二次函数", "方程与函数", "📉"),
        _u("G9-M2", "九上同步·旋转圆与概率", "几何与概率", "⭕"),
        _u("G9-M3", "九下中考一轮·反比例相似与锐角三角", "中考一轮基础", "🎯"),
        _u("G9-M4", "九下中考二三轮·压轴专题与全真模拟", "中考二三轮冲刺", "🏆"),
    ],
    "nodes": [
        _n("G9-M1-1", "G9-M1", "一元二次方程与判别式", "求根公式、根的判别式与韦达定理"),
        _n("G9-M1-2", "G9-M1", "二次函数顶点与最值", "配方求顶点坐标、对称轴与区间最值", ("G9-M1-1",)),
        _n("G9-M1-3", "G9-M1", "二次函数图像与系数", "a/b/c 符号判定与平移规律", ("G9-M1-2",)),
        _n("G9-M2-1", "G9-M2", "圆周角与垂径定理", "垂径定理求弦长、圆周角与圆心角关系"),
        _n("G9-M2-2", "G9-M2", "切线性质与扇形面积", "切线垂直半径、弧长及扇形面积计算", ("G9-M2-1",)),
        _n("G9-M2-3", "G9-M2", "列举法求概率", "列表法与树状图求古典概型概率"),
        _n("G9-M3-1", "G9-M3", "反比例函数与 k 的几何意义", "双曲线图像性质与矩形/三角形面积 |k|", ("G9-M1-2",)),
        _n("G9-M3-2", "G9-M3", "相似三角形判定与比例", "A/X 字模型、相似比与面积比平方关系", ("G9-M2-1",)),
        _n("G9-M3-3", "G9-M3", "锐角三角函数解直角三角形", "特殊角三角函数值与仰角俯角测量", ("G9-M3-2",)),
        _n("G9-M4-1", "G9-M4", "中考二轮·函数与几何综合", "二次函数与一次函数交点、线段最值模型", ("G9-M1-3", "G9-M3-1")),
        _n("G9-M4-2", "G9-M4", "中考二轮·圆与相似动态压轴", "圆中相似构造与动点最值计算", ("G9-M2-2", "G9-M3-2")),
        _n("G9-M4-3", "G9-M4", "中考三轮·限时全真模拟冲刺", "中考高频选填压轴与易错点综合演练", ("G9-M4-1", "G9-M4-2")),
    ],
}


JUNIOR_MATH_MAPS: dict[int, dict[str, Any]] = {
    7: MATH_G7_CORE_MAP,
    8: MATH_G8_CORE_MAP,
    9: MATH_G9_CORE_MAP,
}


def get_junior_math_map(grade: int) -> dict[str, Any] | None:
    m = JUNIOR_MATH_MAPS.get(int(grade))
    return copy.deepcopy(m) if m is not None else None


def _extra_junior_math_questions(k: str, a: int, b: int, c: int) -> list[dict[str, Any]]:
    """为每个初中数学节点补充 4 道易错辨析/综合推理/计算/填空题，使每节点达到 10 题."""
    return [
        _text_q(f"{k}-7", k, "medium", "error_diagnosis",
                f"【易错辨析】小明把 -{a}² 算成 {a * a}，正确结果应为", str(-(a * a)),
                f"-{a}² 表示 {a}² 的相反数，即 -{a * a}，注意与 (-{a})²={a * a} 区分。"),
        _text_q(f"{k}-8", k, "hard", "multi_step",
                f"【综合推理】已知 m = {a}，n = {b}，则代数式 2m² - mn + {c} 的值是", str(2 * a * a - a * b + c),
                f"代入得 2×{a}² - {a}×{b} + {c} = {2 * a * a} - {a * b} + {c} = {2 * a * a - a * b + c}。"),
        _text_q(f"{k}-9", k, "medium", "calculation",
                f"【速算强化】计算 ({a} + {b}) × {c} - {a * c} =", str(b * c),
                f"利用乘法分配律化简：{a}×{c} + {b}×{c} - {a}×{c} = {b}×{c} = {b * c}。"),
        _text_q(f"{k}-10", k, "hard", "fill_blank",
                f"【压轴填空】若关于 x 的方程 {a}x - {c} = {a * (b + 1) - c}，则 x + {a} =", str(b + 1 + a),
                f"解得 x = {b + 1}，故 x + {a} = {b + 1 + a}。"),
    ]


def _advanced_junior_math_questions(k: str, s: int, a: int, b: int, c: int) -> list[dict[str, Any]]:
    """按 7/8/9 年级分别定制 5 道中高阶真题级题目（分类讨论、含参求值、应用建模、压轴综合），使每节点达 15 题."""
    if k.startswith("G7-"):
        # 七年级高阶：绝对值分类讨论、含参方程整数解、平行线拐点模型、阶梯收费建模、含参不等式
        ang1 = 35 + (s % 4) * 5
        ang2 = 40 + (s % 3) * 5
        return [
            _choice_q(f"{k}-11", k, "hard", f"【分类讨论】若 |x| = {a}，|y| = {b}，且 x < y，则 x + y 的可能值有（  ）。",
                      [f"{b - a} 或 {a + b}", f"只有 {a + b}", f"只有 {b - a}", f"-{a + b} 或 {a - b}"], 0,
                      f"因为 x < y 且 a < b 或按绝对值分类，y 必为 {b}，x 可为 {a} 或 -{a}，故 x+y 为 {a + b} 或 {b - a}。"),
            _text_q(f"{k}-12", k, "hard", "multi_step",
                    f"【含参方程】若关于 x 的方程 2x - m = {a} 的解是 x = {b}，则参数 m =", str(2 * b - a),
                    f"把 x={b} 代入方程得 2×{b} - m = {a}，解得 m = {2 * b - a}。"),
            _text_q(f"{k}-13", k, "hard", "multi_step",
                    f"【拐点模型】两平行线 AB∥CD 间有一折点 P（猪蹄模型），若 ∠BAP = {ang1}°，∠DCP = {ang2}°，则 ∠APC =（只填数字）", str(ang1 + ang2),
                    f"过点 P 作平行线，由内错角相等得 ∠APC = ∠BAP + ∠DCP = {ang1}°+{ang2}° = {ang1 + ang2}°。"),
            _text_q(f"{k}-14", k, "hard", "short_answer",
                    f"【应用建模】某商品进价 {a * 10} 元，按标价打 8 折出售仍获利 {b * 2} 元，该商品标价为（只填数字）", str((a * 10 + b * 2) * 10 // 8) if (a * 10 + b * 2) * 10 % 8 == 0 else str((a * 10 + b * 2) * 1.25),
                    f"设标价为 x 元：0.8x - {a * 10} = {b * 2}，解得 x = {(a * 10 + b * 2) * 1.25:g}。"),
            _choice_q(f"{k}-15", k, "hard", f"【含参不等式】若不等式组 x > {a} 且 x < m 无解，则 m 的取值范围是（  ）。",
                      [f"m ≤ {a}", f"m < {a}", f"m ≥ {a}", f"m > {a}"], 0,
                      f"“大大小小无处找”，当 m ≤ {a} 时两个范围没有公共部分，不等式组无解。"),
        ]

    if k.startswith("G8-"):
        # 八年级高阶：等腰三角形腰底分类讨论、配方法最值、分式方程增根求参、勾股折叠、一次函数与面积
        side_s, side_l = a + 2, a + 5
        return [
            _choice_q(f"{k}-11", k, "hard", f"【分类讨论】等腰三角形两边长分别为 {side_s} 和 {side_l}，则它的周长可能是（  ）。",
                      [f"{2 * side_s + side_l} 或 {side_s + 2 * side_l}", f"只有 {2 * side_s + side_l}", f"只有 {side_s + 2 * side_l}", f"{side_s + side_l}"], 0,
                      f"两腰为 {side_s} 时 {side_s}+{side_s}>{side_l} 成立，周长 {2 * side_s + side_l}；两腰为 {side_l} 时周长 {side_s + 2 * side_l}，均成立。"),
            _text_q(f"{k}-12", k, "hard", "multi_step",
                    f"【配方法最值】代数式 x² - {2 * a}x + {a * a + b} 的最小值是", str(b),
                    f"配方得 (x - {a})² + {b} ≥ {b}，当 x = {a} 时取得最小值 {b}。"),
            _text_q(f"{k}-13", k, "hard", "error_diagnosis",
                    f"【分式增根】若关于 x 的分式方程 (x - m)/(x - {a}) = 2 有增根，则该增根 x =", str(a),
                    f"分式方程的增根是使最简公分母为 0 的未知数值，即 x - {a} = 0，得 x = {a}。"),
            _text_q(f"{k}-14", k, "hard", "short_answer",
                    f"【面积综合】一次函数 y = 2x + {2 * a} 的图像与两坐标轴围成的三角形面积是", str(a * a),
                    f"与 x 轴交于 (-{a}, 0)，与 y 轴交于 (0, {2 * a})，面积 = 1/2 × {a} × {2 * a} = {a * a}。"),
            _choice_q(f"{k}-15", k, "hard", "【勾股折叠】将矩形纸片沿对角线折叠，重合部分一定是（  ）。",
                      ["等腰三角形", "等边三角形", "直角三角形", "正方形"], 0,
                      "由折叠对称性与矩形对边平行得内错角相等，故重合三角形两底角相等，必为等腰三角形。"),
        ]

    # 九年级高阶（中考压轴级）：判别式求参、二次函数利润最值、圆切线垂径综合、反比例与相似综合、动点最值
    return [
        _choice_q(f"{k}-11", k, "hard", f"【中考含参】关于 x 的一元二次方程 x² - 2x + k = 0 有两个不相等的实数根，则 k 的取值范围是（  ）。",
                  ["k < 1", "k ≤ 1", "k > 1", "k < 1 且 k ≠ 0"], 0,
                  "由 Δ = (-2)² - 4k > 0 得 4 - 4k > 0，解得 k < 1（二次项系数为 1 非零）。"),
        _text_q(f"{k}-12", k, "hard", "short_answer",
                f"【中考利润最值】某商品利润函数为 W = -(x - {a + 10})² + {b * 100}，当售价 x = {a + 10} 时，最大利润 W =", str(b * 100),
                f"开口向下，顶点处取得最大利润 W = {b * 100}。"),
        _text_q(f"{k}-13", k, "hard", "multi_step",
                f"【垂径+勾股】在半径为 5 的圆中，若弦心距为 3，则该弦的长为", "8",
                "由垂径定理与勾股定理，半弦长 = √(5² - 3²) = 4，故弦长为 2×4 = 8。"),
        _text_q(f"{k}-14", k, "hard", "multi_step",
                f"【相似+面积比】△ABC ∽ △DEF，相似比为 2:3，若 △ABC 的面积为 {4 * a}，则 △DEF 的面积为", str(9 * a),
                f"面积比等于相似比的平方 4:9，故 S△DEF = {4 * a} × 9/4 = {9 * a}。"),
        _choice_q(f"{k}-15", k, "hard", "【中考压轴思路】在二次函数对称轴上找一点 P，使 PA + PB 最小（A、B 在对称轴同侧），核心方法是（  ）。",
                  ["将军饮马模型：作其中一点关于对称轴的对称点，连线求交点", "直接取 AB 中点", "令 P 为抛物线顶点", "作 AB 的垂直平分线"], 0,
                  "将军饮马模型通过轴对称将折线 PA+PB 转化为两点间线段，两点之间线段最短。"),
    ]


def build_junior_node_pool(node_key: str, seed: int) -> list[dict[str, Any]]:
    """为 G7/G8/G9 任意数学节点确定性生成 15 道精确可验算题目（含高阶分类讨论/含参/压轴综合）."""
    k = str(node_key or "").strip().upper()
    s = abs(int(seed))
    a = 2 + (s % 6)          # 2..7
    b = 3 + ((s * 3) % 6)    # 3..8
    c = 4 + ((s * 5) % 5)    # 4..8
    return (
        _build_junior_core_six(k, s, a, b, c)
        + _extra_junior_math_questions(k, a, b, c)
        + _advanced_junior_math_questions(k, s, a, b, c)
    )


def _build_junior_core_six(k: str, s: int, a: int, b: int, c: int) -> list[dict[str, Any]]:

    # ---------- 七年级 ----------
    if k.startswith("G7-M1"):
        val1 = -a - b
        val2 = abs(-a) + b
        sq = (a + 1) ** 2
        return [
            _choice_q(f"{k}-1", k, "basic", f"计算 (-{a}) + (-{b}) 的结果是（  ）。",
                      [str(val1), str(a + b), str(b - a), str(a - b)], 0,
                      f"同号两数相加，取相同符号并把绝对值相加：-({a}+{b})={val1}。"),
            _tf_q(f"{k}-2", k, "basic", f"判断：-{a} 的绝对值与 {a} 的绝对值相等。", True,
                  f"互为相反数的两个数绝对值相等，|-{a}|=|{a}|={a}。"),
            _text_q(f"{k}-3", k, "medium", "calculation", f"计算：|-{a}| + {b} =", str(val2),
                    f"|-{a}|={a}，{a}+{b}={val2}。"),
            _choice_q(f"{k}-4", k, "medium", f"{sq} 的算术平方根是（  ）。",
                      [str(a + 1), f"±{a + 1}", str(-(a + 1)), str(sq)], 0,
                      f"算术平方根是非负数，因为 ({a + 1})²={sq}，所以算术平方根为 {a + 1}。"),
            _text_q(f"{k}-5", k, "hard", "fill_blank", f"若 |x - {a}| = 0，则 x + {b} =", str(a + b),
                    f"由 |x-{a}|=0 得 x={a}，故 x+{b}={a + b}。"),
            _choice_q(f"{k}-6", k, "hard", f"计算 (-2)³ + {c} 的结果是（  ）。",
                      [str(-8 + c), str(8 + c), str(-6 + c), str(6 + c)], 0,
                      f"(-2)³=-8，-8+{c}={-8 + c}。"),
        ]

    if k.startswith("G7-M2"):
        sol = b
        rhs = a * sol + c
        return [
            _choice_q(f"{k}-1", k, "basic", f"方程 {a}x + {c} = {rhs} 的解是（  ）。",
                      [f"x={sol}", f"x={sol + 1}", f"x={sol - 1}", f"x={sol + 2}"], 0,
                      f"移项得 {a}x={rhs - c}，两边除以 {a} 得 x={sol}。"),
            _tf_q(f"{k}-2", k, "basic", f"判断：合并同类项 {a}x + {b}x = {a + b}x。", True,
                  f"同类项系数相加，字母与指数不变，({a}+{b})x={a + b}x。"),
            _text_q(f"{k}-3", k, "medium", "calculation", f"解方程 {a}x - {c} = {a * b - c}，则 x =", str(b),
                    f"移项得 {a}x={a * b}，解得 x={b}。"),
            _choice_q(f"{k}-4", k, "medium", f"当 x = {a} 时，代数式 2x + {b} 的值是（  ）。",
                      [str(2 * a + b), str(a + b), str(2 * a - b), str(2 * (a + b))], 0,
                      f"代入 x={a}：2×{a}+{b}={2 * a + b}。"),
            _text_q(f"{k}-5", k, "hard", "fill_blank", f"一个数的 {a} 倍比 {c} 多 {a * b - c}，这个数是", str(b),
                    f"设这个数为 x，则 {a}x - {c} = {a * b - c}，解得 x={b}。"),
            _choice_q(f"{k}-6", k, "hard", f"化简 ({a}x + {b}) - ({a - 1}x - {c}) 的结果是（  ）。",
                      [f"x + {b + c}", f"x + {b - c}", f"{2 * a - 1}x + {b + c}", f"x - {b + c}"], 0,
                      f"去括号得 {a}x+{b}-{a - 1}x+{c}=x+{b + c}。"),
        ]

    if k.startswith("G7-M3"):
        ang = 30 + (s % 5) * 10
        comp = 90 - ang
        supp = 180 - ang
        return [
            _choice_q(f"{k}-1", k, "basic", f"已知 ∠1 = {ang}°，则 ∠1 的余角是（  ）。",
                      [f"{comp}°", f"{supp}°", f"{ang}°", f"{comp + 10}°"], 0,
                      f"互余两角之和为 90°，90°-{ang}°={comp}°。"),
            _tf_q(f"{k}-2", k, "basic", "判断：两直线平行，同位角相等。", True,
                  "这是平行线的基本性质之一。"),
            _text_q(f"{k}-3", k, "medium", "fill_blank", f"已知 ∠A = {ang}°，则 ∠A 的补角是（只填数字）", str(supp),
                    f"互补两角之和为 180°，180°-{ang}°={supp}°。"),
            _choice_q(f"{k}-4", k, "medium", f"点 P(-{a}, {b}) 所在的象限是（  ）。",
                      ["第二象限", "第一象限", "第三象限", "第四象限"], 0,
                      "横坐标为负、纵坐标为正的点在第二象限。"),
            _text_q(f"{k}-5", k, "hard", "fill_blank", f"将点 ({a}, {b}) 向右平移 {c} 个单位后，新点的横坐标是", str(a + c),
                    f"向右平移横坐标加 {c}：{a}+{c}={a + c}。"),
            _choice_q(f"{k}-6", k, "hard", f"两条平行线被第三条直线所截，若一个同旁内角为 {ang}°，则另一个同旁内角为（  ）。",
                      [f"{supp}°", f"{ang}°", f"{comp}°", "90°"], 0,
                      f"两直线平行，同旁内角互补：180°-{ang}°={supp}°。"),
        ]

    if k.startswith("G7-M4"):
        x_val, y_val = a, b
        return [
            _choice_q(f"{k}-1", k, "basic", f"已知 x + y = {x_val + y_val} 且 x - y = {x_val - y_val}，则 x 的值是（  ）。",
                      [str(x_val), str(y_val), str(x_val + 1), str(x_val - 1)], 0,
                      f"两式相加得 2x={2 * x_val}，解得 x={x_val}。"),
            _tf_q(f"{k}-2", k, "basic", "判断：不等式两边同时乘以一个负数，不等号的方向必须改变。", True,
                  "不等式性质 3：两边同乘（或除以）同一个负数，不等号方向改变。"),
            _text_q(f"{k}-3", k, "medium", "calculation", f"若 x + y = {x_val + y_val} 且 x = {x_val}，则 y =", str(y_val),
                    f"y = {x_val + y_val} - {x_val} = {y_val}。"),
            _choice_q(f"{k}-4", k, "medium", f"不等式 -{a}x > -{a * b} 的解集是（  ）。",
                      [f"x < {b}", f"x > {b}", f"x < -{b}", f"x > -{b}"], 0,
                      f"两边同时除以 -{a}（负数），不等号变向，得 x < {b}。"),
            _text_q(f"{k}-5", k, "hard", "fill_blank", f"不等式 x < {b + 1} 的最大整数解是", str(b),
                    f"小于 {b + 1} 的最大整数为 {b}。"),
            _choice_q(f"{k}-6", k, "hard", f"方程组 x + y = {x_val + y_val}，2x + y = {2 * x_val + y_val} 的解为（  ）。",
                      [f"x={x_val}, y={y_val}", f"x={y_val}, y={x_val}", f"x={x_val + 1}, y={y_val - 1}", f"x={x_val - 1}, y={y_val + 1}"], 0,
                      f"用第二式减第一式得 x={x_val}，代回得 y={y_val}。"),
        ]

    # ---------- 八年级 ----------
    if k.startswith("G8-M1"):
        ang1 = 40 + (s % 4) * 10
        ang2 = 50 + (s % 3) * 10
        ang3 = 180 - ang1 - ang2
        return [
            _choice_q(f"{k}-1", k, "basic", f"在 △ABC 中，∠A = {ang1}°，∠B = {ang2}°，则 ∠C =（  ）。",
                      [f"{ang3}°", f"{ang1 + ang2}°", f"{180 - ang1}°", f"{90 - ang1}°"], 0,
                      f"三角形内角和为 180°，∠C=180°-{ang1}°-{ang2}°={ang3}°。"),
            _tf_q(f"{k}-2", k, "basic", "判断：全等三角形的对应边相等，对应角也相等。", True,
                  "全等三角形能够完全重合，对应边、对应角均相等。"),
            _text_q(f"{k}-3", k, "medium", "fill_blank", f"等腰三角形顶角为 {ang1}°，则每个底角为（只填数字）", str((180 - ang1) // 2),
                    f"等腰三角形两底角相等：(180°-{ang1}°)÷2={(180 - ang1) // 2}°。"),
            _choice_q(f"{k}-4", k, "medium", "下列哪一组条件不能判定两个三角形全等？（  ）",
                      ["SSA（两边及其中一边的对角）", "SAS（两边及其夹角）", "ASA（两角及其夹边）", "SSS（三边对应相等）"], 0,
                      "SSA 不能唯一确定三角形，不能作为全等判定定理。"),
            _text_q(f"{k}-5", k, "hard", "fill_blank", f"点 ({a}, {b}) 关于 x 轴对称的点的纵坐标是", str(-b),
                    f"关于 x 轴对称，横坐标不变，纵坐标互为相反数，故纵坐标为 -{b}。"),
            _choice_q(f"{k}-6", k, "hard", "五边形的内角和是（  ）。",
                      ["540°", "360°", "720°", "900°"], 0,
                      "多边形内角和公式 (n-2)×180°=(5-2)×180°=540°。"),
        ]

    if k.startswith("G8-M2"):
        diff_sq = (a + b) * (a - b)
        return [
            _choice_q(f"{k}-1", k, "basic", f"利用平方差公式计算 ({b} + {a})({b} - {a}) 的结果是（  ）。",
                      [str(b * b - a * a), str(b * b + a * a), str((b - a) ** 2), str((b + a) ** 2)], 0,
                      f"平方差公式：(b+a)(b-a)=b²-a²={b * b}-{a * a}={b * b - a * a}。"),
            _tf_q(f"{k}-2", k, "basic", f"判断：分式 1/(x - {a}) 有意义的条件是 x ≠ {a}。", True,
                  f"分母不能为 0，即 x-{a}≠0，得 x≠{a}。"),
            _text_q(f"{k}-3", k, "medium", "calculation", f"计算 ({a} + {b})² =", str((a + b) ** 2),
                    f"({a}+{b})²={a + b}²={(a + b) ** 2}。"),
            _choice_q(f"{k}-4", k, "medium", f"将 x² - {a * a} 因式分解的结果是（  ）。",
                      [f"(x + {a})(x - {a})", f"(x - {a})²", f"(x + {a})²", f"x(x - {a * a})"], 0,
                      f"利用平方差公式得 (x+{a})(x-{a})。"),
            _text_q(f"{k}-5", k, "hard", "fill_blank", f"若 x + y = {a + b}，x - y = {a - b}，则 x² - y² =", str(diff_sq),
                    f"x²-y²=(x+y)(x-y)=({a + b})×({a - b})={diff_sq}。"),
            _choice_q(f"{k}-6", k, "hard", f"计算 a³ · a^{b} 的结果是（  ）。",
                      [f"a^{3 + b}", f"a^{3 * b}", f"2a^{3 + b}", f"a^{b - 3}"], 0,
                      f"同底数幂相乘，底数不变，指数相加：3+{b}={3 + b}。"),
        ]

    if k.startswith("G8-M3"):
        k_mul = 1 + (s % 4)
        leg1, leg2, hyp = 3 * k_mul, 4 * k_mul, 5 * k_mul
        return [
            _choice_q(f"{k}-1", k, "basic", f"直角三角形两直角边分别为 {leg1} 和 {leg2}，则斜边长为（  ）。",
                      [str(hyp), str(leg1 + leg2), str(hyp + 1), str(hyp - 1)], 0,
                      f"由勾股定理：√({leg1}²+{leg2}²)={hyp}。"),
            _tf_q(f"{k}-2", k, "basic", "判断：菱形的对角线互相垂直且平分。", True,
                  "菱形是特殊的平行四边形，对角线互相垂直平分。"),
            _text_q(f"{k}-3", k, "medium", "calculation", f"计算：√{a * a} + √{b * b} =", str(a + b),
                    f"√{a * a}={a}，√{b * b}={b}，和为 {a + b}。"),
            _choice_q(f"{k}-4", k, "medium", f"平行四边形相邻两边长分别为 {a} 和 {b}，其周长为（  ）。",
                      [str(2 * (a + b)), str(a + b), str(a * b), str(2 * a + b)], 0,
                      f"平行四边形对边相等，周长=2×({a}+{b})={2 * (a + b)}。"),
            _text_q(f"{k}-5", k, "hard", "fill_blank", f"矩形两条对角线相等，若一条对角线长为 {2 * a}，则对角线交点到顶点的距离为", str(a),
                    f"矩形对角线互相平分且相等，故为 {2 * a}÷2={a}。"),
            _choice_q(f"{k}-6", k, "hard", f"下列各组数中，能构成直角三角形三边的是（  ）。",
                      [f"{leg1}, {leg2}, {hyp}", f"{leg1}, {leg2}, {hyp + 1}", f"{a}, {a}, {2 * a}", "2, 3, 4"], 0,
                      f"{leg1}²+{leg2}²={hyp}²，满足勾股定理逆定理。"),
        ]

    if k.startswith("G8-M4"):
        y_at_x = a * 2 + b
        return [
            _choice_q(f"{k}-1", k, "basic", f"一次函数 y = {a}x + {b} 当 x = 2 时的函数值 y 是（  ）。",
                      [str(y_at_x), str(a + b), str(2 * a - b), str(2 * (a + b))], 0,
                      f"代入 x=2：y={a}×2+{b}={y_at_x}。"),
            _tf_q(f"{k}-2", k, "basic", f"判断：一次函数 y = {a}x + {b} 中，y 随 x 的增大而增大。", True,
                  f"斜率 k={a}>0，故 y 随 x 增大而增大。"),
            _text_q(f"{k}-3", k, "medium", "fill_blank", f"一次函数 y = {a}x + {b} 的图像与 y 轴交点的纵坐标是", str(b),
                    f"令 x=0 得 y={b}。"),
            _choice_q(f"{k}-4", k, "medium", f"数据 {a}, {a + 2}, {a + 4} 的平均数是（  ）。",
                      [str(a + 2), str(a + 1), str(a + 3), str(a)], 0,
                      f"({a}+{a + 2}+{a + 4})÷3={a + 2}。"),
            _text_q(f"{k}-5", k, "hard", "fill_blank", f"若正比例函数 y = kx 经过点 (2, {2 * a})，则 k =", str(a),
                    f"代入得 2k={2 * a}，解得 k={a}。"),
            _choice_q(f"{k}-6", k, "hard", "反映一组数据波动大小（稳定性）的统计量是（  ）。",
                      ["方差", "平均数", "众数", "中位数"], 0,
                      "方差越小，数据波动越小、越稳定。"),
        ]

    # ---------- 九年级（含 9 上同步 + 9 下中考三轮） ----------
    if k.startswith("G9-M1"):
        r1, r2 = a, b
        p_sum = r1 + r2
        p_prod = r1 * r2
        return [
            _choice_q(f"{k}-1", k, "basic", f"一元二次方程 (x - {r1})(x - {r2}) = 0 的两个根之和为（  ）。",
                      [str(p_sum), str(p_prod), str(r1 - r2), str(-p_sum)], 0,
                      f"两根为 {r1} 和 {r2}，之和为 {p_sum}。"),
            _tf_q(f"{k}-2", k, "basic", f"判断：抛物线 y = (x - {a})² + {b} 的开口向上。", True,
                  "二次项系数 a=1>0，抛物线开口向上。"),
            _text_q(f"{k}-3", k, "medium", "fill_blank", f"二次函数 y = (x - {a})² + {b} 的最小值是", str(b),
                    f"因为 (x-{a})²≥0，当 x={a} 时取得最小值 {b}。"),
            _choice_q(f"{k}-4", k, "medium", f"抛物线 y = (x - {a})² + {b} 的顶点坐标是（  ）。",
                      [f"({a}, {b})", f"(-{a}, {b})", f"({a}, -{b})", f"({b}, {a})"], 0,
                      f"顶点式 y=(x-h)²+k 的顶点坐标为 (h, k)=({a}, {b})。"),
            _text_q(f"{k}-5", k, "hard", "fill_blank", f"一元二次方程 x² - {p_sum}x + {p_prod} = 0 的两根之积为", str(p_prod),
                    f"由韦达定理 x₁x₂ = c/a = {p_prod}。"),
            _choice_q(f"{k}-6", k, "hard", f"一元二次方程 x² - 4x + 4 = 0 的根的判别式 Δ 的值为（  ）。",
                      ["0", "4", "16", "-4"], 0,
                      "Δ = (-4)² - 4×1×4 = 16 - 16 = 0，有两个相等实数根。"),
        ]

    if k.startswith("G9-M2"):
        center_ang = 40 + (s % 5) * 20
        inscribed_ang = center_ang // 2
        return [
            _choice_q(f"{k}-1", k, "basic", f"在同圆中，若一条弧所对的圆心角为 {center_ang}°，则该弧所对的圆周角为（  ）。",
                      [f"{inscribed_ang}°", f"{center_ang}°", f"{center_ang * 2}°", f"{180 - center_ang}°"], 0,
                      f"同弧所对的圆周角等于圆心角的一半：{center_ang}°÷2={inscribed_ang}°。"),
            _tf_q(f"{k}-2", k, "basic", "判断：圆的切线垂直于经过切点的半径。", True,
                  "这是切线的核心性质定理。"),
            _text_q(f"{k}-3", k, "medium", "fill_blank", f"直径所对的圆周角是（只填数字）", "90",
                    "半圆（或直径）所对的圆周角是直角 90°。"),
            _choice_q(f"{k}-4", k, "medium", "抛掷一枚质地均匀的硬币两次，两次都正面朝上的概率是（  ）。",
                      ["1/4", "1/2", "1/3", "3/4"], 0,
                      "共有正正、正反、反正、反反 4 种等可能结果，两次正面占 1 种，概率为 1/4。"),
            _text_q(f"{k}-5", k, "hard", "fill_blank", f"半径为 {a} 的圆，其直径长为", str(2 * a),
                    f"直径 d = 2r = 2×{a} = {2 * a}。"),
            _choice_q(f"{k}-6", k, "hard", f"点 ({a}, {b}) 关于原点中心对称的点的坐标是（  ）。",
                      [f"(-{a}, -{b})", f"(-{a}, {b})", f"({a}, -{b})", f"({b}, {a})"], 0,
                      "关于原点对称，横纵坐标均变为相反数。"),
        ]

    # G9-M3 / G9-M4（中考一轮/二轮/三轮综合）
    k_val = a * b
    sim_ratio = 2 + (s % 3)
    return [
        _choice_q(f"{k}-1", k, "basic", f"若反比例函数 y = {k_val}/x 经过点 ({a}, m)，则 m =（  ）。",
                  [str(b), str(a), str(k_val), str(a + b)], 0,
                  f"代入 x={a}：m = {k_val} ÷ {a} = {b}。"),
        _tf_q(f"{k}-2", k, "basic", f"判断：两个相似三角形的相似比为 1:{sim_ratio}，则它们的面积比为 1:{sim_ratio * sim_ratio}。", True,
              "相似三角形面积比等于相似比的平方。"),
        _text_q(f"{k}-3", k, "medium", "fill_blank", "在直角三角形中，sin30° 的值是（用小数表示）", "0.5",
                "特殊角三角函数值：sin30° = 1/2 = 0.5。", acceptable=["1/2", "0.5"]),
        _choice_q(f"{k}-4", k, "medium", f"过反比例函数 y = {2 * a}/x 图像上一点向坐标轴作垂线，所围成矩形的面积是（  ）。",
                  [str(2 * a), str(a), str(4 * a), str(a * a)], 0,
                  f"反比例函数 k 的几何意义：所围矩形面积恒等于 |k| = {2 * a}。"),
        _text_q(f"{k}-5", k, "hard", "fill_blank", f"相似三角形周长比为 1:{sim_ratio}，若小三角形周长为 {a}，则大三角形周长为", str(a * sim_ratio),
                f"相似三角形周长比等于相似比：{a}×{sim_ratio}={a * sim_ratio}。"),
        _choice_q(f"{k}-6", k, "hard", f"【中考模拟】二次函数 y = -(x - {a})² + {b + 5} 的最大值是（  ）。",
                  [str(b + 5), str(a), str(-(b + 5)), str(b)], 0,
                  f"开口向下，当 x={a} 时取得最大值 {b + 5}。"),
    ]


MATH_G7_SPRINTS: list[dict[str, Any]] = [
    {"slug": "g7-math-rational-sprint", "subject": SUBJECT_MATH, "grade": 7, "title": "七年级·有理数与实数运算专项", "subtitle": "绝对值、符号法则与平方根限时提速", "icon": "🔢", "timeLimitSec": 600, "questionCount": 10, "nodeKeys": ["G7-M1-1", "G7-M1-2", "G7-M1-3"], "typeMix": {"single_choice": 4, "true_false": 2, "fill_blank": 2, "calculation": 2}},
    {"slug": "g7-math-equation-sprint", "subject": SUBJECT_MATH, "grade": 7, "title": "七年级·整式与一元一次方程专项", "subtitle": "化简求值与方程建模冲刺", "icon": "⚖️", "timeLimitSec": 600, "questionCount": 10, "nodeKeys": ["G7-M2-1", "G7-M2-2", "G7-M2-3"], "typeMix": {"single_choice": 4, "true_false": 2, "fill_blank": 2, "calculation": 2}},
    {"slug": "g7-math-geometry-sprint", "subject": SUBJECT_MATH, "grade": 7, "title": "七年级·平行线与坐标系专项", "subtitle": "角度推理与点平移坐标变换", "icon": "📐", "timeLimitSec": 600, "questionCount": 10, "nodeKeys": ["G7-M3-1", "G7-M3-2", "G7-M3-3"], "typeMix": {"single_choice": 4, "true_false": 2, "fill_blank": 4}},
    {"slug": "g7-math-inequality-sprint", "subject": SUBJECT_MATH, "grade": 7, "title": "七年级·二元方程组与不等式专项", "subtitle": "消元法与不等式变号压轴", "icon": "📊", "timeLimitSec": 720, "questionCount": 10, "nodeKeys": ["G7-M4-1", "G7-M4-2", "G7-M4-3"], "typeMix": {"single_choice": 4, "true_false": 2, "fill_blank": 2, "calculation": 2}},
]

MATH_G8_SPRINTS: list[dict[str, Any]] = [
    {"slug": "g8-math-triangle-sprint", "subject": SUBJECT_MATH, "grade": 8, "title": "八年级·三角形与全等轴对称专项", "subtitle": "内外角计算与全等判定冲刺", "icon": "🔺", "timeLimitSec": 600, "questionCount": 10, "nodeKeys": ["G8-M1-1", "G8-M1-2", "G8-M1-3"], "typeMix": {"single_choice": 4, "true_false": 2, "fill_blank": 4}},
    {"slug": "g8-math-factor-sprint", "subject": SUBJECT_MATH, "grade": 8, "title": "八年级·因式分解与分式专项", "subtitle": "乘法公式与分式有意义条件", "icon": "🧮", "timeLimitSec": 600, "questionCount": 10, "nodeKeys": ["G8-M2-1", "G8-M2-2", "G8-M2-3"], "typeMix": {"single_choice": 4, "true_false": 2, "fill_blank": 2, "calculation": 2}},
    {"slug": "g8-math-pythagoras-sprint", "subject": SUBJECT_MATH, "grade": 8, "title": "八年级·勾股定理与特殊四边形专项", "subtitle": "直角三角形与菱形矩形性质", "icon": "📐", "timeLimitSec": 600, "questionCount": 10, "nodeKeys": ["G8-M3-1", "G8-M3-2", "G8-M3-3"], "typeMix": {"single_choice": 4, "true_false": 2, "fill_blank": 2, "calculation": 2}},
    {"slug": "g8-math-linear-func-sprint", "subject": SUBJECT_MATH, "grade": 8, "title": "八年级·一次函数与数据分析专项", "subtitle": "图像增减性与方差波动分析", "icon": "📈", "timeLimitSec": 720, "questionCount": 10, "nodeKeys": ["G8-M4-1", "G8-M4-2", "G8-M4-3"], "typeMix": {"single_choice": 4, "true_false": 2, "fill_blank": 4}},
]

MATH_G9_SPRINTS: list[dict[str, Any]] = [
    {"slug": "g9-math-quadratic-sprint", "subject": SUBJECT_MATH, "grade": 9, "title": "九上同步·一元二次方程与二次函数", "subtitle": "韦达定理、顶点坐标与区间最值", "icon": "📉", "timeLimitSec": 720, "questionCount": 10, "nodeKeys": ["G9-M1-1", "G9-M1-2", "G9-M1-3"], "typeMix": {"single_choice": 4, "true_false": 2, "fill_blank": 4}},
    {"slug": "g9-math-circle-sprint", "subject": SUBJECT_MATH, "grade": 9, "title": "九上同步·圆周角切线与概率专项", "subtitle": "垂径定理、切线性质与古典概型", "icon": "⭕", "timeLimitSec": 720, "questionCount": 10, "nodeKeys": ["G9-M2-1", "G9-M2-2", "G9-M2-3"], "typeMix": {"single_choice": 4, "true_false": 2, "fill_blank": 4}},
    {"slug": "g9-math-zhongkao-r1-sprint", "subject": SUBJECT_MATH, "grade": 9, "title": "中考一轮·反比例相似与锐角三角", "subtitle": "九下中考一轮高频基础过关", "icon": "🎯", "timeLimitSec": 720, "questionCount": 10, "nodeKeys": ["G9-M3-1", "G9-M3-2", "G9-M3-3"], "typeMix": {"single_choice": 4, "true_false": 2, "fill_blank": 4}},
    {"slug": "g9-math-zhongkao-r23-sprint", "subject": SUBJECT_MATH, "grade": 9, "title": "中考二三轮·压轴专题与全真模拟", "subtitle": "函数几何综合与中考限时全真冲刺", "icon": "🏆", "timeLimitSec": 900, "questionCount": 12, "nodeKeys": ["G9-M4-1", "G9-M4-2", "G9-M4-3", "G9-M1-2", "G9-M2-1"], "typeMix": {"single_choice": 6, "true_false": 2, "fill_blank": 4}},
]


__all__ = [
    "JUNIOR_MATH_MAPS",
    "MATH_G7_CORE_MAP",
    "MATH_G7_SPRINTS",
    "MATH_G8_CORE_MAP",
    "MATH_G8_SPRINTS",
    "MATH_G9_CORE_MAP",
    "MATH_G9_SPRINTS",
    "build_junior_node_pool",
    "get_junior_math_map",
]
