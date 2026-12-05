"""小学 1～6 年级（语/数/英）知识地图题池与应试专项分龄扩容包.

设计原则：
- 1～2 年级：保持零打字/低门槛友好，增加趣味生活应用与数感/语境辨析；
- 3～4 年级：增加巧算、易错辨析（error_diagnosis）与古诗/语法进阶；
- 5～6 年级：增加多步综合推理（multi_step）与小升初应用题（short_answer）。
- 所有题目均由程序精确计算，不改动原有节点 ID 与已有题目契约。
"""
from __future__ import annotations

from typing import Any


def _mc(qid: str, nk: str, level: str, text: str, options: list[str], cidx: int, exp: str) -> dict[str, Any]:
    return {
        "id": qid,
        "nodeKey": nk,
        "level": level,
        "questionType": "single_choice",
        "text": text,
        "options": options,
        "correctIndex": cidx,
        "answer": options[cidx],
        "explanation": exp,
        "marks": 2,
        "figure": None,
    }


def _mt(qid: str, nk: str, level: str, qtype: str, text: str, answer: str, exp: str) -> dict[str, Any]:
    marks = {"fill_blank": 2, "calculation": 3, "error_diagnosis": 3, "short_answer": 5, "multi_step": 5}.get(qtype, 2)
    return {
        "id": qid,
        "nodeKey": nk,
        "level": level,
        "questionType": qtype,
        "text": text,
        "options": [],
        "answer": answer,
        "acceptableAnswers": [answer],
        "explanation": exp,
        "marks": marks,
        "figure": None,
    }


