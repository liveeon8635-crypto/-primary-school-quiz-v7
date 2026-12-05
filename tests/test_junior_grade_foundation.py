"""Phase 1 tests for Junior High (Grades 7, 8, 9) foundation & stage isolation."""
from __future__ import annotations

from changying.services import arena_grade_profiles as agp
from changying.services import battle_matchmaking as bm
from changying.services import chinese_ai_grader as cag
from changying.services import chinese_builtin_map as cbm
from changying.services import chinese_exam_sprints as ces
from changying.services import courseware_pack_installer as cpi
from changying.services import english_builtin_map as ebm
from changying.services import english_exam_sprints as ees
from changying.services import exam_sprints as mes
from changying.services import math_builtin_map as mbm
from changying.web import public_landing


def test_junior_grades_profiles_and_stage_isolation():
    assert agp.PRIMARY_GRADES == (1, 2, 3, 4, 5, 6)
    assert agp.JUNIOR_GRADES == (7, 8, 9)
    assert agp.SUPPORTED_GRADES == (1, 2, 3, 4, 5, 6, 7, 8, 9)
    assert agp.supported_grades_for_subject("数学", stage="primary") == (1, 2, 3, 4, 5, 6)
    assert agp.supported_grades_for_subject("数学", stage="junior") == (7, 8, 9)
    assert agp.supported_grades_for_subject("英语", stage="junior") == (7, 8, 9)

    p7 = agp.get_age_interaction_profile(7)
    p8 = agp.get_age_interaction_profile(8)
    p9 = agp.get_age_interaction_profile(9)

    assert p7["stage"] == "junior" and p7["stageLabel"] == "初中" and p7["tier"] == "g78_junior"
    assert p7["stemReadAloud"] is False and p7["mathKeypad"] == "none"
    assert p8["tier"] == "g78_junior" and p8["gradeLabel"] == "八年级"
    assert p9["stage"] == "junior" and p9["tier"] == "g9_zhongkao" and "中考" in p9["tierLabel"]

    # 初中学生默认只看到 7、8、9 年级胶囊（学段隔离）
    avail_junior = agp.build_available_grades(active_grade=7, student_grade=8, subject="数学")
    assert [x["grade"] for x in avail_junior] == [7, 8, 9]
    assert all(x["stage"] == "junior" and x["stageLabel"] == "初中" for x in avail_junior)
    by_g = {x["grade"]: x for x in avail_junior}
    assert by_g[7]["relation"] == "review" and by_g[7]["active"] is True
    assert by_g[8]["relation"] == "current" and by_g[8]["isCurrentGrade"] is True
    assert by_g[9]["relation"] == "advance"

    # 小学学生依然只看到小学学段（100% 向后兼容）
    avail_primary = agp.build_available_grades(active_grade=5, student_grade=5, subject="数学")
    assert [x["grade"] for x in avail_primary] == [1, 2, 3, 4, 5, 6]
    assert all(x["stage"] == "primary" for x in avail_primary)


def test_junior_chinese_grader_prompt():
    prompt_g9 = cag.build_grade_system_prompt({9})
    assert "初中语文特级教师" in prompt_g9
    assert "9年级" in prompt_g9
    assert "中考" in prompt_g9

    prompt_g5 = cag.build_grade_system_prompt({5})
    assert "小学语文特级教师" in prompt_g5


