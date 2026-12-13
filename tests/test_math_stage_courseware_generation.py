from pathlib import Path
import importlib.util
import sys

spec = importlib.util.spec_from_file_location(
    "math_stage_courseware_helpers",
    Path(__file__).resolve().parent / "test_homework_solve.py",
)
helpers = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = helpers
spec.loader.exec_module(helpers)


def test_math_stage_prompts_use_stage_name_goal_and_source_material():
    from changying.services import weekend_courseware as courseware

    prompt = courseware.generation_prompt("数学", {
        "title": "五上第15次周末数学课",
        "coreTarget": "复习数与运算和可能性",
        "stageNo": 5,
        "stageName": "练习复盘",
        "stageGoal": "分层完成练习",
        "stageSource": "基础组完成第1、2、5、18题。",
        "pageText": "",
    })

    assert "第5环节 练习复盘" in prompt
    assert "分层完成练习" in prompt
    assert "基础组完成第1、2、5、18题。" in prompt
    assert '"template":"slide"' in prompt
    assert "不得另编题目、答案、学生表现或教学事实" in prompt


def test_math_example_prompt_only_allows_step_by_step_courseware():
    from changying.services import weekend_courseware as courseware

    prompt = courseware.generation_prompt("数学", {
        "title": "五上第15次周末数学课",
        "coreTarget": "复习数与运算和可能性",
        "stageNo": 3,
        "stageName": "例题讲解",
        "stageGoal": "跟着例题学方法",
        "stageSource": "例题原文",
        "pageText": "第1题：根据算式说出每一步表示的意义。",
    })

    assert '"template":"steps"' in prompt
    assert '"template":"slide"' not in prompt
    assert '"template":"rotation"' not in prompt
    assert '"template":"clock"' not in prompt


def test_math_interaction_prompt_covers_both_required_question_types():
    from changying.services import weekend_courseware as courseware

    prompt = courseware.generation_prompt("数学", {
        "title": "五上数与运算、可能性复习",
        "coreTarget": "复习数与运算、可能性。",
        "stageNo": 6,
        "stageName": "课堂互动",
        "stageGoal": "围绕两类题目交流思路",
        "stageSource": (
            "已审核运算题：第1题：计算 12÷3。\n"
            "已审核可能性题：第4题：摸球前能确定摸出的球颜色吗？"
        ),
        "pageText": "",
    })

    assert "运算和可能性" in prompt
    assert "两类都要引用对应原题并分别呈现" in prompt
    assert "第1题：计算 12÷3。" in prompt
    assert "第4题：摸球前能确定摸出的球颜色吗？" in prompt