def build_primary_math_extra_six(node_key: str, grade: int, seed: int) -> list[dict[str, Any]]:
    """为小学 1～6 年级任意数学节点补充 6 道分龄梯度题，使单节点题池达到 12 题."""
    k = str(node_key or "").strip().upper()
    s = abs(int(seed))
    a = 3 + (s % 6)
    b = 4 + ((s * 3) % 5)
    c = 2 + ((s * 5) % 4)

    if grade <= 2:
        total = a + b + c
        return [
            _mc(f"{k}-ex1", k, "basic", f"【生活数感】小明有 {a} 支铅笔，小红有 {b} 支，小刚有 {c} 支，三人一共有（  ）支。",
                [str(total), str(a + b), str(total + 1), str(total - 1)], 0, f"{a}+{b}+{c}={total}（支）。"),
            _mc(f"{k}-ex2", k, "medium", f"【规律发现】按规律填数：{a}, {a + 2}, {a + 4}, （  ）。",
                [str(a + 6), str(a + 5), str(a + 8), str(a + 7)], 0, f"每次加 2，下一个是 {a + 4}+2={a + 6}。"),
            _mt(f"{k}-ex3", k, "medium", "fill_blank", f"【填数游戏】如果 □ + {a} = {a + b}，那么 □ =", str(b), f"□ = {a + b} - {a} = {b}。"),
            _mc(f"{k}-ex4", k, "medium", f"【比大小】下面哪一道算式的得数最大？（  ）",
                [f"{a + b} + {c}", f"{a + b} - {c}", f"{a} + {c}", f"{b} + {c}"], 0, f"{a + b}+{c}={total} 最大。"),
            _mt(f"{k}-ex5", k, "hard", "short_answer", f"【排队问题】小朋友排成一队，小红前面有 {a} 人，后面有 {b} 人，这一队一共有几人？（只填数字）", str(a + b + 1),
                f"别忘了算上小红自己：{a}+{b}+1={a + b + 1}（人）。"),
            _mc(f"{k}-ex6", k, "hard", f"【易错辨析】比 {a + b} 少 {c} 的数是多少？（  ）",
                [str(a + b - c), str(a + b + c), str(a + c), str(b + c)], 0, f"求比一个数少几用减法：{a + b}-{c}={a + b - c}。"),
        ]

    if grade <= 4:
        return [
            _mt(f"{k}-ex1", k, "medium", "calculation", f"【巧算提速】计算 {a * 10 + 5} + {b * 10 + 5} =", str((a + b + 1) * 10),
                f"凑整巧算：({a * 10}+{b * 10})+(5+5)={(a + b + 1) * 10}。"),
            _mt(f"{k}-ex2", k, "medium", "error_diagnosis", f"【易错辨析】小明把 {a} × ({b} + {c}) 错算成 {a} × {b} + {c}，正确结果应为", str(a * (b + c)),
                f"乘法分配律要分别相乘：{a}×{b}+{a}×{c}={a * (b + c)}。"),
            _mc(f"{k}-ex3", k, "medium", f"【周长思维】一个长方形长 {a + b} 厘米，宽 {a} 厘米，它的周长是（  ）厘米。",
                [str(2 * (2 * a + b)), str(2 * a + b), str((a + b) * a), str(4 * a)], 0,
                f"周长 = (长+宽)×2 = ({a + b}+{a})×2 = {2 * (2 * a + b)}（厘米）。"),
            _mt(f"{k}-ex4", k, "hard", "short_answer", f"【和倍应用】甲乙两筐共重 {a * 4} 千克，甲筐是乙筐的 3 倍，乙筐重多少千克？（只填数字）", str(a),
                f"总份数 3+1=4 份，乙筐 = {a * 4}÷4 = {a}（千克）。"),
            _mt(f"{k}-ex5", k, "hard", "multi_step", f"【植树问题】在长 {a * 10} 米的小路一侧每隔 5 米栽一棵树（两端都栽），一共要栽几棵？（只填数字）", str(a * 2 + 1),
                f"间隔数 = {a * 10}÷5 = {a * 2}，两端都栽加 1：{a * 2}+1={a * 2 + 1}（棵）。"),
            _mc(f"{k}-ex6", k, "hard", f"【余数陷阱】一个数除以 {b}，余数最大可能是（  ）。",
                [str(b - 1), str(b), str(b + 1), "1"], 0, f"余数必须小于除数，故最大为 {b}-1={b - 1}。"),
        ]

    # 5～6 年级（小升初高阶）
    return [
        _mt(f"{k}-ex1", k, "medium", "error_diagnosis", f"【易错辨析】某数先增加 25%，再减少 20%，结果相当于原数的百分之多少？（只填数字）", "100",
            "1 × 1.25 × 0.8 = 1.00 = 100%，注意两次单位“1”不同。"),
        _mt(f"{k}-ex2", k, "medium", "calculation", f"【简便运算】计算 {a} × 12.5 × 8 =", str(a * 100),
            f"利用乘法结合律：12.5×8=100，{a}×100={a * 100}。"),
        _mt(f"{k}-ex3", k, "hard", "short_answer", f"【行程相遇】甲乙两车同时从相距 {(a + b) * 10} 千米的两地相向而行，速度和为 {(a + b) * 2} 千米/时，几小时后相遇？（只填数字）", "5",
            f"相遇时间 = 总路程 ÷ 速度和 = {(a + b) * 10} ÷ {(a + b) * 2} = 5（小时）。"),
        _mt(f"{k}-ex4", k, "hard", "multi_step", f"【工程问题】一项工程，甲单独做需 {a} 天，乙单独做需 {a} 天，两人合作每天完成总工程的几分之几？（填 2/{a} 形式）", f"2/{a}",
            f"甲乙效率均为 1/{a}，合作效率和为 2/{a}。"),
        _mc(f"{k}-ex5", k, "hard", f"【小升初比例】把 {a * 5} 克糖放入 {a * 20} 克水中，糖水的含糖率是（  ）。",
            ["20%", "25%", "15%", "80%"], 0, f"含糖率 = 糖 ÷ (糖+水) = {a * 5} ÷ {a * 25} = 20%。"),
        _mt(f"{k}-ex6", k, "hard", "multi_step", f"【等积变形】底为 {a * 2} 厘米、高为 {b} 厘米的平行四边形，与它等底等高的三角形面积是多少平方厘米？（只填数字）", str(a * b),
            f"三角形面积是等底等高平行四边形的一半：{a * 2}×{b}÷2={a * b}。"),
    ]


