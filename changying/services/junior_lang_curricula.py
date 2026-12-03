"""人教版/统编版 7、8、9 年级（初中）语文与英语内置星图节点及题库.

- 7上/7下、8上/8下、9上按同步核心考点组织；
- 9下按「中考一轮基础 + 二轮专题 + 三轮全真模拟」组织；
- 题目字段与 chinese_builtin_map / english_builtin_map 完全兼容。
"""
from __future__ import annotations

from typing import Any


def _cq(
    qid: str,
    node_key: str,
    qtype: str,
    level: str,
    text: str,
    answer: str,
    explanation: str,
    *,
    options: list[str] | None = None,
    correct_index: int | None = None,
    grade: int = 7,
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "id": qid,
        "nodeKey": node_key,
        "grade": grade,
        "questionType": qtype,
        "level": level,
        "text": text,
        "answer": answer,
        "acceptableAnswers": [answer],
        "explanation": explanation,
        "marks": 2 if qtype in ("reading_choice", "sentence_choice", "vocab_choice") else 3,
    }
    if options is not None:
        item["options"] = options
        item["correctIndex"] = 0 if correct_index is None else correct_index
    return item


def _eq(
    qid: str,
    node_key: str,
    qtype: str,
    level: str,
    text: str,
    answer: str,
    explanation: str,
    *,
    options: list[str] | None = None,
    correct_index: int | None = None,
    grade: int = 7,
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "id": qid,
        "nodeKey": node_key,
        "grade": grade,
        "questionType": qtype,
        "level": level,
        "text": text,
        "answer": answer,
        "acceptableAnswers": [answer],
        "explanation": explanation,
        "marks": 2,
    }
    if options is not None:
        item["options"] = options
        item["correctIndex"] = 0 if correct_index is None else correct_index
    return item


# ==================== 初中语文 (G7 / G8 / G9) ====================

CHINESE_G7_NODES: list[dict[str, Any]] = [
    {"key": "G7-C1-1", "name": "七年级易错字音字形", "domain": "vocab", "icon": "📝", "grade": 7},
    {"key": "G7-C1-2", "name": "成语语境辨析与词义", "domain": "vocab", "icon": "📖", "grade": 7},
    {"key": "G7-C2-1", "name": "病句修改（搭配与语序）", "domain": "sentence", "icon": "🔧", "grade": 7},
    {"key": "G7-C2-2", "name": "修辞手法与句子仿写", "domain": "sentence", "icon": "✨", "grade": 7},
    {"key": "G7-C3-1", "name": "七年级古诗词默写与赏析", "domain": "classics", "icon": "🎋", "grade": 7},
    {"key": "G7-C3-2", "name": "文言实词（《论语》《世说新语》）", "domain": "classics", "icon": "📜", "grade": 7},
    {"key": "G7-C4-1", "name": "记叙文线索与人物描写", "domain": "reading", "icon": "🎯", "grade": 7},
    {"key": "G7-C4-2", "name": "初中记叙文审题与立意", "domain": "reading", "icon": "🖋️", "grade": 7},
]

CHINESE_G8_NODES: list[dict[str, Any]] = [
    {"key": "G8-C1-1", "name": "八年级高频字词与文学常识", "domain": "vocab", "icon": "📝", "grade": 8},
    {"key": "G8-C1-2", "name": "新闻与传记语言特点", "domain": "vocab", "icon": "📰", "grade": 8},
    {"key": "G8-C2-1", "name": "复句关系与衔接排序", "domain": "sentence", "icon": "🔗", "grade": 8},
    {"key": "G8-C2-2", "name": "病句辨析（成分残缺/杂糅）", "domain": "sentence", "icon": "🔧", "grade": 8},
    {"key": "G8-C3-1", "name": "山水游记文言实词虚词", "domain": "classics", "icon": "⛰️", "grade": 8},
    {"key": "G8-C3-2", "name": "八年级律诗绝句意象赏析", "domain": "classics", "icon": "🎋", "grade": 8},
    {"key": "G8-C4-1", "name": "说明文方法与语言准确性", "domain": "reading", "icon": "🔬", "grade": 8},
    {"key": "G8-C4-2", "name": "名著导读与人物专题", "domain": "reading", "icon": "📚", "grade": 8},
]