def test_math_warmup_generation_saves_a_stage_specific_slide_draft(tmp_path):
    helpers.run_isolated(tmp_path, helpers.COMMON + r'''
import json
from datetime import datetime
from fastapi.testclient import TestClient
from sqlalchemy import insert, select

import app_v924 as legacy
from app import app
from changying.web.weekend_courseware import (
    practice_courseware_sources,
    register_courseware_table,
)

with TestClient(app) as client:
    teacher_headers, _, _, school_id = setup(client, weekend=True)
    with legacy.SessionLocal() as db:
        program = db.scalar(
            select(legacy.TeachingProgram).where(
                legacy.TeachingProgram.school_id == school_id
            )
        )
        lesson = legacy.TeachingLesson(
            school_id=school_id,
            program_id=program.id,
            subject="数学",
            lesson_no=33,
            title="五上第15次周末数学课｜数与运算、可能性复习",
            core_target="复习数与运算、可能性。",
            teacher_plan=(
                "8分钟诊断：用竖式中的部分积和一次摸球记录收集学生的初始判断。"
            ),
            reading_plan="本课原题内容。",
        )
        db.add(lesson)
        db.commit()
        lesson_id = lesson.id
        teacher_id = db.scalar(
            select(legacy.User.id).where(legacy.User.username == "teacher1")
        )
        source_questions = [
            "第3题：原竖式中虚线框内的部分积表示什么？",
            "第20题：第一次摸到白球，第二次摸到黑球，能唯一确定盒子吗？",
        ]
        for stem in source_questions:
            db.add(legacy.TeachingQuestion(
                school_id=school_id,
                program_id=program.id,
                lesson_id=lesson_id,
                stage="4",
                subject="数学",
                level="A",
                knowledge="本课复习",
                stem=stem,
                options_json=json.dumps(["能", "不能"], ensure_ascii=False),
                correct_index=0,
                explanation="",
                active=True,
            ))
        db.commit()
        practice_sources = practice_courseware_sources(
            legacy, db, lesson, teacher_id
        )
        bound_sources = {
            stem.split("\n选项：", 1)[0]: (stem, signature)
            for stem, signature in practice_sources
        }
        table = register_courseware_table(legacy)
        practice_pages = [
            {
                "stage": 4,
                "page": 2,
                "kind": "steps",
                "status": "approved",
                "approved": {
                    "problem": "原竖式中虚线框内的部分积表示什么？",
                    "steps": ["观察虚线框", "联系乘法算式"],
                    "answer": "只用于教师核对",
                    "question": "说出部分积表示的含义。",
                    "reference": "",
                    "figure": {},
                    "sourceFigure": {
                        "type": "uploaded_image",
                        "data_url": "data:image/png;base64,AAAA",
                        "alt": "竖式部分积原题图",
                    },
                },
                "writtenTask": False,
                "pageText": "第3题：原竖式中虚线框内的部分积表示什么？",
            },
            {
                "stage": 4,
                "page": 19,
                "kind": "steps",
                "status": "approved",
                "approved": {
                    "problem": "第一次摸到白球，第二次摸到黑球，能唯一确定盒子吗？",
                    "steps": ["观察摸球记录", "比较各盒可能结果"],
                    "answer": "只用于教师核对",
                    "question": "根据摸球记录说明你的判断。",
                    "reference": "",
                    "figure": {},
                    "sourceFigure": {
                        "type": "uploaded_image",
                        "data_url": "data:image/png;base64,BBBB",
                        "alt": "球盒摸球原题图",
                    },
                },
                "writtenTask": False,
                "pageText": "第20题：第一次摸到白球，第二次摸到黑球，能唯一确定盒子吗？",
            },
        ]
        for item in practice_pages:
            item["params"] = item["approved"]
            item["pageText"], item["approvedAnswerBinding"] = bound_sources[
                item["pageText"]
            ]
            item["approvedPageText"] = item["pageText"]
        db.execute(insert(table).values(
            school_id=school_id,
            lesson_id=lesson_id,
            teacher_id=db.scalar(
                select(legacy.User.id).where(
                    legacy.User.username == "teacher1"
                )
            ),
            kind="multi",
            stage_no=4,
            status="approved",
            params_json=json.dumps({"version": 2, "items": practice_pages}, ensure_ascii=False),
            approved_json=json.dumps([[4, 2], [4, 19]]),
            approved_stage=None,
            template_id=None,
            live_json="{}",
            updated_at=datetime.utcnow(),
        ))
        db.commit()

    replies.append(json.dumps({
        "template": "slide",
        "title": "到课与热身诊断",
        "slides": [
            {
                "heading": "观察部分积",
                "body": ["观察第3题原竖式中的虚线框，先说出自己的判断。"],
            },
            {
                "heading": "观察摸球记录",
                "body": ["结合第20题原图，说说这条记录能说明什么。"],
            },
        ],
    }, ensure_ascii=False))
    response = client.post(
        f"/teacher/weekend/lessons/{lesson_id}/courseware/generate",
        headers=teacher_headers,
        json={"stageNo": 1},
    )
    assert response.status_code == 200, response.text
    item = next(row for row in response.json()["items"] if row["stage"] == 1)
    assert item["page"] is None
    assert item["kind"] == "slide"
    assert item["status"] == "draft"
    assert item["approved"] is None
    assert [len(slide["gallery"]) for slide in item["params"]["slides"]] == [1, 1]
    assert "第1环节 到课与热身" in prompts[-1]
    assert "8分钟诊断" in prompts[-1]
    assert "第3题：原竖式中虚线框内的部分积表示什么？" in prompts[-1]
    assert "第20题：第一次摸到白球，第二次摸到黑球，能唯一确定盒子吗？" in prompts[-1]
    assert "只用于教师核对" not in prompts[-1]
    print("OK")
''')