PRIMARY_EXTRA_MATH_SPRINTS: list[dict[str, Any]] = [
    {
        "slug": f"g{g}-math-error-boss-sprint",
        "subject": "数学",
        "grade": g,
        "title": f"{g}年级·易错辨析与思维压轴专项",
        "subtitle": "高频易错陷阱与多步应用限时提分",
        "icon": "🔥",
        "timeLimitSec": 600 if g <= 4 else 720,
        "questionCount": 8 if g <= 2 else 12,
        "nodeKeys": (
            ["M1-1", "M1-2", "M2-1", "M2-2", "M3-1", "M3-2", "M4-1", "M4-2"]
            if g == 5
            else [f"G{g}-M1-1", f"G{g}-M1-2", f"G{g}-M2-1", f"G{g}-M2-2", f"G{g}-M3-1", f"G{g}-M4-1"]
        ),
        "typeMix": (
            {"single_choice": 4, "short_answer": 2, "fill_blank": 2}
            if g <= 2
            else ({"single_choice": 4, "fill_blank": 2, "calculation": 3, "short_answer": 3} if g == 5 else {"single_choice": 4, "error_diagnosis": 3, "short_answer": 3, "multi_step": 2})
        ),
    }
    for g in (1, 2, 3, 4, 5, 6)
]