CHINESE_G9_NODES: list[dict[str, Any]] = [
    {"key": "G9-C1-1", "name": "中考一轮·字音字形成语全覆盖", "domain": "vocab", "icon": "🎯", "grade": 9},
    {"key": "G9-C1-2", "name": "中考一轮·名著与传统文化常识", "domain": "vocab", "icon": "🏛️", "grade": 9},
    {"key": "G9-C2-1", "name": "中考一轮·病句排序与综合性学习", "domain": "sentence", "icon": "🔧", "grade": 9},
    {"key": "G9-C2-2", "name": "九上同步·议论文论点与论证", "domain": "sentence", "icon": "⚖️", "grade": 9},
    {"key": "G9-C3-1", "name": "中考二轮·课内外文言对比阅读", "domain": "classics", "icon": "📜", "grade": 9},
    {"key": "G9-C3-2", "name": "中考二轮·古诗词情感主旨鉴赏", "domain": "classics", "icon": "🎋", "grade": 9},
    {"key": "G9-C4-1", "name": "中考二轮·现代文阅读高频题型", "domain": "reading", "icon": "🔍", "grade": 9},
    {"key": "G9-C4-2", "name": "中考三轮·全真模拟与高分作文", "domain": "reading", "icon": "🏆", "grade": 9},
]