def test_math_review_and_interaction_require_exact_approved_sources(tmp_path):
    helpers.run_isolated(tmp_path, helpers.COMMON + r'''
import json
from datetime import datetime
from fastapi.testclient import TestClient
from sqlalchemy import insert, select, update

import app_v924 as legacy
from app import app
from changying.web.weekend_courseware import (
    practice_courseware_sources,
    register_courseware_table,
)

practice_questions = [
    "第1题：计算 12÷3。",
    "第2题：计算 14+8。",
    "第3题：计算 24×3。",
    "第4题：摸球前能确定摸出的球颜色吗？",
]


def courseware_item(stage, page, page_text, status="approved"):
    params = {
        "problem": page_text or "已有预演课件",
        "steps": ["先看题目条件"],
        "answer": f"PRIVATE_ANSWER_{page}",
        "question": "请说说你的判断依据。",
        "reference": "",
    }
    return {
        "stage": stage,
        "page": page,
        "kind": "steps",
        "status": status,
        "params": params,
        "approved": params if status == "approved" else None,
        "writtenTask": False,
        "templateId": None,
        "pageText": page_text,
    }


def add_practice_question(db, school_id, program_id, lesson, stem):
    db.add(legacy.TeachingQuestion(
        school_id=school_id,
        program_id=program_id,
        lesson_id=lesson.id,
        stage="4",
        subject="数学",
        level="A",
        knowledge="本课复习",
        stem=stem,
        options_json=json.dumps(["选项甲", "选项乙"], ensure_ascii=False),
        correct_index=0,
        explanation="",
        active=True,
    ))


def bind_practice_courseware(db, lesson, teacher_id, items):
    sources = practice_courseware_sources(legacy, db, lesson, teacher_id)
    source_by_stem = {
        stem.split("\n选项：", 1)[0]: (stem, signature)
        for stem, signature in sources
    }
    for item in items:
        if item["stage"] != 4:
            continue
        source_text, signature = source_by_stem[item["pageText"]]
        item["pageText"] = source_text
        item["approvedPageText"] = source_text
        item["approvedAnswerBinding"] = signature


def make_lesson(db, school_id, program_id, lesson_no, teacher_plan):
    lesson = legacy.TeachingLesson(
        school_id=school_id,
        program_id=program_id,
        subject="数学",
        lesson_no=lesson_no,
        title="五上数与运算、可能性复习",
        core_target="复习数与运算、可能性。",
        teacher_plan=teacher_plan,
        reading_plan="本课原题内容。",
        closure_training="",
    )
    db.add(lesson)
    db.commit()
    return lesson


with TestClient(app) as client:
    teacher_headers, _, _, school_id = setup(client, weekend=True)
    with legacy.SessionLocal() as db:
        program = db.scalar(
            select(legacy.TeachingProgram).where(
                legacy.TeachingProgram.school_id == school_id
            )
        )
        teacher_id = db.scalar(
            select(legacy.User.id).where(legacy.User.username == "teacher1")
        )
        teacher_plan = (
            "15分钟分层练习复盘：第1组完成第1—3题，核对方法。\n"
            "15分钟课堂互动：结合运算题和可能性题交流思路。"
        )
        lesson = make_lesson(db, school_id, program.id, 33, teacher_plan)
        lesson_id = lesson.id
        for question in practice_questions:
            add_practice_question(db, school_id, program.id, lesson, question)
        db.commit()
        table = register_courseware_table(legacy)
        items = [
            courseware_item(4, index, question)
            for index, question in enumerate(practice_questions)
        ]
        bind_practice_courseware(db, lesson, teacher_id, items)
        db.execute(insert(table).values(
            school_id=school_id,
            lesson_id=lesson_id,
            teacher_id=teacher_id,
            kind="multi",
            stage_no=4,
            status="approved",
            params_json=json.dumps({"version": 2, "items": items}, ensure_ascii=False),
            approved_json=json.dumps([[4, index] for index in range(len(items))]),
            approved_stage=None,
            template_id=None,
            live_json="{}",
            updated_at=datetime.utcnow(),
        ))
        db.commit()

    slide_reply = json.dumps({
        "template": "slide",
        "title": "复盘讨论",
        "slides": [{"heading": "先说思路", "body": ["你是怎样判断的？"]}],
    }, ensure_ascii=False)
    replies.extend([slide_reply, slide_reply])
    review = client.post(
        f"/teacher/weekend/lessons/{lesson_id}/courseware/generate",
        headers=teacher_headers,
        json={"stageNo": 5},
    )
    assert review.status_code == 200, review.text
    assert "第1—3题" in prompts[-1]
    for question in practice_questions[:3]:
        assert question in prompts[-1]
    assert "PRIVATE_ANSWER_" not in prompts[-1]
    review_draft = next(
        item for item in review.json()["items"]
        if item["stage"] == 5 and item["page"] is None
    )
    assert review_draft["status"] == "draft" and review_draft["approved"] is None

    interaction = client.post(
        f"/teacher/weekend/lessons/{lesson_id}/courseware/generate",
        headers=teacher_headers,
        json={"stageNo": 6},
    )
    assert interaction.status_code == 200, interaction.text
    assert "已审核随堂练习原文" in prompts[-1]
    assert practice_questions[0] in prompts[-1]
    assert practice_questions[3] in prompts[-1]
    assert "PRIVATE_ANSWER_" not in prompts[-1]

    with legacy.SessionLocal() as db:
        changed_answer = db.scalar(
            select(legacy.TeachingQuestion).where(
                legacy.TeachingQuestion.lesson_id == lesson_id,
                legacy.TeachingQuestion.stem == practice_questions[0],
            )
        )
        changed_answer.correct_index = 1
        db.commit()
    prompt_count = len(prompts)
    stale_approval = client.post(
        f"/teacher/weekend/lessons/{lesson_id}/courseware/generate",
        headers=teacher_headers,
        json={"stageNo": 5},
    )
    assert stale_approval.status_code == 409
    assert "第1题没有唯一的已审核原题" in stale_approval.text
    assert len(prompts) == prompt_count
    with legacy.SessionLocal() as db:
        changed_answer = db.scalar(
            select(legacy.TeachingQuestion).where(
                legacy.TeachingQuestion.lesson_id == lesson_id,
                legacy.TeachingQuestion.stem == practice_questions[0],
            )
        )
        changed_answer.correct_index = 0
        db.commit()

    with legacy.SessionLocal() as db:
        lesson = db.get(legacy.TeachingLesson, lesson_id)
        lesson.teacher_plan = (
            "15分钟分层练习复盘：按错因讨论。\n"
            "15分钟课堂互动：结合运算题和可能性题交流思路。"
        )
        db.commit()
    prompt_count = len(prompts)
    unspecified_questions = client.post(
        f"/teacher/weekend/lessons/{lesson_id}/courseware/generate",
        headers=teacher_headers,
        json={"stageNo": 5},
    )
    assert unspecified_questions.status_code == 409
    assert "未明确写出可识别的练习题号" in unspecified_questions.text
    assert len(prompts) == prompt_count

    with legacy.SessionLocal() as db:
        lesson = db.get(legacy.TeachingLesson, lesson_id)
        lesson.teacher_plan = (
            "15分钟分层练习复盘：第1组完成第1—3题，并重复核对第2题。\n"
            "15分钟课堂互动：结合运算题和可能性题交流思路。"
        )
        db.commit()
    prompt_count = len(prompts)
    repeated_reference = client.post(
        f"/teacher/weekend/lessons/{lesson_id}/courseware/generate",
        headers=teacher_headers,
        json={"stageNo": 5},
    )
    assert repeated_reference.status_code == 409
    assert "重复指定了练习题号" in repeated_reference.text
    assert len(prompts) == prompt_count
    with legacy.SessionLocal() as db:
        lesson = db.get(legacy.TeachingLesson, lesson_id)
        lesson.teacher_plan = (
            "15分钟分层练习复盘：第1组完成第1—3题，核对方法。\n"
            "15分钟课堂互动：结合运算题和可能性题交流思路。"
        )
        db.commit()

    with legacy.SessionLocal() as db:
        raw = db.execute(
            select(table.c.params_json).where(table.c.lesson_id == lesson_id)
        ).scalar_one()
        stored_items = json.loads(raw)["items"]
        stored_items = [
            item for item in stored_items
            if not item["pageText"].startswith(practice_questions[1])
        ]
        db.execute(
            update(table)
            .where(table.c.lesson_id == lesson_id)
            .values(params_json=json.dumps(
                {"version": 2, "items": stored_items}, ensure_ascii=False
            ))
        )
        db.commit()
    prompt_count = len(prompts)
    missing_question = client.post(
        f"/teacher/weekend/lessons/{lesson_id}/courseware/generate",
        headers=teacher_headers,
        json={"stageNo": 5},
    )
    assert missing_question.status_code == 409
    assert "第2题" in missing_question.text and "唯一的已审核原题" in missing_question.text
    assert len(prompts) == prompt_count

    with legacy.SessionLocal() as db:
        raw = db.execute(
            select(table.c.params_json).where(table.c.lesson_id == lesson_id)
        ).scalar_one()
        stored_items = json.loads(raw)["items"]
        duplicate = next(
            item for item in stored_items
            if item["stage"] == 4
            and item["pageText"].startswith(practice_questions[0])
        ).copy()
        duplicate["page"] = 99
        stored_items.append(duplicate)
        db.execute(
            update(table)
            .where(table.c.lesson_id == lesson_id)
            .values(params_json=json.dumps(
                {"version": 2, "items": stored_items}, ensure_ascii=False
            ))
        )
        db.commit()
    duplicate_question = client.post(
        f"/teacher/weekend/lessons/{lesson_id}/courseware/generate",
        headers=teacher_headers,
        json={"stageNo": 5},
    )
    assert duplicate_question.status_code == 409
    assert "第1题有多道唯一的已审核原题" in duplicate_question.text

    with legacy.SessionLocal() as db:
        raw = db.execute(
            select(table.c.params_json).where(table.c.lesson_id == lesson_id)
        ).scalar_one()
        stored_items = json.loads(raw)["items"]
        stored_items = [
            item for item in stored_items
            if not item["pageText"].startswith(practice_questions[3])
        ]
        db.execute(
            update(table)
            .where(table.c.lesson_id == lesson_id)
            .values(params_json=json.dumps(
                {"version": 2, "items": stored_items}, ensure_ascii=False
            ))
        )
        db.commit()
    missing_probability = client.post(
        f"/teacher/weekend/lessons/{lesson_id}/courseware/generate",
        headers=teacher_headers,
        json={"stageNo": 6},
    )
    assert missing_probability.status_code == 409
    assert "缺少已审核的可能性题" in missing_probability.text

    with legacy.SessionLocal() as db:
        program = db.scalar(
            select(legacy.TeachingProgram).where(
                legacy.TeachingProgram.school_id == school_id
            )
        )
        batch_lesson = make_lesson(db, school_id, program.id, 34, teacher_plan)
        batch_lesson_id = batch_lesson.id
        add_practice_question(
            db, school_id, program.id, batch_lesson, practice_questions[0]
        )
        db.commit()
        batch_items = [
            courseware_item(1, None, ""),
            courseware_item(2, None, ""),
            courseware_item(4, 0, practice_questions[0]),
        ]
        bind_practice_courseware(db, batch_lesson, teacher_id, batch_items)
        db.execute(insert(table).values(
            school_id=school_id,
            lesson_id=batch_lesson_id,
            teacher_id=teacher_id,
            kind="multi",
            stage_no=1,
            status="draft",
            params_json=json.dumps({"version": 2, "items": batch_items}, ensure_ascii=False),
            approved_json=None,
            approved_stage=None,
            template_id=None,
            live_json="{}",
            updated_at=datetime.utcnow(),
        ))
        db.commit()
    prompt_count = len(prompts)
    batch = client.post(
        f"/teacher/weekend/lessons/{batch_lesson_id}/courseware/generate-all",
        headers=teacher_headers,
        json={},
    )
    assert batch.status_code == 200, batch.text
    assert batch.json()["generated"] == 0
    assert "第5环节指定的第2题" in batch.json()["notice"]
    assert "缺少已审核的可能性题" in batch.json()["notice"]
    assert len(prompts) == prompt_count
    print("OK")
''')