def augment_primary_chinese_bank(bank: dict[str, list[dict[str, Any]]], nodes_by_grade: dict[int, list[dict[str, Any]]]) -> None:
    """为小学 1～6 年级语文每个节点补充 4 道分龄提分题（每节点 6 -> 10 题）."""
    samples_by_tier = {
        "low": [
            ("sentence_choice", "【语境选词】春天到了，公园里的花儿都（  ）地开了。", ["五颜六色", "冰天雪地", "落叶纷飞", "寒风呼呼"], 0, "“五颜六色”最贴合春天鲜花盛开的画面。"),
            ("sentence_choice", "【标点判断】“今天的天气真好呀（  ）”括号里最适合填哪个标点？", ["！", "？", "，", "、"], 0, "感叹句末尾用感叹号“！”。"),
            ("reading_choice", "【看图理解】写一句话时，写清“谁在哪里干什么”能让句子更（  ）。", ["完整具体", "变短", "难懂", "重复"], 0, "写清人物、地点、动作是低年级写话的核心。"),
            ("sentence_choice", "【量词搭配】下面量词搭配完全正确的一项是（  ）。", ["一棵大树、一条小河", "一只大树、一朵小河", "一块大树、一头小河", "一匹大树、一张小河"], 0, "“一棵大树”“一条小河”搭配准确。"),
        ],
        "mid": [
            ("sentence_choice", "【修辞辨析】“小溪唱着欢快的歌流向远方”运用的修辞手法是（  ）。", ["拟人", "夸张", "反问", "设问"], 0, "赋予小溪“唱歌”的人类动作，属于拟人。"),
            ("sentence_choice", "【病句修改】“我断定他大概已经回家了”的语病是（  ）。", ["前后矛盾（“断定”与“大概”冲突）", "缺少主语", "词序颠倒", "用词重复"], 0, "“断定”表肯定，“大概”表猜测，前后矛盾。"),
            ("reading_choice", "【古诗理解】《望庐山瀑布》中“疑是银河落九天”运用了（  ）的修辞。", ["比喻与夸张", "拟人与排比", "设问与对偶", "反问与反复"], 0, "把瀑布比作银河并写“落九天”，是比喻与夸张。"),
            ("reading_choice", "【阅读策略】概括一段话的主要意思时，最快捷的方法是先找这段话的（  ）。", ["中心句（关键句）", "最后一个标点", "最难写的生字", "括号里的注释"], 0, "抓住中心句能快速准确概括段意。"),
        ],
        "high": [
            ("sentence_choice", "【小升初病句】下列句子没有语病的一项是（  ）。", ["通过反复诵读，我体会到了这首诗的深远意境。", "通过反复诵读，使我体会到了这首诗的深远意境。", "他不仅学习成绩优秀，而且非常热爱帮助别人。", "校园里盛开着红的、黄的、白的、五颜六色的鲜花。"], 0, "B 缺主语，C 搭配不当（热爱帮助），D 分类交叉重复。"),
            ("reading_choice", "【小升初阅读】记叙文中环境描写的作用通常不包括（  ）。", ["列出文章的字数统计", "渲染气氛，烘托人物心情", "交代故事发生的时间地点", "推动故事情节发展"], 0, "环境描写服务于气氛、心情、背景与情节。"),
            ("sentence_choice", "【小升初文言】《伯牙鼓琴》中“善哉乎鼓琴”的“善”意思是（  ）。", ["好、妙", "善良", "擅长", "友好"], 0, "“善哉”意为“好啊”。"),
            ("reading_choice", "【作文升格】写“一次难忘的经历”时，把过程写具体最有效的方法是（  ）。", ["细致刻画关键瞬间的动作、神态与心理活动", "从早上起床写到晚上睡觉记流水账", "全文只写空洞的道理不写事例", "把同一句话反复抄写三遍"], 0, "细节描写是高年级高分作文的关键。"),
        ],
    }
    for g in range(1, 7):
        tier = "low" if g <= 2 else ("mid" if g <= 4 else "high")
        extras = samples_by_tier[tier]
        for node in nodes_by_grade.get(g, []):
            nk = node["key"]
            cur = bank.get(nk)
            if not cur:
                continue
            for idx, (qt, stem, opts, cidx, exp) in enumerate(extras, start=1):
                cur.append({
                    "id": f"{nk}-pex{idx}",
                    "nodeKey": nk,
                    "grade": g,
                    "questionType": qt,
                    "level": "hard",
                    "text": stem,
                    "options": opts,
                    "correctIndex": cidx,
                    "answer": opts[cidx],
                    "acceptableAnswers": [opts[cidx]],
                    "explanation": exp,
                    "marks": 2,
                })


PRIMARY_EXTRA_CHINESE_SPRINTS: dict[int, list[dict[str, Any]]] = {
    g: [{
        "slug": f"g{g}-chinese-error-reading-sprint",
        "subject": "语文",
        "grade": g,
        "section": "comprehensive",
        "sectionLabel": "综",
        "timingMode": "overall",
        "perQuestionSec": 0,
        "maxPlays": 0,
        "title": f"{g}年级·易错积累与阅读提分专项",
        "subtitle": "高频易错字词、语病修辞与阅读理解冲刺",
        "icon": "🔥",
        "timeLimitSec": 600,
        "questionCount": 8 if g <= 2 else 10,
        "nodeKeys": [f"G{g}-C1-1", f"G{g}-C2-1", f"G{g}-C3-1", f"G{g}-C4-1"] if g != 5 else ["C1-1", "C2-1", "C3-1", "C4-1"],
        "typeMix": {"sentence_choice": 4, "reading_choice": 4} if g <= 2 else {"sentence_choice": 5, "reading_choice": 5},
    }]
    for g in (1, 2, 3, 4, 5, 6)
}