def _build_chinese_junior_bank(nodes: list[dict[str, Any]], grade: int) -> dict[str, list[dict[str, Any]]]:
    bank: dict[str, list[dict[str, Any]]] = {}
    samples = {
        7: [
            ("下列加点字注音完全正确的一项是（  ）", ["酝酿（niàng） 静谧（mì）", "粗犷（kuàng） 贮蓄（zhù）", "吝啬（sè） 莅临（wèi）", "确凿（zuò） 徘徊（huái）"], 0, "“酝酿”读 niàng，“静谧”读 mì；“犷”读 guǎng，“莅”读 lì，“凿”读 záo。"),
            ("“学而不思则罔，思而不学则殆”中“罔”的意思是（  ）", ["迷惑，意思是感到迷茫而无所适从", "危险", "忘记", "网罗"], 0, "《论语》名句：“罔”指迷惑，“殆”指疑惑。"),
            ("下列句子没有语病的一项是（  ）", ["通过这次研学活动，同学们开阔了眼界。", "能否坚持每天阅读，是提高语文成绩的关键。", "校园里到处回荡着同学们的欢声笑语和一张张笑脸。", "为了防止不再发生安全事故，学校加强了值班巡查。"], 0, "B 两面对一面，C 搭配不当，D 否定不当。"),
            ("《观沧海》中展现曹操博大胸襟的千古名句是“日月之行，若出其中；（  ）”。", ["星汉灿烂，若出其里", "水何澹澹，山岛竦峙", "秋风萧瑟，洪波涌起", "潮平两岸阔，风正一帆悬"], 0, "“星汉灿烂，若出其里”以奇特想象抒发建功立业的豪情。"),
            ("记叙文开头“盼望着，盼望着，东风来了，春天的脚步近了”运用的修辞是（  ）", ["反复与拟人", "夸张与对偶", "设问与反问", "借代与排比"], 0, "“盼望着，盼望着”是反复，“脚步近了”是拟人。"),
        ],
        8: [
            ("《三峡》中“虽乘奔御风，不以疾也”里的“奔”意思是（  ）", ["飞奔的马", "奔跑", "急流", "疾风"], 0, "词类活用：动词作名词，指飞奔的马。"),
            ("说明文“赵州桥全长 50.82 米，两端宽 9.6 米”主要运用的说明方法是（  ）", ["列数字", "打比方", "作比较", "举例子"], 0, "用具体精确的数据说明事物特征，属于列数字。"),
            ("下列诗句中体现“托物言志”或“借景抒情”且属于律诗颔联的是（  ）", ["晴川历历汉阳树，芳草萋萋鹦鹉洲", "大漠孤烟直，长河落日圆", "采菊东篱下，悠然见南山", "海内存知己，天涯若比邻"], 1, "《使至塞上》颈联/颔联以壮阔边塞景象写孤寂豪迈之情。"),
            ("关于新闻消息的结构，最核心、概括全篇主要事实的部分是（  ）", ["导语", "背景", "结语", "副标题"], 0, "消息的导语通常位于第一段，简明扼要地揭示核心事实。"),
            ("下列句子中关联词使用恰当的一项是（  ）", ["只有坚持独立思考，才能在阅读中获得真知。", "虽然天气很冷，所以大家依然坚持晨跑。", "既然他已经出发了，但是我们还是再等等。", "因为路途遥远，或者我们早点出发。"], 0, "“只有……才……”表必要条件，搭配准确。"),
        ],
        9: [
            ("【中考一轮】《岳阳楼记》中“先天下之忧而忧，后天下之乐而乐”体现的作者情怀是（  ）", ["以天下为己任的政治抱负与忧乐情怀", "隐居山林的闲适超脱", "怀才不遇的愤懑消沉", "羁旅思乡的凄凉孤寂"], 0, "范仲淹借古仁人之心抒发忧国忧民的崇高志向。"),
            ("【中考一轮】议论文中，用确凿的典型事例来证明中心论点的论证方法是（  ）", ["举例论证", "比喻论证", "对比论证", "道理论证"], 0, "列举具体事例证明论点属于举例论证。"),
            ("【中考二轮】《醉翁亭记》“醉翁之意不在酒”中“意”的古今异义正确理解是（  ）", ["意趣、情趣", "意思", "料想", "意见"], 0, "此处“意”指意趣、情趣。"),
            ("【中考二轮】下列句子中标点符号使用完全正确的一项是（  ）", ["“吹面不寒杨柳风”，不错的，像母亲的手抚摸着你。", "我不知道他今天为什么没来？", "公园里开满了迎春花、桃花、海棠花……等。", "他最喜欢的书是《朝花夕拾、西游记》。"], 0, "B 陈述句误用问号，C 省略号与“等”重复，D 两本书应分开加书名号。"),
            ("【中考三轮模拟】现代文阅读中，分析文章结尾段的作用通常不包括（  ）", ["交代故事发生的时间地点背景", "照应开头或标题，使结构严谨", "点明主旨，深化情感", "留白发人深思，余味悠长"], 0, "交代时间地点背景通常是开头段的作用，而非结尾段。"),
        ],
    }
    extra_cn = {
        7: [
            ("poem_fill", "【古诗文默写】《观沧海》：水何澹澹，________。", "山岛竦峙", "曹操《观沧海》名句：水何澹澹，山岛竦峙。"),
            ("poem_fill", "【古诗文默写】《次北固山下》：海日生残夜，________。", "江春入旧年", "王湾《次北固山下》名句：海日生残夜，江春入旧年。"),
            ("poem_fill", "【文言实词填空】“温故而知新”中“故”的意思是________（填两字词语）。", "旧知识", "“故”指学过的旧知识。"),
            ("reading_choice", "【高阶迁移】下列加点“之”字用法与“学而时习之”相同的一项是（  ）", "代词，代指学过的知识（如“知之者不如好之者”）", "两者均为代词，作动词宾语。"),
            ("reading_choice", "【现代文结构】记叙文中间段落写一段回忆（插叙），其核心作用不包括（  ）", "交代文章发表的报刊名称", "插叙作用为补充背景、丰满人物、推动情节或埋下伏笔。"),
            ("reading_choice", "【名著深度】《朝花夕拾》中既写长妈妈的迷信啰嗦，又写她买《山海经》，这种写法是（  ）", "欲扬先抑，使人物真实立体", "先写缺点再写感人之处，突出长妈妈的善良质朴。"),
            ("poem_fill", "【高阶默写】《闻王昌龄左迁龙标遥有此寄》：我寄愁心与明月，________。", "随君直到夜郎西", "李白借明月寄托对友人的牵挂。"),
        ],
        8: [
            ("poem_fill", "【古诗文默写】《使至塞上》：大漠孤烟直，________。", "长河落日圆", "王维《使至塞上》名句：大漠孤烟直，长河落日圆。"),
            ("poem_fill", "【古诗文默写】《春望》：感时花溅泪，________。", "恨别鸟惊心", "杜甫《春望》名句：感时花溅泪，恨别鸟惊心。"),
            ("poem_fill", "【文言实词填空】《记承天寺夜游》“念无与为乐者”中“念”的意思是________。", "考虑", "“念”在此处意为考虑、想到。"),
            ("reading_choice", "【高阶赏析】《记承天寺夜游》中“何夜无月？何处无竹柏？但少闲人如吾两人者耳”流露的复杂情感是（  ）", "贬谪的悲凉、人生的感慨与赏月的欣喜旷达交织", "苏轼“闲人”二字蕴含多重复杂心境。"),
            ("reading_choice", "【说明文高阶】说明文中“大约”“几乎”这类限制性副词不能删去，体现了说明文语言的（  ）", "准确性与严密性", "删除后表意过于绝对，与客观事实不符。"),
            ("reading_choice", "【名著深度】《红星照耀中国》作为纪实文学，最突出的写作特点是（  ）", "用客观事实说话，融新闻报道与人物特写于一体", "斯诺通过实地采访真实记录中国工农红军。"),
            ("poem_fill", "【高阶默写】《钱塘湖春行》：几处早莺争暖树，________。", "谁家新燕啄春泥", "白居易以早莺新燕描绘早春生机。"),
        ],
        9: [
            ("poem_fill", "【中考默写】《岳阳楼记》：先天下之忧而忧，________。", "后天下之乐而乐", "范仲淹《岳阳楼记》核心主旨句。"),
            ("poem_fill", "【中考默写】《行路难》：长风破浪会有时，________。", "直挂云帆济沧海", "李白《行路难》千古励志名句。"),
            ("poem_fill", "【中考文言】《醉翁亭记》“峰回路转”中“回”的意思是________。", "曲折回环", "“回”指曲折回环。"),
            ("reading_choice", "【中考文言迁移】课外文言中“尝过其门”的“尝”与课内“予尝求古仁人之心”意思相同，均译为（  ）", "曾经", "文言高频实词迁移：“尝”译为“曾经”。"),
            ("reading_choice", "【中考议论文】议论文开头引用名人名言或社会热点现象，其作用通常是（  ）", "引出中心论点（或论题），充当道理论据并激发读者兴趣", "中考议论文开头段作用标准答题维度。"),
            ("reading_choice", "【中考作文立意】面对半命题作文《____，让我读懂了坚持》，想写出高分立意最关键的是（  ）", "选一个具体细微的真实事件，写出从动摇到突破的心理细节变化", "以小见大、细节传神、情感真挚是中考一类文核心。"),
            ("poem_fill", "【中考默写】《酬乐天扬州初逢席上见赠》：沉舟侧畔千帆过，________。", "病树前头万木春", "刘禹锡借自然景物揭示新陈代谢的哲理。"),
        ],
    }
    base = samples[grade]
    extras = extra_cn[grade]
    for node in nodes:
        nk = node["key"]
        bank[nk] = [
            _cq(
                f"{nk}-{idx}",
                nk,
                "reading_choice" if node["domain"] == "reading" else "sentence_choice",
                "basic" if idx <= 2 else ("medium" if idx <= 4 else "hard"),
                f"[{node['name']}] {stem}",
                opts[cidx],
                exp,
                options=opts,
                correct_index=cidx,
                grade=grade,
            )
            for idx, (stem, opts, cidx, exp) in enumerate(base, start=1)
        ] + [
            _cq(
                f"{nk}-{5 + eidx}",
                nk,
                qt,
                "medium" if eidx < 3 else "hard",
                f"[{node['name']}] {stem}",
                ans,
                exp,
                grade=grade,
            )
            for eidx, (qt, stem, ans, exp) in enumerate(extras, start=1)
        ]
    return bank