def test_junior_math_maps_7_8_9_and_zhongkao_rounds():
    for g in (7, 8, 9):
        m = mbm.get_builtin_math_map(g)
        assert m["grade"] == g and m["stage"] == "junior"
        assert len(m["units"]) == 4 and len(m["nodes"]) == 12
        for node in m["nodes"]:
            qs = mbm.generate_node_questions(node["key"], count=5, seed=3)
            assert len(qs) == 5, f"Junior Math G{g} node {node['key']} failed"
            for q in qs:
                pub = mbm.public_question(q)
                assert pub["grade"] == g and "answer" not in pub
                if q["questionType"] in ("single_choice", "true_false"):
                    assert mbm.grade_builtin_question(q, selected_index=q["correctIndex"]) is True
                else:
                    assert mbm.grade_builtin_question(q, text_answer=q["answer"]) is True

    m9 = mbm.get_builtin_math_map(9)
    unit_names = " ".join(u["name"] for u in m9["units"])
    assert "九上同步" in unit_names and "中考一轮" in unit_names and "中考二三轮" in unit_names
    all_nodes = mbm.get_all_math_nodes()
    assert "G7-M1-1" in all_nodes and "G8-M4-1" in all_nodes and "G9-M4-3" in all_nodes


def test_junior_chinese_and_english_maps_7_8_9():
    for g in (7, 8, 9):
        cn_nodes = cbm.NODES_BY_GRADE[g]
        en_nodes = ebm.NODES_BY_GRADE[g]
        assert len(cn_nodes) == 8 and len(en_nodes) == 8
        for n in cn_nodes:
            qs = cbm.QUESTION_BANK[n["key"]]
            assert len(qs) == 12 and all(q["grade"] == g for q in qs)
            assert any(q["questionType"] == "poem_fill" for q in qs)
        for n in en_nodes:
            qs = ebm.QUESTION_BANK[n["key"]]
            assert len(qs) == 12 and all(q["grade"] == g for q in qs)
            assert any(q["questionType"] == "word_fill" for q in qs)

    assert any("中考一轮" in n["name"] for n in cbm.NODES_BY_GRADE[9])
    assert any("中考三轮" in n["name"] for n in cbm.NODES_BY_GRADE[9])
    assert any("中考一轮" in n["name"] for n in ebm.NODES_BY_GRADE[9])
    assert any("中考三轮" in n["name"] for n in ebm.NODES_BY_GRADE[9])


def test_junior_demo_pack_manifest_and_discovery():
    packs = cpi.list_disk_packs()
    assert "junior-demo-pack" in packs
    manifest = cpi.load_pack_manifest("junior-demo-pack")
    assert manifest is not None
    assert manifest["grade"] == 7 and manifest["freeDemo"] is True and manifest["priceCents"] == 0
    subjects = [lesson["subject"] for lesson in manifest["lessons"]]
    assert subjects == ["数学", "语文", "英语"]