def augment_primary_english_bank(bank: dict[str, list[dict[str, Any]]], nodes_by_grade: dict[int, list[dict[str, Any]]]) -> None:
    """为小学 3～6 年级英语每个节点补充 4 道分龄提分题（每节点 6 -> 10 题）."""
    samples = {
        3: [
            ("grammar_choice", "【冠词辨析】I have ___ apple and ___ banana.", ["an; a", "a; an", "a; a", "an; an"], 0, "apple 元音音素开头用 an，banana 辅音音素开头用 a。"),
            ("reading_choice", "【情景交际】— Nice to meet you! — ___", ["Nice to meet you, too!", "I'm fine.", "Thank you.", "Goodbye."], 0, "初次见面问候用 Nice to meet you, too! 回应。"),
            ("grammar_choice", "【复数辨析】How many ___ do you see?", ["birds", "bird", "a bird", "the bird"], 0, "How many 后接可数名词复数 birds。"),
            ("reading_choice", "【日常问答】— What colour is the sky? — It's ___.", ["blue", "big", "three", "desk"], 0, "询问颜色用颜色词 blue 回答。"),
        ],
        4: [
            ("grammar_choice", "【There be】There ___ two books and a pen on the desk.", ["are", "is", "am", "be"], 0, "就近原则，two books 为复数，用 are。"),
            ("reading_choice", "【时间表达】It's 7:30. It's time ___ school.", ["for", "to", "in", "at"], 0, "It's time for + 名词；It's time to + 动词。"),
            ("grammar_choice", "【物主代词】This is my sister. ___ name is Lily.", ["Her", "His", "She", "He"], 0, "修饰名词 name 用形容词性物主代词 Her。"),
            ("reading_choice", "【天气问答】— What's the weather like today? — It's ___.", ["sunny", "Monday", "ten", "apple"], 0, "询问天气用 sunny/rainy/windy 等回答。"),
        ],
        5: [
            ("grammar_choice", "【频度与三单】My father often ___ newspapers after dinner.", ["reads", "read", "reading", "to read"], 0, "often 提示一般现在时，主语 My father 为三单，用 reads。"),
            ("grammar_choice", "【情态动词】Can you ___ the pipa? Yes, I can.", ["play", "plays", "playing", "played"], 0, "情态动词 can 后接动词原形 play。"),
            ("reading_choice", "【饮食交际】— What would you like to drink? — ___.", ["Some tea, please.", "Some rice, please.", "I'm twelve.", "It's red."], 0, "询问喝什么用饮品 tea 回答。"),
            ("grammar_choice", "【星期介词】We have English and music ___ Wednesdays.", ["on", "in", "at", "of"], 0, "具体星期几前面用介词 on。"),
        ],
        6: [
            ("grammar_choice", "【小升初过去时】We ___ to the science museum last weekend.", ["went", "go", "goes", "going"], 0, "last weekend 提示一般过去时，go 的过去式是 went。"),
            ("grammar_choice", "【小升初比较级】An elephant is much ___ than a rabbit.", ["heavier", "heavy", "heaviest", "more heavy"], 0, "than 提示比较级，heavy 变 y 为 i 加 er 得 heavier。"),
            ("grammar_choice", "【小升初将来时】She ___ visit her grandparents next Sunday.", ["is going to", "are going to", "am going to", "was going to"], 0, "next Sunday 提示一般将来时，主语 She 搭配 is going to。"),
            ("reading_choice", "【小升初推理】— How did you go to Shanghai? — ___.", ["By high-speed train.", "Last week.", "With my parents.", "It was great."], 0, "How 询问交通方式，用 By + 交通工具回答。"),
        ],
    }
    for g in (3, 4, 5, 6):
        extras = samples[g]
        for node in nodes_by_grade.get(g, []):
            nk = node["key"]
            cur = bank.get(nk)
            if not cur:
                continue
            for idx, (qt, stem, opts, cidx, exp) in enumerate(extras, start=1):
                cur.append({
                    "id": f"{nk}-pex{idx}",
                    "nodeKey": nk,
                    "grade": g,
                    "questionType": qt,
                    "level": "hard",
                    "text": stem,
                    "options": opts,
                    "correctIndex": cidx,
                    "answer": opts[cidx],
                    "acceptableAnswers": [opts[cidx]],
                    "explanation": exp,
                    "marks": 2,
                })


    # The four grammar/reading sprints need five distinct grammar stems.
    # Keep existing IDs stable and add only the missing reviewed questions.
    grammar_additions = {
        3: [
            ('I ___ a red bag.', ['have', 'has', 'am', 'is'], '主语 I 搭配 have。'),
            ('___ you like apples?', ['Do', 'Does', 'Is', 'Are'], '一般现在时，主语 you 用 Do 提问。'),
            ('This ___ my pencil.', ['is', 'are', 'am', 'be'], 'This 指单个事物，后接 is。'),
        ],
        4: [
            ('These ___ my new shoes.', ['are', 'is', 'am', 'be'], 'These 指复数，后接 are。'),
            ('___ she have a science book?', ['Does', 'Do', 'Is', 'Are'], '一般现在时，主语 she 用 Does 提问。'),
            (
                'The cat is ___ the box. You can see it through the open lid.',
                ['in', 'at', 'from', 'to'],
                '表示在盒子里面用 in。',
            ),
        ],
        5: [
            (
                'There ___ a river beside our village.',
                ['is', 'are', 'am', 'be'],
                'a river 是单数，用 There is。',
            ),
            (
                'Mike ___ TV every Saturday evening.',
                ['watches', 'watch', 'watching', 'to watch'],
                '一般现在时，Mike 是第三人称单数，用 watches。',
            ),
        ],
        6: [
            (
                'I ___ my grandparents yesterday.',
                ['visited', 'visit', 'visits', 'visiting'],
                'yesterday 表示过去，用 visited。',
            ),
            (
                'This pencil is 10 cm long. That one is 15 cm long. That pencil is ___.',
                ['longer', 'long', 'longest', 'the long'],
                '两支铅笔比较长度，用比较级 longer。',
            ),
        ],
    }
    for grade, extra_items in grammar_additions.items():
        for domain, (stem, options, explanation) in enumerate(extra_items, start=1):
            key = ("" if grade == 5 else f"G{grade}-") + f"E{domain}-1"
            if key in bank:
                bank[key].append({
                    "id": f"{key}-grammar-extra-1", "nodeKey": key, "grade": grade,
                    "questionType": "grammar_choice", "level": "hard",
                    "text": stem, "options": options, "correctIndex": 0,
                    "answer": options[0], "acceptableAnswers": [options[0]],
                    "explanation": explanation, "marks": 2,
                })


PRIMARY_EXTRA_ENGLISH_SPRINTS: dict[int, list[dict[str, Any]]] = {
    g: [{
        "slug": f"g{g}-english-grammar-reading-sprint",
        "subject": "英语",
        "grade": g,
        "title": f"{g}年级·语法纠错与语篇综合专项",
        "subtitle": "高频易错语法与情景阅读限时冲刺",
        "icon": "🔥",
        "timeLimitSec": 600,
        "questionCount": 10,
        "timingMode": "overall",
        "perQuestionSec": 0,
        "maxPlays": 0,
        "nodeKeys": [
            ("" if g == 5 else f"G{g}-") + key
            for key in ("E1-1", "E2-1", "E3-1", "E4-1", "E4-3", "E4-4")
        ],
        "typeMix": {"grammar_choice": 5, "reading_choice": 5},
    }]
    for g in (3, 4, 5, 6)
}


__all__ = [
    "PRIMARY_EXTRA_CHINESE_SPRINTS",
    "PRIMARY_EXTRA_ENGLISH_SPRINTS",
    "PRIMARY_EXTRA_MATH_SPRINTS",
    "augment_primary_chinese_bank",
    "augment_primary_english_bank",
    "build_primary_math_extra_six",
]