CHINESE_G7_QUESTIONS = _build_chinese_junior_bank(CHINESE_G7_NODES, 7)
CHINESE_G8_QUESTIONS = _build_chinese_junior_bank(CHINESE_G8_NODES, 8)
CHINESE_G9_QUESTIONS = _build_chinese_junior_bank(CHINESE_G9_NODES, 9)


# ==================== 初中英语 (G7 / G8 / G9) ====================

ENGLISH_G7_NODES: list[dict[str, Any]] = [
    {"key": "G7-E1-1", "name": "七年级核心词汇与短语", "domain": "vocab", "icon": "🔤", "grade": 7},
    {"key": "G7-E1-2", "name": "名词单复数与名词所有格", "domain": "vocab", "icon": "📦", "grade": 7},
    {"key": "G7-E2-1", "name": "一般现在时与现在进行时", "domain": "grammar", "icon": "⏱️", "grade": 7},
    {"key": "G7-E2-2", "name": "一般过去时与情态动词", "domain": "grammar", "icon": "⚙️", "grade": 7},
    {"key": "G7-E3-1", "name": "校园与日常交际用语", "domain": "listening", "icon": "🎧", "grade": 7},
    {"key": "G7-E3-2", "name": "问路指路与购物点餐", "domain": "listening", "icon": "🗺️", "grade": 7},
    {"key": "G7-E4-1", "name": "七年级完形填空语境推断", "domain": "reading", "icon": "📝", "grade": 7},
    {"key": "G7-E4-2", "name": "短文细节理解与主旨判断", "domain": "reading", "icon": "🔍", "grade": 7},
]