def test_junior_sprints_battle_isolation_and_welcome_link():
    for g in (7, 8, 9):
        ms = mes.list_sprints("数学", grade=g)
        cs = ces.list_sprints("语文", grade=g)
        es = ees.list_sprints("英语", grade=g)
        assert len(ms) == 4 and all(s["grade"] == g for s in ms)
        assert len(cs) == 4 and all(s["grade"] == g for s in cs)
        assert len(es) == 4 and all(s["grade"] == g for s in es)
    assert any("中考" in s["title"] for s in mes.list_sprints("数学", grade=9))
    assert any("中考" in s["title"] for s in ces.list_sprints("语文", grade=9))
    assert any("中考" in s["title"] for s in ees.list_sprints("英语", grade=9))

    # 知识对战初小严格隔离匹配：七年级学生不匹配五年级对手，自动回落系统幽灵
    me_g7 = {"student_id": 101, "school_id": 1, "class_id": 10, "grade": 7, "power": 500}
    pool = [{"student_id": 202, "school_id": 1, "class_id": 20, "grade": 5, "power": 500}]
    res = bm.match_student(me_g7, pool, seed=1)
    assert res["source"] == "system"

    # 同为初中学段（七年级 vs 八年级）允许匹配
    pool_junior = [{"student_id": 203, "school_id": 1, "class_id": 21, "grade": 8, "power": 510}]
    res_j = bm.match_student(me_g7, pool_junior, seed=1)
    assert res_j["matched"] is True and res_j["source"] == "peer"

    # /welcome 沙箱链接已修复，不再指向 404 的 /v1/training-sandbox
    from pathlib import Path
    html = Path(public_landing.__file__).read_text(encoding="utf-8")
    assert "/v1/training-sandbox" not in html and 'href="/v1/training"' in html

    # 初中数学每节点 15 题（含分类讨论、含参求值、应用建模与压轴综合，hard 占比 >= 40%）
    from changying.services import junior_math_curricula as jmc
    for nk in ("G7-M1-1", "G8-M2-1", "G9-M4-1"):
        pool = jmc.build_junior_node_pool(nk, seed=2)
        assert len(pool) == 15
        qtypes = {q["questionType"] for q in pool}
        assert {"error_diagnosis", "multi_step", "short_answer"} <= qtypes
        hard_cnt = sum(1 for q in pool if q["level"] == "hard")
        assert hard_cnt >= 6

    # 知识对战 6 大场景（小初各 3 套）与专属背景音按钮
    from changying.web import battle_pages
    bp_src = Path(battle_pages.__file__).read_text(encoding="utf-8")
    for scene_name in ("昆仑云巅", "东海龙宫", "蓬莱书院", "墨韵青铜殿", "星海天文台", "中考决战擂台"):
        assert scene_name in bp_src
    assert 'id="sceneBtn"' in bp_src
    assert "mapId:'chentang'" in bp_src and "mapId:'jingwei'" in bp_src
    assert "mapId:'maliang'" in bp_src and "mapId:'wukong'" in bp_src
    assert "setGroundMap(map.imageUrl)" in bp_src
    assert "else if(bgmOn){startBgm()}" in bp_src
    assert "if(bgmOn){unlockAudio();startBgm()}else{stopBgm()}" in bp_src


def test_primary_1_to_6_maps_and_sprints_expansion():
    # 小学语文 1-6、英语 3-6 每节点保留原有 10 题。
    for g in range(1, 7):
        for n in cbm.NODES_BY_GRADE[g]:
            assert len(cbm.QUESTION_BANK[n["key"]]) == 10
        assert any("易错积累与阅读提分" in s["title"] for s in ces.list_sprints("语文", grade=g))
        assert any("易错辨析与思维压轴" in s["title"] for s in mes.list_sprints("数学", grade=g))
    # 语法专项只给目标节点新增独立题，不替换原有题。
    for g in (3, 4, 5, 6):
        prefix = "" if g == 5 else f"G{g}-"
        extended = {f"{prefix}E{i}-1" for i in range(1, (3 if g <= 4 else 2) + 1)}
        for n in ebm.NODES_BY_GRADE[g]:
            key = n["key"]
            pool = ebm.QUESTION_BANK[key]
            bonus_id = f"{key}-grammar-extra-1"
            original = [q for q in pool if q["id"] != bonus_id]
            assert len({q["id"] for q in original}) == len(original) == 10
            bonus = [q for q in pool if q["id"] == bonus_id]
            assert len(bonus) == int(key in extended)
            if bonus:
                assert bonus[0]["questionType"] == "grammar_choice" and bonus[0]["grade"] == g
                assert bonus[0]["text"] not in {q["text"] for q in original}
        assert any("语法纠错与语篇综合" in s["title"] for s in ees.list_sprints("英语", grade=g))
    # 小学数学 G1-G4, G6 单节点池扩容至 12 题
    for g in (1, 2, 3, 4, 6):
        pool = mbm._build_node_pool(f"G{g}-M1-1", 1)
        assert len(pool) == 12


def test_teacher_battle_hub_route_and_five_loop_elements():
    from changying.web.battle_pages import teacher_battle_hub_html
    html = teacher_battle_hub_html()
    assert "对战督学与教学储备台" in html
    assert "/v1/knowledge-battle" in html
    assert "/teacher/battle/overview" in html
    assert "/teacher/arena/diagnostics" in html
    assert "/teacher/arena/custom-questions" in html
    assert "/v1/weekend-plan" in html