ENGLISH_G8_NODES: list[dict[str, Any]] = [
    {"key": "G8-E1-1", "name": "八年级高频词形变换", "domain": "vocab", "icon": "🔤", "grade": 8},
    {"key": "G8-E1-2", "name": "形容词副词比较级与最高级", "domain": "vocab", "icon": "📊", "grade": 8},
    {"key": "G8-E2-1", "name": "过去进行时与一般将来时", "domain": "grammar", "icon": "⏱️", "grade": 8},
    {"key": "G8-E2-2", "name": "现在完成时（for/since）", "domain": "grammar", "icon": "✅", "grade": 8},
    {"key": "G8-E3-1", "name": "建议请求与礼貌应答", "domain": "listening", "icon": "💬", "grade": 8},
    {"key": "G8-E3-2", "name": "长对话关键信息捕捉", "domain": "listening", "icon": "🎧", "grade": 8},
    {"key": "G8-E4-1", "name": "八年级完形填空逻辑衔接", "domain": "reading", "icon": "📝", "grade": 8},
    {"key": "G8-E4-2", "name": "推理判断与词义猜测", "domain": "reading", "icon": "🔍", "grade": 8},
]

ENGLISH_G9_NODES: list[dict[str, Any]] = [
    {"key": "G9-E1-1", "name": "中考一轮·高频核心词与固定搭配", "domain": "vocab", "icon": "🎯", "grade": 9},
    {"key": "G9-E1-2", "name": "中考一轮·词性转换与语篇填空", "domain": "vocab", "icon": "🔤", "grade": 9},
    {"key": "G9-E2-1", "name": "九上同步·被动语态与宾语从句", "domain": "grammar", "icon": "⚙️", "grade": 9},
    {"key": "G9-E2-2", "name": "中考二轮·定语从句与状语从句", "domain": "grammar", "icon": "🔗", "grade": 9},
    {"key": "G9-E3-1", "name": "中考二轮·情景交际与听力精练", "domain": "listening", "icon": "🎧", "grade": 9},
    {"key": "G9-E3-2", "name": "中考二轮·非谓语动词高频考点", "domain": "listening", "icon": "✨", "grade": 9},
    {"key": "G9-E4-1", "name": "中考二轮·完形与阅读压轴专题", "domain": "reading", "icon": "🔍", "grade": 9},
    {"key": "G9-E4-2", "name": "中考三轮·全真模拟冲刺演练", "domain": "reading", "icon": "🏆", "grade": 9},
]


def _build_english_junior_bank(nodes: list[dict[str, Any]], grade: int) -> dict[str, list[dict[str, Any]]]:
    bank: dict[str, list[dict[str, Any]]] = {}
    samples = {
        7: [
            ("She usually ___ to school by bike, but today she is walking.", ["goes", "go", "went", "going"], 0, "usually 提示一般现在时，主语 she 为第三人称单数，用 goes。"),
            ("Look! The students ___ basketball on the playground.", ["are playing", "play", "played", "plays"], 0, "Look! 提示现在进行时，主语复数用 are playing。"),
            ("— ___ do you go to the library? — Twice a week.", ["How often", "How long", "How far", "How many"], 0, "回答频率 Twice a week 用 How often 提问。"),
            ("There ___ some milk and two apples on the table.", ["is", "are", "were", "be"], 0, "There be 句型遵循就近原则，milk 为不可数名词，用 is。"),
            ("He ___ his homework yesterday evening.", ["finished", "finishes", "finish", "is finishing"], 0, "yesterday evening 提示一般过去时，用 finished。"),
        ],
        8: [
            ("Mount Qomolangma is ___ mountain in the world.", ["the highest", "higher", "high", "highest"], 0, "in the world 表示最高级范围，形容词最高级前加 the。"),
            ("I ___ in this city since 2020.", ["have lived", "lived", "live", "am living"], 0, "since + 过去时间点通常与现在完成时连用，用 have lived。"),
            ("While my mother ___ dinner, the telephone rang.", ["was cooking", "cooked", "cooks", "is cooking"], 0, "While 引导的从句强调过去某时刻正在进行的动作，用过去进行时。"),
            ("— Could you please help me carry the box? — ___.", ["Sure, no problem.", "Yes, I could.", "No, I couldn't.", "Never mind."], 0, "Could you please 表示委婉请求，肯定回答用 Sure / Of course，不用 could。"),
            ("He works much ___ than before.", ["harder", "hard", "hardest", "more hard"], 0, "than 提示比较级，hard 的比较级是 harder。"),
        ],
        9: [
            ("【中考一轮】The bridge ___ in 2022 and it makes travel much easier.", ["was built", "built", "is built", "builds"], 0, "bridge 与 build 为被动关系，in 2022 提示一般过去时被动语态 was built。"),
            ("【中考一轮】Could you tell me ___?", ["where the post office is", "where is the post office", "where was the post office", "where the post office was"], 0, "宾语从句必须用陈述句语序，且询问客观位置用一般现在时。"),
            ("【中考二轮】The boy ___ is wearing a blue jacket is my cousin.", ["who", "which", "whom", "whose"], 0, "先行词 the boy 指人且在定语从句中作主语，用关系代词 who。"),
            ("【中考二轮】We will go for a picnic if it ___ tomorrow.", ["doesn't rain", "won't rain", "didn't rain", "isn't rain"], 0, "if 引导条件状语从句遵循“主将从现”，从句用一般现在时 doesn't rain。"),
            ("【中考三轮模拟】It's important for students ___ good learning habits.", ["to develop", "developing", "develop", "developed"], 0, "固定句型 It's + adj. + for sb. + to do sth.。"),
        ],
    }
    extra_en = {
        7: [
            ("word_fill", "【词形填空】Tom ___ (go) to school by bus every morning.", "goes", "主语 Tom 为三单，一般现在时用 goes。"),
            ("word_fill", "【词形填空】There are three ___ (tomato) on the plate.", "tomatoes", "tomato 的复数形式加 -es，为 tomatoes。"),
            ("word_fill", "【词形填空】Listen! The girl is ___ (sing) an English song.", "singing", "Listen! 提示现在进行时，填 singing。"),
            ("word_fill", "【同义句转换】He walks to school. = He goes to school on ___.", "foot", "walk to... = go to... on foot。"),
            ("word_fill", "【语篇填空】My sister enjoys ___ (read) science fiction before bed.", "reading", "enjoy doing sth. 固定搭配，填 reading。"),
            ("word_fill", "【高阶词形】Please keep ___ (quietly -> 形容词) in the library.", "quiet", "keep + 形容词表示保持某种状态，填 quiet。"),
            ("word_fill", "【句型改写】Did they visit the museum? Yes, they ___.", "did", "一般过去时一般疑问句肯定简略回答用 did。"),
        ],
        8: [
            ("word_fill", "【词形填空】This book is much ___ (interesting) than that one.", "more interesting", "多音节形容词比较级前加 more。"),
            ("word_fill", "【词形填空】She has ___ (live) in Beijing for five years.", "lived", "for five years 提示现在完成时，live 过去分词为 lived。"),
            ("word_fill", "【词形填空】He runs ___ (fast) than his brother.", "faster", "than 提示比较级，填 faster。"),
            ("word_fill", "【同义句转换】He is too young to drive. = He is not ___ enough to drive.", "old", "too...to... 与 not...enough to... 互换，young 反义词为 old。"),
            ("word_fill", "【语篇填空】Neither my brother nor I ___ (be) interested in video games.", "am", "neither...nor... 就近原则，靠近动词的主语是 I，用 am。"),
            ("word_fill", "【高阶词形】Thanks for your ___ (invite) to the party.", "invitation", "形容词性物主代词 your 后接名词 invitation。"),
            ("word_fill", "【完成时转换】The movie started 10 minutes ago. = The movie has been ___ for 10 minutes.", "on", "延续性表达：start -> be on。"),
        ],
        9: [
            ("word_fill", "【中考词形】The museum was ___ (build) in 2018.", "built", "一般过去时被动语态 was + 过去分词 built。"),
            ("word_fill", "【中考词形】It is necessary for us ___ (protect) the environment.", "to protect", "It is + adj. + for sb. + to do sth.。"),
            ("word_fill", "【中考词形】If it ___ (rain) tomorrow, we will stay at home.", "rains", "条件状语从句主将从现，主语 it 为三单，填 rains。"),
            ("word_fill", "【中考从句】I don't know ___ (是否) he will come to the meeting.", "whether", "宾语从句表“是否”用 whether 或 if。"),
            ("word_fill", "【中考同义转换】The problem is so hard that I can't solve it. = It is ___ hard for me to solve.", "too", "so...that...can't 转换为 too...to...。"),
            ("word_fill", "【中考词性转换】The scientist made a great ___ (discover) last year.", "discovery", "a great 后接单数名词 discovery。"),
            ("word_fill", "【中考被动转换】People speak English widely. = English is widely ___ by people.", "spoken", "被动语态 is + 过去分词 spoken。"),
        ],
    }
    base = samples[grade]
    extras = extra_en[grade]
    for node in nodes:
        nk = node["key"]
        bank[nk] = [
            _eq(
                f"{nk}-{idx}",
                nk,
                "grammar_choice" if node["domain"] in ("grammar", "vocab") else "reading_choice",
                "basic" if idx <= 2 else ("medium" if idx <= 4 else "hard"),
                f"[{node['name']}] {stem}",
                opts[cidx],
                exp,
                options=opts,
                correct_index=cidx,
                grade=grade,
            )
            for idx, (stem, opts, cidx, exp) in enumerate(base, start=1)
        ] + [
            _eq(
                f"{nk}-{5 + eidx}",
                nk,
                qt,
                "medium" if eidx < 3 else "hard",
                f"[{node['name']}] {stem}",
                ans,
                exp,
                grade=grade,
            )
            for eidx, (qt, stem, ans, exp) in enumerate(extras, start=1)
        ]
    return bank


ENGLISH_G7_QUESTIONS = _build_english_junior_bank(ENGLISH_G7_NODES, 7)
ENGLISH_G8_QUESTIONS = _build_english_junior_bank(ENGLISH_G8_NODES, 8)
ENGLISH_G9_QUESTIONS = _build_english_junior_bank(ENGLISH_G9_NODES, 9)


def _make_lang_sprints(subject: str, grade: int, nodes: list[dict[str, Any]], specs: list[tuple[str, str, str, str, list[str]]]) -> list[dict[str, Any]]:
    qtype = "reading_choice" if subject == "语文" else "grammar_choice"
    return [
        {
            "slug": slug,
            "subject": subject,
            "grade": grade,
            "title": title,
            "subtitle": sub,
            "icon": icon,
            "timeLimitSec": 720 if grade == 9 else 600,
            "questionCount": 8,
            "nodeKeys": nkeys,
            "typeMix": {qtype: 8},
        }
        for slug, title, sub, icon, nkeys in specs
    ]


CHINESE_G7_SPRINTS = _make_lang_sprints("语文", 7, CHINESE_G7_NODES, [
    ("g7-chinese-vocab-sprint", "七年级·字词成语与病句专项", "易错字音字形与病句修改", "📝", ["G7-C1-1", "G7-C1-2", "G7-C2-1"]),
    ("g7-chinese-classics-sprint", "七年级·古诗词与文言实词专项", "《论语》《世说新语》精练", "🎋", ["G7-C3-1", "G7-C3-2"]),
    ("g7-chinese-reading-sprint", "七年级·现代文记叙文阅读专项", "人物描写与修辞赏析", "🎯", ["G7-C2-2", "G7-C4-1"]),
    ("g7-chinese-comprehensive-sprint", "七年级·语文期中期末综合冲刺", "全板块限时综合演练", "🏆", ["G7-C1-1", "G7-C2-1", "G7-C3-1", "G7-C4-2"]),
])
CHINESE_G8_SPRINTS = _make_lang_sprints("语文", 8, CHINESE_G8_NODES, [
    ("g8-chinese-vocab-sprint", "八年级·字词复句与病句专项", "高频字词与复句衔接排序", "📝", ["G8-C1-1", "G8-C2-1", "G8-C2-2"]),
    ("g8-chinese-classics-sprint", "八年级·山水游记文言与律诗专项", "文言实虚词与律诗意象", "⛰️", ["G8-C3-1", "G8-C3-2"]),
    ("g8-chinese-reading-sprint", "八年级·说明文与新闻阅读专项", "说明方法与新闻导语提炼", "🔬", ["G8-C1-2", "G8-C4-1"]),
    ("g8-chinese-comprehensive-sprint", "八年级·名著与综合提分冲刺", "全板块限时综合演练", "🏆", ["G8-C1-1", "G8-C3-1", "G8-C4-1", "G8-C4-2"]),
])
CHINESE_G9_SPRINTS = _make_lang_sprints("语文", 9, CHINESE_G9_NODES, [
    ("g9-chinese-zhongkao-r1-sprint", "中考一轮·字词病句与名著过关", "中考基础积累零失分", "🎯", ["G9-C1-1", "G9-C1-2", "G9-C2-1"]),
    ("g9-chinese-zhongkao-r2-classics", "中考二轮·文言对比与古诗词鉴赏", "课内外文言高频考点", "📜", ["G9-C3-1", "G9-C3-2"]),
    ("g9-chinese-zhongkao-r2-reading", "中考二轮·现代文与议论文专题", "记叙/议论文核心答题模板", "🔍", ["G9-C2-2", "G9-C4-1"]),
    ("g9-chinese-zhongkao-r3-mock", "中考三轮·语文全真模拟冲刺", "中考限时全真综合演练", "🏆", ["G9-C1-1", "G9-C3-1", "G9-C4-1", "G9-C4-2"]),
])

ENGLISH_G7_SPRINTS = _make_lang_sprints("英语", 7, ENGLISH_G7_NODES, [
    ("g7-english-vocab-sprint", "七年级·核心词汇与名词专项", "词形变化与名词所有格", "🔤", ["G7-E1-1", "G7-E1-2"]),
    ("g7-english-grammar-sprint", "七年级·三大基础时态专项", "一般现在/现在进行/一般过去时", "⏱️", ["G7-E2-1", "G7-E2-2"]),
    ("g7-english-listening-sprint", "七年级·情景交际与日常对话", "校园问路与购物点餐", "🎧", ["G7-E3-1", "G7-E3-2"]),
    ("g7-english-reading-sprint", "七年级·完形填空与短文阅读", "语境推断与细节定位", "📝", ["G7-E4-1", "G7-E4-2"]),
])
ENGLISH_G8_SPRINTS = _make_lang_sprints("英语", 8, ENGLISH_G8_NODES, [
    ("g8-english-vocab-sprint", "八年级·词形变换与比较级专项", "形容词副词比较级最高级", "📊", ["G8-E1-1", "G8-E1-2"]),
    ("g8-english-grammar-sprint", "八年级·现在完成时与过去进行时", "for/since 与时态辨析", "✅", ["G8-E2-1", "G8-E2-2"]),
    ("g8-english-listening-sprint", "八年级·礼貌请求与长对话专项", "委婉应答与信息捕捉", "💬", ["G8-E3-1", "G8-E3-2"]),
    ("g8-english-reading-sprint", "八年级·完形逻辑与阅读推理", "上下文衔接与词义猜测", "🔍", ["G8-E4-1", "G8-E4-2"]),
])
ENGLISH_G9_SPRINTS = _make_lang_sprints("英语", 9, ENGLISH_G9_NODES, [
    ("g9-english-zhongkao-r1-sprint", "中考一轮·高频词汇与语法基础", "词性转换、被动语态与宾语从句", "🎯", ["G9-E1-1", "G9-E1-2", "G9-E2-1"]),
    ("g9-english-zhongkao-r2-clause", "中考二轮·三大从句与非谓语专题", "定语/状语从句与非谓语动词", "🔗", ["G9-E2-2", "G9-E3-2"]),
    ("g9-english-zhongkao-r2-reading", "中考二轮·完形阅读压轴专题", "中考高频语篇精准提分", "🔍", ["G9-E3-1", "G9-E4-1"]),
    ("g9-english-zhongkao-r3-mock", "中考三轮·英语全真模拟冲刺", "中考限时全真综合演练", "🏆", ["G9-E1-1", "G9-E2-2", "G9-E4-1", "G9-E4-2"]),
])


__all__ = [
    "CHINESE_G7_NODES",
    "CHINESE_G7_QUESTIONS",
    "CHINESE_G7_SPRINTS",
    "CHINESE_G8_NODES",
    "CHINESE_G8_QUESTIONS",
    "CHINESE_G8_SPRINTS",
    "CHINESE_G9_NODES",
    "CHINESE_G9_QUESTIONS",
    "CHINESE_G9_SPRINTS",
    "ENGLISH_G7_NODES",
    "ENGLISH_G7_QUESTIONS",
    "ENGLISH_G7_SPRINTS",
    "ENGLISH_G8_NODES",
    "ENGLISH_G8_QUESTIONS",
    "ENGLISH_G8_SPRINTS",
    "ENGLISH_G9_NODES",
    "ENGLISH_G9_QUESTIONS",
    "ENGLISH_G9_SPRINTS",
]
