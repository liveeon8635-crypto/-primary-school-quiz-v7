"""Ephemeral role training sandbox for Changying V1.

The sandbox deliberately does not use the production database session. It
exercises real HTTP routes and workflow state transitions while keeping all
training objects in a bounded in-process store. Training sessions are isolated
by authenticated owner and expire automatically.
"""

from __future__ import annotations

import secrets
import threading
import time
from copy import deepcopy
from dataclasses import dataclass, field
from types import ModuleType
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field


TRAINING_PREFIX = "/v1/training-sandbox"
TRAINING_TTL_SECONDS = 8 * 60 * 60
TRAINING_MAX_SESSIONS = 250

ROLE_MENU_PAGE_IDS: dict[str, list[str]] = {
    "teacher": ["teacher", "classes", "classPoints", "ai", "teaching", "resources", "catalog", "papers", "analytics", "audit", "leaderboard", "account"],
    "student": ["student", "syncLearning", "knowledgeBattle", "rewards", "assignments", "wrongbook", "practice", "progress", "leaderboard", "account"],
    "parent": ["parent", "childLearning", "childRewards", "childProgress", "childAssignments", "account"],
    "admin": ["admin", "subscription", "users", "pointsAdmin", "ai", "teaching", "resources", "imports", "catalog", "adminAudit", "system"],
}

ROLE_FLOW: dict[str, list[dict[str, str]]] = {
    "teacher": [
        {"id": "unified_assistant", "page": "/v1/workspace", "title": "统一长缨助手：入口、上下文与反馈边界"},
        {"id": "teacher_dashboard", "page": "/v1/tool?page=teacher", "title": "教师工作台与产品主线"},
        {"id": "personal_workspace", "page": "/start", "title": "个人免费版：教学入口、家长关联与 AI 授权"},
        {"id": "create_class", "page": "/v1/tool?page=classes", "title": "建立班级"},
        {"id": "add_student", "page": "/v1/tool?page=classes", "title": "添加学生账号"},
        {"id": "student_profile", "page": "/v1/student", "title": "学生连续档案"},
        {"id": "paper", "page": "/v1/tool?page=papers", "title": "组卷 / AI 出题"},
        {"id": "review", "page": "/v1/tool?page=papers", "title": "审核题目与积分"},
        {"id": "assign", "page": "/v1/tool?page=papers", "title": "布置作业"},
        {"id": "student_submission", "page": "/v1/tool?page=papers", "title": "学生作答与完成情况"},
        {"id": "evidence", "page": "/v1/tool?page=analytics", "title": "普通作业结果与学习证据回流"},
        {"id": "targeted", "page": "/v1/tool?page=ai", "title": "AI 助手与针对性练习"},
        {"id": "class_review", "page": "/v1/tool?page=analytics", "title": "学情分析与课堂复盘"},
        {"id": "interactive", "page": "/v1/tool?page=teaching", "title": "定制教学与互动课堂"},
        {"id": "points", "page": "/v1/tool?page=classPoints", "title": "课堂积分与评价"},
        {"id": "teacher_resources", "page": "/v1/tool?page=resources", "title": "教材教案资料库"},
        {"id": "teacher_catalog", "page": "/v1/tool?page=catalog", "title": "教材题库"},
        {"id": "teacher_audit", "page": "/v1/tool?page=audit", "title": "教师操作记录"},
        {"id": "teacher_leaderboard", "page": "/v1/tool?page=leaderboard", "title": "班级排行榜"},
        {"id": "account", "page": "/v1/tool?page=account", "title": "我的账号与设备"},
        {"id": "history", "page": "/v1/history", "title": "往期教学"},
        {"id": "transition", "page": "/v1/transition", "title": "升年级与衔接"},
        {"id": "teacher_homework", "page": "/v1/homework", "title": "晚托作业助手：通知、求助与巩固练习"},
        {"id": "teacher_follow_ups", "page": "/v1/homework", "title": "晚托作业助手：待跟进（试点）"},
        {"id": "teacher_weekend_plan", "page": "/v1/weekend-plan", "title": "周末课备课：课次导航、导入教案与审核课件"},
        {"id": "teacher_weekend_rehearsal", "page": "/weekend/rehearsal/1", "title": "周末课模拟课堂：同屏展示课件页并走完整师生互动"},
        {"id": "teacher_weekend_writing_review", "page": "/v1/weekend-writing", "title": "作文课：六环节素材审核与开课检查"},
        {"id": "teacher_weekend_class", "page": "/v1/weekend", "title": "周末课上课：控制页、大屏、作答与预批进度"},
        {"id": "teacher_weekend_report", "page": "/v1/weekend", "title": "周末课课后：学情反馈与纸质备用"},
        {"id": "teacher_knowledge_map", "page": "/v1/math-star-map", "title": "三科知识地图：小初学段切换（1～9年级）、薄弱热力榜与分层派发"},
        {"id": "teacher_textbook_map", "page": "/v1/knowledge-map", "title": "教材知识地图：建本校草稿、分档并发布"},
        {"id": "teacher_knowledge_class", "page": "/v1/math-star-map", "title": "任务追踪与学生明细：强制重刷、自动验收与逐生排查"},
        {"id": "teacher_exam_prep", "page": "/v1/math-sprints", "title": "三科应试专项：限时提速诊断、题目预览与专项派发"},
        {"id": "teacher_exam_goal", "page": "/v1/exam-prep", "title": "考试提分：考试目标、模拟卷、专项练习和家长报告"},
        {"id": "teacher_kp_cards", "page": "/v1/knowledge", "title": "知识点讲解卡片"},
        {"id": "hub", "page": "/v1/tool", "title": "全部功能与关系"},
    ],
    "student": [
        {"id": "unified_assistant", "page": "/v1/workspace", "title": "统一长缨助手：当前题提示与账号隔离"},
        {"id": "student_home", "page": "/v1/tool?page=student", "title": "学习首页"},
        {"id": "classroom", "page": "/v1/tool?page=syncLearning", "title": "同步课堂"},
        {"id": "assignments", "page": "/v1/tool?page=assignments", "title": "我的作业"},
        {"id": "answer", "page": "/v1/tool?page=assignments", "title": "逐题作答"},
        {"id": "result", "page": "/v1/student", "title": "提交结果"},
        {"id": "practice", "page": "/v1/tool?page=practice", "title": "自主 / 针对性练习"},
        {"id": "progress", "page": "/v1/tool?page=progress", "title": "我的学情"},
        {"id": "rewards", "page": "/v1/tool?page=rewards", "title": "积分奖励"},
        {"id": "wrongbook", "page": "/v1/tool?page=wrongbook", "title": "我的错题"},
        {"id": "student_leaderboard", "page": "/v1/tool?page=leaderboard", "title": "班级排行"},
        {"id": "student_homework", "page": "/v1/homework", "title": "晚托作业助手：作业、拍题与圆面积补基础"},
        {"id": "student_weekend", "page": "/v1/weekend-practice", "title": "周末课课堂练习：作答与可选按钮音效"},
        {"id": "student_knowledge_map", "page": "/v1/math-star-map", "title": "三科知识地图：整卡进入、手机导航与微测点亮"},
        {"id": "student_exam_paper", "page": "/v1/math-sprints", "title": "三科应试专项：限时冲刺、分级段位与错题自动收录"},
        {"id": "student_knowledge_battle", "page": "/v1/knowledge-battle", "title": "知识对战：选幽灵难度、续局或认输与错题回看"},
        {"id": "account", "page": "/v1/tool?page=account", "title": "我的账号与更多"},
    ],
    "parent": [
        {"id": "unified_assistant", "page": "/v1/workspace", "title": "统一长缨助手：选择孩子后看学情"},
        {"id": "parent_home", "page": "/v1/tool?page=parent", "title": "家长首页"},
        {"id": "learning", "page": "/v1/tool?page=childLearning", "title": "孩子课程"},
        {"id": "assignments", "page": "/v1/tool?page=childAssignments", "title": "孩子作业"},
        {"id": "progress", "page": "/v1/tool?page=childProgress", "title": "孩子学情"},
        {"id": "rewards", "page": "/v1/tool?page=childRewards", "title": "课堂表现与积分"},
        {"id": "history", "page": "/v1/history", "title": "连续档案与历史"},
        {"id": "parent_weekend_brief", "page": "/v1/weekend-brief", "title": "周末课学情反馈"},
        {"id": "parent_exam_report", "page": "/v1/math-star-map", "title": "三科学情与正向打气：考点明细、任务进度与每日鼓励"},
        {"id": "account", "page": "/v1/tool?page=account", "title": "我的账号与关联孩子"},
    ],
    "admin": [
        {"id": "overview", "page": "/v1/tool?page=admin", "title": "平台总览"},
        {"id": "admin_subscription", "page": "/v1/tool?page=subscription", "title": "套餐授权"},
        {"id": "users", "page": "/v1/tool?page=users", "title": "账号管理"},
        {"id": "classes", "page": "/v1/tool?page=users", "title": "班级与教学归属"},
        {"id": "points", "page": "/v1/tool?page=pointsAdmin", "title": "积分奖励规则"},
        {"id": "admin_ai", "page": "/v1/tool?page=ai", "title": "AI 设置"},
        {"id": "admin_teaching", "page": "/v1/tool?page=teaching", "title": "定制教学"},
        {"id": "admin_resources", "page": "/v1/tool?page=resources", "title": "教材教案"},
        {"id": "admin_imports", "page": "/v1/tool?page=imports", "title": "批量导入"},
        {"id": "admin_catalog", "page": "/v1/tool?page=catalog", "title": "教材题库"},
        {"id": "audit", "page": "/v1/tool?page=adminAudit", "title": "全校审计"},
        {"id": "system", "page": "/v1/tool?page=system", "title": "系统设置"},
        {"id": "history", "page": "/v1/history", "title": "历史连续性"},
    ],
}

STEP_RELATIONSHIPS: dict[str, dict[str, str]] = {
    "unified_assistant": {"who": "当前登录的教师、学生或家长", "creates": "本次上下文中的助手建议；不自动修改教学记录", "visible_to": "当前账号；切换账号、孩子、课程或题目后清理对话", "other_role_sees": "其他账号看不到本次对话；学生答案和家长数据继续按原权限保护", "communication_tip": "一个助手按页面和任务调度导航、答题提示、游戏操作、教师流程和家长学情；周末课堂更换班级、操作另一道选择题会更新范围。主动进入反馈后才查询回执，记录页展示追加文字和附件名称；用户确认但未最终结单时仍能追加。登录自动通知待 P2 治理。", "next": "回到当前业务页面；需要反馈时主动打开反馈记录"},
    # 周末课、知识地图、应试专项：沙盒不模拟，只做导览（谁操作、产生什么、谁能看到、下一步去哪）。
    "teacher_weekend_plan": {"who": "教师", "creates": "每次课的教案、习题草稿、互动课件草稿", "visible_to": "教师；习题审核通过、课件审核通过后才进入课堂", "other_role_sees": "学生和家长此时什么都看不到", "communication_tip": "重新导入会保存原教案、习题和课件，可在“审改”恢复。导入后又编辑过或已有课堂记录时，系统保留当前内容。导入或 AI 写教案后，习题要在“习题审核”里逐题通过；至少通过 1 道才能开课，灰色按钮旁会写还差什么，第 4 环节实际可用随堂练习为 0 道时阻止开课并提示原因；互动课件未审核通过时开课前会弹窗确认。混合资料支持“导入混合资料并分组（例题讲解／随堂练习）”，不确定内容标为待定，不会默默塞入练习。题干提及图示但缺少配图时需显式勾选确认才能通过。开课后新通过的练习不会自动推入正在上课的课堂，需在控制页点“同步新增练习（+X 题）”手动补进，已有课堂记录与学生作答保持不变；习题审核顶部先显示例题几道（其中待审几道）和可用练习几道（其中待审几道），开课前就知道第 4 环节有没有题；例题要逐题点“核对通过”，例题内容一改会自动变回“已修改，待重新审核”，上线前的旧课显示“历史·已通过”；例题审核和互动课件审核分开记录，一项通过不代表另一项通过。练习也能“单独导入随堂练习（不动教案和例题）”，识别结果只进待审核候选，不动教案和例题。开课后新通过的练习需在控制页手动点“同步新增练习（+X 题）”补进当前课堂；已经通过的旧重复题可以“撤回通过（课堂记录保留）”，撤回后题目还在备课里，课堂记录不动。删题只影响课堂和打印，不改教案文字；仅调试、未实际上课时，可在备课页“撤销调试课堂”：核对名单后清除空课堂，保留教案；有学生作答、提示、积分或反馈时禁止撤销。之后可另行删除教案。互动课件预览从第 0 步开始，点一次“下一步”只展开一步；例题和随堂练习不能是同一道题，只改题号、标点或选项顺序会被拦下并标红“与例X重复”；需要配图却没有配到图的题，审核时会被拦下并提示“缺少配图”。", "next": "开课"},
    "teacher_weekend_rehearsal": {
        "who": "教师",
        "creates": "仅本次备课演练会话、教师与 AI 模拟学生的对话及备课诊断报告",
        "visible_to": "当前教师；演练对话不进入正式课堂、学生档案或家长反馈",
        "other_role_sees": "学生和家长看不到演练内容",
        "communication_tip": "教师先打开当前课次的“互动课件预览”，在预览面板内点“🎙️ 在课件预览页模拟课堂”；作文课从作文课件预览进入，不离开当前预览页。教师扮演教师，网站 AI 扮演模拟学生，可选“能跟上课程”“有常见疑问”“表达比较犹豫”，切换角色后会结合当前课次和环节重新回应。进入环节后可选择当前预演课件页；切页会让 AI 按该页的文字、图片和审核状态重新回应，每页只使用本页对话，不串入同环节其他题目。页面逐环节显示真实教案材料、课件页和审核状态：已审核版继续用于演练；新稿待审核时标出新旧状态并使用旧审核版；没有旧版的待审核草稿会标为“仅用于教师预演”。已审核习题和待审核数量也会显示，模拟学生不接收标准答案。课程没有真实教案、课件或习题时，不生成空壳互动。使用语音输入前须单独勾选浏览器录音处理授权；识别文本会发送给网站 AI。模拟学生回复自动播报，也可键入或手动朗读；云端语音失败时默认保留文字，另行勾选浏览器朗读授权后才会回退，浏览器语音服务可能处理回复文字。课件、教案、教师输入和对话发给外部 AI 前需要单独启用 `TEACHING_DOCUMENT_AI_EGRESS_APPROVED`；未授权、调用失败或回复无效时会明确提示，不留假台词。数学含第 7 环节，阅读、作文、英语和通用课程按各自环节演练。报告只检查教师的讲解、流程和材料对应情况，不写入学生正式记录；结束后可换角色再练一次。",
        "next": "在课件预览页打开模拟课堂；确认网站课堂 AI 授权后选择学生角色，结束后核对演练报告与待审内容",
    },
    "teacher_weekend_class": {"who": "教师", "creates": "一节课堂记录、学生作答、待核验预批建议、老师正式批改、提示使用、强带弱讲题、积分", "visible_to": "教师控制页和大屏；预批仅本课老师可见，学生只在自己平板上看到当前环节允许的内容", "other_role_sees": "学生在“课堂练习”作答；预批不向学生、家长显示，正式批改仍按原公布规则展示", "communication_tip": "照片提交后先预批，点生成或重试后在本份答案旁显示排队与识别进度，完成后自动更新，未保存评语保留；老师逐项核验识别内容和参考答案，可修正识别后重新核对；采用建议并保存后才算正式批改。传错题、识别不清时人工核验，学生重交后旧建议失效", "next": "老师核验批改后生成课后总结与学情反馈"},
    "teacher_weekend_report": {"who": "教师", "creates": "学情反馈草稿与已发布版本；纸质教师版/学生版 Word", "visible_to": "教师；发布后关联家长可见", "other_role_sees": "家长在“孩子学情”顶部的“周末课学情反馈”里只看到已发布的版本，看不到排名和其他孩子", "communication_tip": "考点标在习题审核里，一次全班通用；可一次为全班生成草稿，但每份都要老师核对后再发布；改了没发布，家长仍看到上一版。反馈里另有一块“本周作业”：按这节课所在的那一周（周一到周日）统计孩子该做的普通作业，写明已交/未交/待批改，未交的直接点出作业名；这块不挂课次，所以跨科目都统计在内", "next": "家长查看学情反馈"},
    "teacher_knowledge_map": {"who": "教师 / 管理员", "creates": "数/英/语三科考点定向任务（常规或强制重刷）、本校考点私房题", "visible_to": "教师与管理员；派发后对应学生与关联家长实时可见", "other_role_sees": "学生在对应学科地图顶部看到「老师今日任务」与节点角标；微测时优先抽到「老师精选」私房题", "communication_tip": "教师手机端的三科地图和专项共用控制台：先选班级和年级（数学、语文一至六年级，英语三至六年级），再选全学年／上册／下册和截止日期；当前学生人数始终显示。四个功能标签可直接点按，精准分层建议默认收起，点标题展开。数学 24 考点、英语 16 考点、语文 16 考点全部由平台自带，开箱即用无需手动建目录；1～2 星超 14 天、3 星超 30 天未练会自动标为「需温习」并计入薄弱人数；老师可在「考点私房题」Tab 给任意考点追加单选、填空或判断题", "next": "按全班薄弱热力榜分层派发任务，或在任务追踪与学生明细里核对达标进度"},
    "teacher_knowledge_class": {"who": "教师 / 管理员", "creates": "分层任务追踪记录、截止日期调整与任务结项", "visible_to": "教师与管理员；学生和家长同步看到任务达标状态", "other_role_sees": "学生达标后系统自动打钩验收，家长端同步更新完成进度并可发送正向打气", "communication_tip": "常规目标（点亮 / 三星精通）会认可学生已达标状态；考前集中复习请选「重刷：新点亮 / 新三星」强制重刷模式，系统只核验派发后新提交的微测记录；「学生明细」支持按姓名搜索并直接查看待完成任务数与待温习考点数；周末课与普通作业的跨场景记录仅供回看，不直接改变地图掌握度", "next": "结合薄弱模块继续派发三科限时应试专项"},
    "teacher_exam_prep": {"who": "教师 / 管理员", "creates": "三科限时应试专项任务（数学 4 专项 / 英语听说读写 4 专项 / 语文四大板块 4 专项）", "visible_to": "教师与管理员；派发后对应学生与家长实时可见", "other_role_sees": "学生在专项页顶部看到置顶任务与目标段位，完成冲刺后系统自动验收并反哺地图标红或点亮", "communication_tip": "顶部可一键切换数学 / 英语 / 语文；派发前可点「预览题目」查看自带题与私房题，支持自定义截止日期和强制重刷（新完成 1 次 / 新冲 B 级以上）；英语听力和语文听写均内置标准配音，无需老师额外准备音频", "next": "追踪专项达标率，针对失分考点回到地图做 5 题微测修补"},
    "teacher_kp_cards": {"who": "教师", "creates": "知识点讲解卡片（AI 草稿，老师审核）", "visible_to": "审核通过后同年级学生可搜索", "other_role_sees": "学生做错题时也会看到对应知识点的卡片", "communication_tip": "AI 写的卡片只是草稿，一定要审核后再给学生", "next": "学生搜索与错题讲解"},
    "student_weekend": {"who": "学生", "creates": "课堂作答、提示使用记录；课后作业作答", "visible_to": "学生本人；教师实时看到课堂完成情况", "other_role_sees": "教师在控制页看到谁做完、谁用了提示；家长课后看到老师发布的学情反馈", "communication_tip": "第 4 环节逐题开放后在课堂练习作答；文字题可输入或拍照。选择题按钮有按压反馈，顶部按钮音效默认关闭，可自行开启且只记住本设备；不影响读题和课件，不表示答对或保存成功。页面空白时请老师核对习题审核、同步和逐题开放。课后针对性练习经教师审核布置后，从学习首页‘作业’进入", "next": "课后学情反馈"},
    "student_knowledge_map": {"who": "学生", "creates": "数/英/语 5 题微测记录、节点点亮/三星/待温习焕亮状态、全科错题记录与每日学习积分", "visible_to": "学生本人；教师在班级热力榜和学生明细实时看到；家长在三科学情实时看到", "other_role_sees": "老师看到全班点亮率与薄弱点并自动验收任务；家长看到考点明细并可发正向打气", "communication_tip": "自主练习首页先选科目和年级，点整张知识地图卡片进入；手机地图和专项共用紧凑导航，学习建议可收起，英语低年级衔接三年级。直接点任意考点做 5 题微测（答对 ≥80% 点亮，满分拿三星），若遇到带「老师精选」标记的是本校老师追加的私房题；数学手机微测可点解题提示展开或收起，左上返回地图会退出微测且不保留未提交答案；点亮超 14 天或三星超 30 天会变为「需温习」提醒复刷；周末课、晚托等其他场景记录不会直接改变地图颜色", "next": "先完成顶部「老师今日任务」，再挑战限时应试专项"},
    "student_exam_paper": {"who": "学生", "creates": "三科限时应试专项成绩、分级段位（L1～L4）、失分考点标红与全科错题记录", "visible_to": "学生本人；教师与家长同步看到段位与失分点", "other_role_sees": "老师据此验收专项任务并安排补弱；家长实时看到孩子段位提升并点赞鼓励", "communication_tip": "数学 / 英语 / 语文共 12 个强应试专项（含英语听说、语文听写与微写作 AI 批改）；交卷后失分考点会自动在知识地图标红，错题自动收录全科错题本，点「去地图修补」即可形成闭环", "next": "回知识地图修补标红失分点，或在错题本集中订正"},
    "student_knowledge_battle": {"who": "学生本人", "creates": "一场异步知识对战记录、服务端结算的学习积分与答错题目记录；不改变知识地图掌握度或专项成绩", "visible_to": "学生本人可看自己的对战历史和错题；积分写入现有积分账本并沿用该账本权限，不新增教师/家长对战明细入口", "other_role_sees": "对手使用匿名昵称，不向学生公开其他学生姓名、原始分数或答题明细", "communication_tip": "从学生菜单“更多”打开知识对战，先选幽灵难度（初级胜 +20 杯、中级 +30 杯、高级 +40 杯；平局 +5，失败扣 10 杯（受当前段位保护线保护）），再选一科当王塔，按双方较低年级的语数英公共题答题守塔；难度只影响幽灵的正确率和答题速度，不影响真人对战。最先答对的一方有 5 秒选塔。每日场次以页面为准。断线重进可续局；确认认输则按负局扣杯规则结算，新幽灵局不发完成积分、不计宝箱。五年级新开的幽灵局试行每五题 3 道简答填空、1 道判断、1 道单选；开题后至少分别等 5、2、3 秒才允许提交，简答最多 30 秒。其他年级、真人对战和已开旧局不变。结束后查看积分和错题。", "next": "查看错题并回到知识地图或应试专项继续学习"},
    "parent_weekend_brief": {"who": "家长", "creates": "无新增业务写入", "visible_to": "已关联的家长", "other_role_sees": "老师写草稿并发布；学生看不到这份反馈", "communication_tip": "反馈只说孩子自己的情况和下一步怎么做，没有排名；里面的“本周作业”只给每份作业的已交/未交/待批改和正确率，不显示题目答案", "next": "三科学情与正向打气"},
    "parent_exam_report": {"who": "家长", "creates": "每日正向打气记录（防刷上限）", "visible_to": "已关联家长与孩子本人", "other_role_sees": "孩子在学生首页和三科地图顶部实时看到家长的鼓励条；其他家长看不到自己孩子的数据", "communication_tip": "在家长首页顶部即可看到老师布置的新版地图/专项待完成数；点进数学 / 英语 / 语文星图页可展开查看全部考点点亮与「需温习」明细，并一键给孩子发正向打气", "next": "关联孩子与账号"},
    "personal_workspace": {"who": "独立老师（个人基础版）", "creates": "本步仅导览；正式操作可添加学生、家长账号和课程方案", "visible_to": "只有这位老师自己；他带的学生在自己设备上看到题目，家长只看到自己孩子的已发布反馈", "other_role_sees": "不与其他老师或机构共享；个人工作台之间互相看不到；工作台内的学生与家长各自只进学生端/家长端，不继承老师权限", "communication_tip": "个人基础版可自助注册（/signup），限 1 师 / 2 班 / 80 生。老师登录后落到我的工作室快捷页（/start），点两行两列的周末课堂、晚托作业、知识地图、素养阶段自测四色方块进入教学；下方三条窄按钮进入学生名单、家长账号和 AI 设置。右上角“更多功能”收纳老师身份、全部功能、课程方案、实操沙盒、修改密码和退出登录。在“家长账号与 AI 授权”（/parent-accounts）可跨年级绑定家长，并为学生生成监护人 AI 授权确认链接或撤回授权。每位学生最多关联 3 位监护人，新增不会替换原家长；明确解除全部家长关联时，同时撤销该学生生效或待核验的 AI 授权，撤销失败则不保存解绑，重新绑定须重新确认授权。AI 在“我的 AI 设置”（/teacher/ai-settings）由老师自填协议与 Key，可随时暂停或清除 Key。", "next": "导入第一课教案并开课"},
    "teacher_dashboard": {"who": "教师", "creates": "无新增业务写入", "visible_to": "教师", "other_role_sees": "学生、家长只看到与自己有关的结果，不看到教师工作台", "communication_tip": "先从工作台确认今天要处理的班级、作业和课堂，再进入具体功能", "next": "班级学生"},
    "teacher_resources": {"who": "教师", "creates": "教材/教案资料引用关系", "visible_to": "教师；标记学生可见的资料按权限给学生", "other_role_sees": "学生只看到被允许的资料，不看到教师私有备课文件", "communication_tip": "上传资料前确认版权和学生可见范围", "next": "教材题库或 AI 助手"},
    "teacher_catalog": {"who": "教师", "creates": "题目筛选/选题上下文", "visible_to": "教师", "other_role_sees": "学生只看到最终被布置的题目", "communication_tip": "题库浏览不等于布置，发布前仍需教师审核；新导入的题目按导入时填写的单元归类；题库里已有完全相同的题（带插图的题除外）会沿用原来的位置。找不到时先核对单元和学科", "next": "组卷作业"},
    "teacher_audit": {"who": "教师查看", "creates": "无新增业务事实", "visible_to": "教师本人授权范围", "other_role_sees": "其他角色不直接看到教师操作记录", "communication_tip": "出现争议时用操作记录确认时间、对象和动作", "next": "核对教学事实"},
    "teacher_leaderboard": {"who": "系统汇总/教师查看", "creates": "班级展示排序", "visible_to": "按班级权限", "other_role_sees": "学生只看到允许公开的班级排行信息", "communication_tip": "排行榜用于激励，不应替代学习诊断或给学生贴标签", "next": "积分与学习反馈"},
    "student_home": {"who": "学生", "creates": "无新增业务写入", "visible_to": "学生本人", "other_role_sees": "教师通过自己的工作台看任务状态，不看到学生首页本身", "communication_tip": "首页是任务入口，不等于已经完成作业或课堂；断网时打开长缨辅学会落到“离线练习”，做的题只在本机判分、不上传，联网后再回首页正常登录", "next": "同步课堂/我的作业"},
    "teacher_homework": {"who": "教师", "creates": "家庭作业清单（发布给选中的学生）；学生求助记录", "visible_to": "被选中的学生；教师本人班级学生的求助", "other_role_sees": "学生看到清单并勾选完成；家长暂时看不到", "communication_tip": "AI 整理的清单必须逐条核对后再发布；通知里的手机号等会先被隐藏。待跟进建议点开后自动定位对应学生与求助详情，核验后再决定是否布置巩固；审核后的巩固练习若部分科目布置失败，在原页面点“重试未布置的科目”，已发布的科目不会重复；圆面积学生求助会附卡点、图示补救轮次和当前状态；辅导确认不计正式成绩", "next": "学生完成与求助；教师安排审核后的独立验证题"},
    "student_homework": {"who": "学生", "creates": "勾选完成记录；拍题后确认的题目文字；AI 引导进度与圆面积补救过程；求助老师记录", "visible_to": "学生本人；点了“求助老师”的题目老师能看到", "other_role_sees": "教师只看到学生求助的题目、AI 引导及补救摘要，看不到没求助的提问；家长暂时看不到", "communication_tip": "普通求助照常讲解。六年级圆面积可选先补基础，或讲解后仍不会时看固定图示；同一卡点两轮补救未过就请老师。补救确认不计分、不改变掌握度；只拍一道题并框住题目，避开人脸和姓名", "next": "回原题；有审核新题时去小测，仍不会就求助老师"},
    # 待跟进（试点）：沙盒不模拟名额与求助，只讲清口径。口径以 homework_help.py 的 claim/_admit_follow_ups 为准。
    "teacher_follow_ups": {"who": "教师（只看自己班级学生的求助）", "creates": "当天的“已确认展示名额”记录（打开列表时系统先确认名额再显示，关闭页面也不返还）；“已处理”“今天先不提醒”的记录。不新建求助，也不改变求助状态", "visible_to": "只有教师本人", "other_role_sees": "学生和家长都看不到待跟进列表；老师点“已处理”后，学生那边的求助状态不变", "communication_tip": "每条建议写明原因（学生主动求助／AI 解答验算未通过，已转给老师／已讲解，尚无独立巩固结果）和验证状态（无法匹配知识点／尚无后续作答／题量不足待补充／已有结果尚未达标／无法判定；后续练习达到条件的自动移出）。名额口径：每个班每天最多 5 条；同一学生当天最多 1 条；点“已处理”或“今天先不提醒”都不返还名额；一个学生同时在两个班，会同时占两个班的名额。点“已处理”只收起这条建议，不改变求助本身的状态，求助仍要到求助列表里确认", "next": "点建议上的按钮去求助详情接着讲，或布置巩固后等独立验证结果"},
    "student_leaderboard": {"who": "学生查看", "creates": "无新增业务写入", "visible_to": "同班授权学生", "other_role_sees": "教师维护积分和班级规则", "communication_tip": "排行是激励信息，不代表学业能力排名", "next": "回到学习主线"},
    "parent_home": {"who": "家长", "creates": "无新增业务写入", "visible_to": "已关联家长", "other_role_sees": "教师和学生使用各自入口；家长只看到授权摘要", "communication_tip": "先确认当前查看的是哪一个孩子，再解释作业、学情和积分", "next": "孩子课程/孩子作业"},
    "admin_subscription": {"who": "管理员", "creates": "套餐/功能授权状态", "visible_to": "管理员", "other_role_sees": "普通用户只感知功能是否可用，不看到后台套餐配置", "communication_tip": "套餐授权影响功能可用性，不应改写教学历史事实", "next": "账号与功能配置"},
    "admin_ai": {"who": "管理员", "creates": "AI 服务配置与授权边界", "visible_to": "管理员", "other_role_sees": "教师只看到可用 AI 功能和必要提示，不看到密钥", "communication_tip": "AI 配置与教师审核是两层边界；不能因为启用 AI 就自动发布内容。晚托作业助手还要求开启“允许发送学生内容”", "next": "教师 AI 助手"},
    "admin_teaching": {"who": "管理员/授权教师", "creates": "教学计划和课时配置", "visible_to": "按角色授权", "other_role_sees": "学生只看到已发布的课堂/学习内容", "communication_tip": "配置课时与正式发布是不同动作", "next": "教材教案"},
    "admin_resources": {"who": "管理员/教师", "creates": "学校资料库元数据", "visible_to": "按资源权限", "other_role_sees": "学生只看到被标记为学生可见的资料", "communication_tip": "区分官方教材导航、学校自有资料和学生可见资料", "next": "教材题库/定制教学"},
    "admin_imports": {"who": "管理员", "creates": "批量账号/数据导入结果", "visible_to": "管理员", "other_role_sees": "导入成功后对应用户才看到自己的账号或归属", "communication_tip": "导入前检查字段、重复账号和班级归属，避免批量制造沟通错误", "next": "账号管理"},
    "admin_catalog": {"who": "管理员/教师", "creates": "教材题库配置", "visible_to": "按角色授权", "other_role_sees": "学生只看到最终教学内容", "communication_tip": "题库配置是上游资源，不是学生任务", "next": "组卷/AI 出题"},

    "create_class": {"who": "教师", "creates": "当前教学容器", "visible_to": "教师/管理员", "other_role_sees": "学生和家长此时还看不到任何作业", "communication_tip": "先确认班级名称、年级和教学周期，避免后续双方口径不一致", "next": "添加学生账号"},
    "add_student": {"who": "教师", "creates": "学生账号 + 连续档案起点", "visible_to": "教师/学生/授权家长", "other_role_sees": "学生得到自己的入口；家长只有关联后才看到该学生", "communication_tip": "告知学生使用哪个账号、家长能看到什么，避免把教师入口当成学生入口。学校里有多个老师时，家长下拉只列出自己班学生已绑定的家长；要把别的班的家长绑过来，输入完整家长账号精确查找，不会把全校家长都列出来", "next": "组卷和布置"},
    "paper": {"who": "教师", "creates": "试卷草稿", "visible_to": "教师", "other_role_sees": "未发布前学生和家长都看不到", "communication_tip": "草稿不是作业，教师审核通过后才进入布置环节", "next": "审核后布置"},
    "assign": {"who": "教师", "creates": "学生待办", "visible_to": "教师/学生/家长状态页", "other_role_sees": "学生看到待完成作业；家长看到状态和截止信息，不代替学生作答", "communication_tip": "让教师明确告诉学生作业名称、截止时间和入口", "next": "学生作答"},
    "student_submission": {"who": "学生或沙盒模拟器", "creates": "稳定的一条作业提交记录、逐题提交历史和首次完整覆盖时的一次积分", "visible_to": "学生/教师/家长摘要", "other_role_sees": "教师看到进行中/已完成、逐题历史并可追加修改次数；家长看到授权范围内的完成状态/摘要", "communication_tip": "草稿不判分、不发积分；每题默认共 4 次正式提交机会，各题独立计数；重交复用同一提交记录，不重复发完成积分。学习积分口径：每题完成得 1 分，答对再加 1 分（全错也有完成分，满分是题数×2）；拍照/视频提交暂不发学习积分", "next": "教师查看证据"},
    "evidence": {"who": "沙盒模拟器", "creates": "仅本轮练习的作业得分、逐题结果、错题和积分", "visible_to": "本轮沙盒的教师与虚拟学生", "other_role_sees": "正式档案和知识地图不接收沙盒记录；真实家长只看已发布且获授权的内容", "communication_tip": "这一步练的是普通作业结果回流，不模拟周末课或地图掌握度；不同场景的记录可以关联同一学生，但掌握度只按地图题首答计算", "next": "针对性练习"},
    "targeted": {"who": "AI 草稿 + 教师审核", "creates": "针对性练习", "visible_to": "教师审核后给指定学生", "other_role_sees": "学生只看到教师确认发布后的练习", "communication_tip": "明确说明练习为什么被生成、依据哪次测试/哪些错题", "next": "继续练习并回流"},
    "class_review": {"who": "教师", "creates": "班级复盘讲义草稿", "visible_to": "教师确认后再发布", "other_role_sees": "草稿阶段学生不可见；发布后按课堂流程使用", "communication_tip": "区分“系统建议复盘”和“教师确认发布”", "next": "互动课堂"},
    "interactive": {"who": "教师主导/学生参与", "creates": "课堂事件与随堂反馈", "visible_to": "对应课堂参与者", "other_role_sees": "学生收到邀请/随堂检测；教师看汇总；家长只看适合家长端的结果摘要", "communication_tip": "邀请学生讲解不是系统评价，学生可以拒绝且不形成负面证据", "next": "积分/复盘/下一轮教学"},
    "points": {"who": "规则或教师", "creates": "可追溯积分动态", "visible_to": "教师/学生/家长摘要", "other_role_sees": "不同角色看到同一积分事实的不同解释层级", "communication_tip": "必须显示积分来源，避免用户把总分误解为学习成绩。自动积分（答题、晚托练习、周末课结算、课堂讲解）同一件事只记一次，重复提交或重复点结算不会再加分；老师手工加减分不受这个限制", "next": "长期激励与评价"},
    "history": {"who": "系统归档", "creates": "只读往期教学", "visible_to": "授权角色", "other_role_sees": "当前工作台减少旧内容，但学生连续档案仍保留历史", "communication_tip": "结束班级不等于删除学生或删除成绩", "next": "阶段衔接"},
    "transition": {"who": "教师/管理员", "creates": "同一学生的阶段变化计划", "visible_to": "授权角色", "other_role_sees": "学生/家长看到的是同一学生下一阶段的连续变化，而不是一个新账号", "communication_tip": "强调学生ID连续性，避免升年级重复建档", "next": "下一阶段继续同一档案"},
    "classroom": {"who": "学生参与", "creates": "课堂参与/随堂反馈", "visible_to": "学生本人/教师汇总", "other_role_sees": "教师看到参与结果；家长只看适合家长端的摘要", "communication_tip": "讲解邀请可拒绝，拒绝不形成负面证据", "next": "作业与随堂反馈"},
    "assignments": {"who": "教师布置、学生完成", "creates": "待办、进行中与完成状态", "visible_to": "学生/教师/家长状态页", "other_role_sees": "学生负责作答；家长看状态；教师看完成情况", "communication_tip": "保存草稿不等于正式提交；只交部分题时显示进行中", "next": "逐题作答或查看状态"},
    "answer": {"who": "学生", "creates": "草稿或某一道题的正式提交", "visible_to": "草稿仅学生本人，正式提交后教师可见历史", "other_role_sees": "教师只有正式提交后才获得结果，并可按整份作业追加修改次数", "communication_tip": "答案自动保存为草稿；每题默认合计 4 次正式提交机会，提交一题不会覆盖其他题", "next": "继续其他题或查看提交结果"},
    "result": {"who": "系统根据提交形成", "creates": "进行中/完成状态、得分、知识点、错题和首次完成积分", "visible_to": "按角色授权显示", "other_role_sees": "教师看教学证据与逐题历史；家长看摘要", "communication_tip": "分数始终以全卷为分母；第一次覆盖全部题目后只发一次积分，后续修改不重复发", "next": "针对性练习/学情"},
    "practice": {"who": "学生完成、教师可审核来源", "creates": "下一轮练习结果", "visible_to": "学生/教师", "other_role_sees": "教师可看到结果继续调整教学", "communication_tip": "告诉学生为什么收到这组题", "next": "继续回流学情"},
    "progress": {"who": "系统汇总", "creates": "长期趋势视图", "visible_to": "学生/教师/家长摘要", "other_role_sees": "各角色看到不同解释层级", "communication_tip": "重点解释趋势和证据来源，不只说一个总分", "next": "下一步学习"},
    "rewards": {"who": "规则/教师评价产生", "creates": "积分动态", "visible_to": "学生/教师/家长摘要", "other_role_sees": "积分来源一致，展示粒度不同", "communication_tip": "积分不是学业成绩", "next": "持续激励"},
    "wrongbook": {"who": "提交/教师确认形成", "creates": "错题记录", "visible_to": "学生/教师", "other_role_sees": "教师可用于针对练习", "communication_tip": "错题用于下一轮学习，不用于贴负面标签", "next": "针对性练习"},
    "learning": {"who": "家长查看", "creates": "无业务写入", "visible_to": "关联家长", "other_role_sees": "教师维护课程事实，学生参与课程", "communication_tip": "家长先确认孩子、班级和教师是否正确", "next": "孩子作业"},
    "overview": {"who": "管理员", "creates": "管理视图", "visible_to": "管理员", "other_role_sees": "教师/学生/家长不会看到后台管理总览", "communication_tip": "总览用于发现问题，不直接替教师完成教学", "next": "账号和班级关系"},
    "users": {"who": "管理员", "creates": "教师/家长账号", "visible_to": "管理员及对应账号本人", "other_role_sees": "新账号登录后只看到自身角色功能", "communication_tip": "创建账号时要明确角色和后续入口", "next": "班级与教学归属"},
    "classes": {"who": "管理员/教师", "creates": "教学归属关系", "visible_to": "按角色可见", "other_role_sees": "教师看到自己的班级；学生看到自己的归属；家长看到关联孩子信息", "communication_tip": "调班/换老师改变关系，不复制学生档案", "next": "教学开始"},
    "audit": {"who": "管理员查看", "creates": "无新增业务事实", "visible_to": "管理员", "other_role_sees": "普通用户只看到自身功能结果", "communication_tip": "审计用于追溯谁在什么时候做了什么", "next": "定位问题"},
    "system": {"who": "管理员", "creates": "系统级设置", "visible_to": "管理员", "other_role_sees": "设置会影响可用功能，但不应改写历史学习事实", "communication_tip": "系统设置和教学数据是两个边界", "next": "持续治理"},
    "account": {"who": "当前用户", "creates": "账号偏好/安全操作", "visible_to": "账号本人", "other_role_sees": "其他角色不应直接看到账号安全信息", "communication_tip": "身份切换和账号退出要区分", "next": "返回角色主线"},
    "teacher_textbook_map": {"who": "教师", "creates": "本校教材知识地图草稿、题目分档与发布版本", "visible_to": "教师；发布后对应年级学生可见", "other_role_sees": "学生只能做已发布地图中的诊断和小测；家长看不到老师的草稿", "communication_tip": "从工作台的全部功能进入教材知识地图；先核对教材目录，挑选并审核题目、分档，再由老师发布。三科星图是另一套练习入口，不会替老师发布教材地图。", "next": "学生做诊断，老师核对首答与薄弱点"},
    "teacher_exam_goal": {"who": "教师", "creates": "考试目标、模拟卷、专项练习、再测卷及报告草稿", "visible_to": "教师；布置后学生可做卷，报告发布后关联家长可见", "other_role_sees": "学生做老师布置的模拟卷与专项；家长只看到已发布报告", "communication_tip": "从工作台的全部功能进入考试提分；先选班级和考试范围，备足已审核题目才发卷；再测后老师核对报告再发布。三科限时冲刺是另一套专项入口。", "next": "学生作答，再测后老师核对并发布家长报告"},
}

STEP_RELATIONSHIPS["teacher_weekend_plan"]["communication_tip"] += " 课次导航中青绿色表示有课件，文字另分待审／已审；按钮上的“当前”文字表示选中，浅灰表示暂无课件。各学科共用标识，有课件不等于可以开课。"
STEP_RELATIONSHIPS["teacher_weekend_plan"]["communication_tip"] += " 已有教案可在互动课件中预检导入预制课件包；默认不覆盖，勾选替换可保留上一版并生成待审核草稿，不改教案和习题。"
STEP_RELATIONSHIPS["teacher_weekend_plan"]["communication_tip"] += " 语文课在六环节课件与审核中逐项核对；缺少素材会明确显示。补充课件草稿不会自动审核或覆盖已有课件，整体预览默认收起。"
STEP_RELATIONSHIPS["teacher_weekend_plan"]["communication_tip"] += " 如果只需要上传一个文件，可在课次行点“导入教案/整包”上传 JSON，一次带入教案、随堂题和互动课件草稿；按整包内容识别，扩展名丢失也可导入；普通 Word/PDF 本地提取，约定格式可本地拆题；其他内容只有功能门禁允许时才调用 AI，门禁拒绝时保存原文草稿，不自动拆题或匹配图片；题目与课件仍要分别审核。"
STEP_RELATIONSHIPS["teacher_weekend_plan"]["communication_tip"] += " 第4环节按已通过的随堂练习逐题配置课件；课堂公布该题答案后才展示对应讲解。"
STEP_RELATIONSHIPS["teacher_weekend_plan"]["communication_tip"] += " 数学补充课件只按本课教案和已审核题目生成待审草稿；第5环节必须逐题对应教案题号，第6环节在教案要求时必须同时有已审核的运算题和可能性题。资料不全会明确拦截，不生成替代题或虚构学生错题；教师核对内容后再审核。"
STEP_RELATIONSHIPS["teacher_weekend_plan"]["communication_tip"] += " 语文课先选择并保存阅读课或作文课型；没有课型的旧课显示待选择，不会被系统猜测。课型和导入成功不代表素材关系或学生可见权限已验收。"
STEP_RELATIONSHIPS["teacher_weekend_rehearsal"]["communication_tip"] += " Edge 的普通话语音识别会将录音交给 Azure 语音服务处理；每段录音前需重新勾选授权，识别期间不要重复点击语音按钮，失败提示会显示浏览器返回的故障类别。"
STEP_RELATIONSHIPS["teacher_weekend_rehearsal"]["communication_tip"] += " 启动时核对本课已有课件页是否可以展示；不要求每个环节单独配置课件页。已有课件按原页逐页模拟；没有独立课件页的环节按本环节教案和已审核练习互动，不补造课件。切换幻灯片会同步更新 AI 的内容，模拟学生针对当前页提具体问题。每张已有课件页完成一轮师生互动后才计入进度，全部完成才可生成报告。"
STEP_RELATIONSHIPS["teacher_weekend_rehearsal"]["communication_tip"] += " 数学缺稿可按教案和已审核题目补成待审草稿：第5环节只用教案指定且唯一匹配的题目，第6环节按教案核对运算题与可能性题；任何来源缺失都显示原因并暂停该环节，真实学生错题没有记录时不编造。"
STEP_RELATIONSHIPS["teacher_weekend_rehearsal"]["communication_tip"] += " 教师可在环节间切换，但结束前要完成全部环节、全部课件页上的模拟学生提问、教师回应和学生回应；对话会标出对应的课件原页和幻灯片页。"
STEP_RELATIONSHIPS["teacher_weekend_class"]["communication_tip"] += " 数学继续七环节；阅读课和作文课使用各自六环节。新课堂冻结创建时的流程配置，已经创建的课堂不会随课型选择变化。语文素材分组与学生端逐步开放仍在开发，不能把教师大屏内容视为学生接口已通过权限验收。"
STEP_RELATIONSHIPS["teacher_weekend_class"]["communication_tip"] += " 创建和开始语文课堂均检查六环节缺项及逐页审核；普通教案默认本地导入，外发需要独立授权。完整课件冻结版本仍待施工，请勿在授课中修改备课课件。"
STEP_RELATIONSHIPS["teacher_weekend_class"]["communication_tip"] += " 若教师控制页已点配音而大屏没出声，看大屏提示并在大屏音频条手动点播放。"
STEP_RELATIONSHIPS["student_exam_paper"]["communication_tip"] += " 英语听力和语文听写的限播次数在声音真正开始播放时才扣；未出声就失败，可在同一题重试。"

STEP_RELATIONSHIPS["teacher_weekend_writing_review"] = {"who": "教师", "creates": "作文课六环节的审核素材与开课资格", "visible_to": "教师；确认且审核通过后才会冻结进新课堂", "other_role_sees": "学生和家长只会看到教师在课堂逐项开放的内容", "communication_tip": "导入作文整包后按素材归属检查内容。可批量确认已分类的待审核项，也可批量忽略未分类项；两种操作都需教师明确确认并记入修订历史。忽略项仍可在素材列表恢复。最后仍须单独点审核通过；缺少六环节内容、范文未达要求或配图未绑定范文段落时不能开课。", "next": "作文课开课检查"}
STEP_RELATIONSHIPS["teacher_weekend_plan"]["communication_tip"] += " 作文整包预览后导入，直接进入素材审核；下次从课次行点“继续作文备课”返回；可对已分类素材批量确认、对未分类项批量忽略，操作会记录修订历史且不代替最终审核通过。"

SCENARIO_PRESETS: dict[str, dict[str, Any]] = {
    "empty": {"title": "从零开始", "description": "从建立班级开始完整练习。"},
    "assigned": {"title": "从已布置作业开始", "description": "自动准备班级、学生、试卷和已布置作业，直接练学生端/关联角色体验。"},
    "submitted": {"title": "从已提交结果开始", "description": "自动准备一次学生提交，直接练证据回流、针对性练习和学情沟通。"},
    "classroom": {"title": "从课堂复盘开始", "description": "自动准备班级结果与复盘草稿，直接练互动课堂、随堂检测和积分评价。"},
}


@dataclass
class SandboxSession:
    session_id: str
    owner_user_id: int
    primary_role: str
    current_role: str
    linked_mode: str = "choose"
    created_at: float = field(default_factory=time.time)
    touched_at: float = field(default_factory=time.time)
    next_id: int = 1
    progress: dict[str, str] = field(default_factory=dict)
    data: dict[str, Any] = field(default_factory=lambda: {
        "classes": [],
        "students": [],
        "papers": [],
        "assignments": [],
        "submissions": [],
        "targeted_practices": [],
        "class_reviews": [],
        "classroom_events": [],
        "points": [],
        "history": [],
        "transitions": [],
        "accounts": [],
        "point_rules": [],
        "audit": [],
        "system_settings": {},
        "wrong_questions": [],
        "guardian_links": [],
    })
    events: list[dict[str, Any]] = field(default_factory=list)

    def new_id(self) -> int:
        value = self.next_id
        self.next_id += 1
        return value

    def touch(self) -> None:
        self.touched_at = time.time()



def _sample_questions(
    session: SandboxSession,
    knowledge: str = "小数乘法",
    count: int = 4,
    subject: str = "数学",
) -> list[dict[str, Any]]:
    subject = str(subject or "数学").strip()
    if subject == "语文":
        templates = [
            {"type": "单选", "prompt": "“僻静”的意思更接近哪一项？", "options": ["热闹嘈杂", "安静偏僻", "宽阔明亮", "整齐干净"], "correctIndex": 1},
            {"type": "判断", "prompt": "判断：“拟人”是把事物当作人来写的一种表达方式。", "options": ["正确", "错误"], "correctIndex": 0},
            {"type": "填空", "prompt": "填空：“白日依山尽”的下一句是____。", "correctAnswer": "黄河入海流"},
            {"type": "填空", "prompt": "“一丝不苟”中的“苟”在这个词里更接近____的意思。", "correctAnswer": "马虎"},
            {"type": "简短回答", "prompt": "写出“安静”的一个近义词。", "correctAnswer": "宁静", "acceptedAnswers": ["宁静", "寂静", "清静"]},
            {"type": "单选", "prompt": "下面哪一项属于比喻句？", "options": ["月亮像一只小船。", "我今天去学校。", "请把门关上。", "天气真好。"], "correctIndex": 0},
        ]
    elif subject == "英语":
        templates = [
            {"type": "单选", "prompt": "Choose the correct word: She ___ to school every day.", "options": ["go", "goes", "going", "gone"], "correctIndex": 1},
            {"type": "判断", "prompt": "判断：“I am happy.” 的意思是“我很开心”。", "options": ["正确", "错误"], "correctIndex": 0},
            {"type": "填空", "prompt": "Complete: I ___ a book every evening.", "correctAnswer": "read"},
            {"type": "单选", "prompt": "Choose the best word for “健康的”.", "options": ["healthy", "hungry", "heavy", "helpful"], "correctIndex": 0},
            {"type": "填空", "prompt": "Complete: We ___ friends.", "correctAnswer": "are"},
            {"type": "简短回答", "prompt": "Write the English word for “自然”.", "correctAnswer": "nature"},
        ]
    else:
        templates = [
            {"type": "单选", "prompt": "0.8 × 0.5 的结果是？", "options": ["0.4", "4", "0.04", "40"], "correctIndex": 0},
            {"type": "判断", "prompt": "判断：2.4 × 0.5 = 1.2。", "options": ["正确", "错误"], "correctIndex": 0},
            {"type": "填空", "prompt": "填空：1.25 × 4 = ____。", "correctAnswer": "5"},
            {"type": "计算", "prompt": "计算：3.6 × 2.5 = ____。", "correctAnswer": "9"},
            {"type": "简短应用题", "prompt": "每本练习册 2.5 元，买 4 本一共 ____。", "correctAnswer": "10元", "acceptedAnswers": ["10元", "10 元"], "placeholder": "例如：10元（含单位）"},
            {"type": "单选", "prompt": "0.06 × 10 的结果是？", "options": ["0.006", "0.06", "0.6", "6"], "correctIndex": 2},
            {"type": "填空", "prompt": "填空：7.2 × 0.1 = ____。", "correctAnswer": "0.72"},
            {"type": "简短应用题", "prompt": "一段路每千米用时 0.75 小时，8 千米共用时 ____。", "correctAnswer": "6小时", "acceptedAnswers": ["6小时", "6 小时"], "placeholder": "例如：6小时（含单位）"},
        ]

    questions: list[dict[str, Any]] = []
    for i in range(max(1, count)):
        template = deepcopy(templates[i % len(templates)])
        template["id"] = session.new_id()
        template["index"] = i + 1
        template["knowledge"] = knowledge
        template["answerKind"] = "choice" if "options" in template else "text"
        template.setdefault("placeholder", "输入答案")
        questions.append(template)
    return questions


def _answer_correct(question: dict[str, Any], value: Any) -> bool:
    if value is None:
        return False
    if question.get("answerKind") == "choice":
        try:
            return int(value) == int(question.get("correctIndex"))
        except (TypeError, ValueError):
            return False

    actual = "".join(str(value).strip().lower().split())
    accepted = [question.get("correctAnswer"), *(question.get("acceptedAnswers") or [])]
    return any(
        actual == "".join(str(candidate).strip().lower().split())
        for candidate in accepted
        if candidate is not None
    )

def _seed_role_context(session: SandboxSession) -> None:
    """Prepare only the upstream facts a role needs in order to practice."""
    if session.primary_role == "teacher":
        return

    if session.primary_role in {"student", "parent"}:
        cls = {"id": session.new_id(), "name": "五年级实操班", "grade": 5, "teacher": "周老师（虚拟）"}
        student = {
            "id": session.new_id(),
            "name": "小禾",
            "username": "xiaohe01",
            "classID": cls["id"],
            "className": cls["name"],
            "grade": 5,
        }
        questions = _sample_questions(session, count=6, subject="数学")
        paper = {
            "id": session.new_id(),
            "title": "小数乘法练习",
            "grade": 5,
            "subject": "数学",
            "textbook": "人教版",
            "knowledge": "小数乘法",
            "questions": questions,
            "reviewed": True,
        }
        assignment = {
            "id": session.new_id(),
            "title": "小数乘法练习",
            "classID": cls["id"],
            "paperID": paper["id"],
            "studentIDs": [student["id"]],
            "due": "本周五",
            "status": "open",
        }
        session.data["classes"].append(cls)
        session.data["students"].append(student)
        session.data["papers"].append(paper)
        session.data["assignments"].append(assignment)
        session.data["guardian_links"].append({"parent": "小禾家长", "studentID": student["id"]})

        if session.primary_role == "parent":
            total = len(questions)
            correct = max(1, round(total * 0.75))
            score = round(correct * 100 / total)
            session.data["submissions"].append({
                "id": session.new_id(),
                "assignmentID": assignment["id"],
                "studentID": student["id"],
                "studentName": student["name"],
                "score": score,
                "correct": correct,
                "total": total,
                "knowledge": paper["knowledge"],
                "accuracy": score,
                "wrongCount": total - correct,
                "source": "seeded_parent_view",
            })
            session.data["points"].append({"id": session.new_id(), "studentID": student["id"], "points": correct, "source": "练习完成"})
            session.data["history"].append({"id": session.new_id(), "classID": cls["id"], "className": "四年级实操班", "status": "read_only"})
        return

    if session.primary_role == "admin":
        teacher = {"id": session.new_id(), "name": "周老师", "username": "teacher_demo", "role": "teacher", "status": "正常"}
        student = {"id": session.new_id(), "name": "小禾", "username": "student_demo", "role": "student", "status": "在读"}
        parent = {"id": session.new_id(), "name": "小禾家长", "username": "parent_demo", "role": "parent", "status": "正常"}
        session.data["accounts"].extend([teacher, student, parent])
        session.data["classes"].append({"id": session.new_id(), "name": "五年级实操班", "grade": 5, "teacher": teacher["name"], "teacherID": teacher["id"]})
        session.data["point_rules"].append({"id": session.new_id(), "name": "练习完成", "points": 2, "active": True})
        session.data["audit"].append({"id": session.new_id(), "action": "账号示例", "detail": "演示环境初始化", "actor": "系统"})
        session.data["system_settings"] = {"loginSecurity": "开启", "teachingCycle": "当前学期", "featureFlags": "默认"}

class TrainingSandboxStore:
    def __init__(self, ttl_seconds: int = TRAINING_TTL_SECONDS, max_sessions: int = TRAINING_MAX_SESSIONS):
        self.ttl_seconds = ttl_seconds
        self.max_sessions = max_sessions
        self._items: dict[str, SandboxSession] = {}
        self._lock = threading.RLock()

    def _prune(self) -> None:
        now = time.time()
        expired = [sid for sid, item in self._items.items() if now - item.touched_at > self.ttl_seconds]
        for sid in expired:
            self._items.pop(sid, None)
        if len(self._items) <= self.max_sessions:
            return
        oldest = sorted(self._items.values(), key=lambda item: item.touched_at)
        for item in oldest[: len(self._items) - self.max_sessions]:
            self._items.pop(item.session_id, None)

    def create(self, owner_user_id: int, role: str, linked_mode: str = "choose") -> SandboxSession:
        with self._lock:
            self._prune()
            sid = secrets.token_urlsafe(18)
            item = SandboxSession(
                session_id=sid,
                owner_user_id=owner_user_id,
                primary_role=role,
                current_role=role,
                linked_mode=linked_mode,
            )
            _seed_role_context(item)
            self._items[sid] = item
            return item

    def get(self, session_id: str, owner_user_id: int) -> SandboxSession:
        with self._lock:
            self._prune()
            item = self._items.get(session_id)
            if not item or item.owner_user_id != owner_user_id:
                raise KeyError(session_id)
            item.touch()
            return item

    def reset(self, session_id: str, owner_user_id: int) -> SandboxSession:
        with self._lock:
            old = self.get(session_id, owner_user_id)
            fresh = SandboxSession(
                session_id=old.session_id,
                owner_user_id=old.owner_user_id,
                primary_role=old.primary_role,
                current_role=old.primary_role,
                linked_mode=old.linked_mode,
            )
            _seed_role_context(fresh)
            self._items[session_id] = fresh
            return fresh

    def count_for_owner(self, owner_user_id: int) -> int:
        """Count live ephemeral training sessions owned by one authenticated user."""
        with self._lock:
            self._prune()
            return sum(1 for item in self._items.values() if item.owner_user_id == owner_user_id)

    def clear_for_owner(self, owner_user_id: int) -> int:
        """Clear only this user's ephemeral training sessions.

        Training sandbox state is deliberately isolated from the production
        database. This method cannot delete classes, students, assignments,
        submissions, points, wrong questions, or learning evidence.
        """
        with self._lock:
            self._prune()
            session_ids = [
                sid for sid, item in self._items.items()
                if item.owner_user_id == owner_user_id
            ]
            for sid in session_ids:
                self._items.pop(sid, None)
            return len(session_ids)


STORE = TrainingSandboxStore()


class StartTrainingBody(BaseModel):
    linked_mode: str = Field(default="choose", pattern="^(choose|switch|simulate)$")


class TrainingActionBody(BaseModel):
    action: str = Field(min_length=1, max_length=80)
    payload: dict[str, Any] = Field(default_factory=dict)


def _role(user: Any) -> str:
    role = str(getattr(user, "role", "") or "").strip().lower()
    if role not in ROLE_FLOW:
        raise HTTPException(403, "当前身份暂不支持实操沙盒")
    return role


def _payload(session: SandboxSession) -> dict[str, Any]:
    return {
        "ok": True,
        "training": True,
        "persistent": False,
        "sessionID": session.session_id,
        "primaryRole": session.primary_role,
        "currentRole": session.current_role,
        "linkedMode": session.linked_mode,
        "flow": ROLE_FLOW.get(session.primary_role, []),
        "relationships": STEP_RELATIONSHIPS,
        "scenarioPresets": SCENARIO_PRESETS,
        "progress": deepcopy(session.progress),
        "data": deepcopy(session.data),
        "events": deepcopy(session.events[-80:]),
        "notice": "这是临时实操沙盒；不会写入真实班级、学生、作业、积分或学习证据。",
    }


def _need(items: list[dict[str, Any]], label: str) -> dict[str, Any]:
    if not items:
        raise HTTPException(409, f"请先完成：{label}")
    return items[-1]


def _event(session: SandboxSession, action: str, detail: str) -> None:
    session.events.append({
        "id": session.new_id(),
        "action": action,
        "detail": detail,
        "role": session.current_role,
        "at": int(time.time()),
    })


def apply_training_action(session: SandboxSession, action: str, payload: dict[str, Any]) -> None:
    p = payload or {}
    session.touch()

    if action == "load_scenario":
        preset = str(p.get("preset", "empty")).strip()
        if preset not in SCENARIO_PRESETS:
            raise HTTPException(400, "未知练习场景")
        if preset == "empty":
            session.current_role = session.primary_role
            session.data = SandboxSession(
                session_id=session.session_id,
                owner_user_id=session.owner_user_id,
                primary_role=session.primary_role,
                current_role=session.primary_role,
                linked_mode=session.linked_mode,
            ).data
            session.progress = {}
            session.events = []
            session.next_id = 1
            _seed_role_context(session)
            _event(session, action, "preset=empty")
            return
        if session.primary_role != "teacher":
            raise HTTPException(400, "当前预置场景仅支持教师主线")
        # Presets are built through the same sandbox actions so page relationships
        # and downstream behavior stay identical to a user-driven training run.
        if not session.data["classes"]:
            apply_training_action(session, "create_class", {"name": "五年级实操班", "grade": 5})
        if not session.data["students"]:
            apply_training_action(session, "add_student", {"name": "小禾", "username": "xiaohe01"})
        if not session.data["papers"]:
            apply_training_action(session, "create_paper", {"subject": "数学", "textbook": "人教版", "knowledge": "小数乘法", "questionCount": 8})
            apply_training_action(session, "review_paper", {})
        if not session.data["assignments"]:
            apply_training_action(session, "assign", {"title": "小数乘法练习", "due": "本周五"})
        if preset in {"submitted", "classroom"} and not session.data["submissions"]:
            apply_training_action(session, "simulate_student_submission", {"correct": 6})
        if preset == "classroom" and not session.data["class_reviews"]:
            apply_training_action(session, "create_class_review", {})
        _event(session, action, f"preset={preset}")
        return

    if action == "rewind_step":
        step = str(p.get("step", "")).strip()
        flow = ROLE_FLOW.get(session.primary_role, [])
        ids = [x["id"] for x in flow]
        if step not in ids:
            raise HTTPException(400, "未知教学步骤")
        start = ids.index(step)
        for step_id in ids[start:]:
            session.progress.pop(step_id, None)
        session.current_role = session.primary_role
        if session.primary_role == "teacher":
            if step == "create_class":
                for key in ("classes", "students", "papers", "assignments", "submissions", "targeted_practices", "class_reviews", "classroom_events", "points", "history", "transitions"):
                    session.data[key].clear()
            elif step == "add_student":
                for key in ("students", "papers", "assignments", "submissions", "targeted_practices", "class_reviews", "classroom_events", "points", "history", "transitions"):
                    session.data[key].clear()
            elif step in {"paper", "review"}:
                if step == "paper":
                    session.data["papers"].clear()
                elif session.data["papers"]:
                    session.data["papers"][-1]["reviewed"] = False
                for key in ("assignments", "submissions", "targeted_practices", "class_reviews", "classroom_events", "points", "history", "transitions"):
                    session.data[key].clear()
            elif step == "assign":
                for key in ("assignments", "submissions", "targeted_practices", "class_reviews", "classroom_events", "points", "history", "transitions"):
                    session.data[key].clear()
            elif step == "student_submission":
                for key in ("submissions", "targeted_practices", "class_reviews", "classroom_events", "points", "history", "transitions"):
                    session.data[key].clear()
            elif step == "targeted":
                session.data["targeted_practices"].clear()
                for key in ("class_reviews", "classroom_events", "history", "transitions"):
                    session.data[key].clear()
            elif step == "class_review":
                session.data["class_reviews"].clear()
                session.data["classroom_events"].clear()
            elif step == "interactive":
                session.data["classroom_events"].clear()
            elif step == "history":
                session.data["history"].clear()
                session.data["transitions"].clear()
            elif step == "transition":
                session.data["transitions"].clear()
        elif session.primary_role == "student":
            if step == "answer":
                for key in ("submissions", "targeted_practices", "points", "wrong_questions"):
                    session.data[key].clear()
            elif step == "practice" and session.data["targeted_practices"]:
                session.data["targeted_practices"][-1]["status"] = "assigned"
        _event(session, action, f"step={step}")
        return

    if action == "set_linked_mode":
        mode = str(p.get("mode", "")).strip()
        if mode not in {"choose", "switch", "simulate"}:
            raise HTTPException(400, "关联角色体验方式无效")
        session.linked_mode = mode
        _event(session, action, f"linked_mode={mode}")
        return

    if action == "visit_step":
        step = str(p.get("step", "")).strip()
        valid = {x["id"] for x in ROLE_FLOW.get(session.primary_role, [])}
        if step not in valid:
            raise HTTPException(400, "未知教学步骤")
        session.progress[step] = str(p.get("status", "done"))
        _event(session, action, step)
        return

    if session.primary_role == "student" and action == "student_submit_self":
        assignment = _need(session.data["assignments"], "教师布置作业")
        student = _need(session.data["students"], "学生身份")
        paper = _need(session.data["papers"], "作业试卷")
        if session.data["submissions"]:
            raise HTTPException(409, "这份沙盒作业已经提交，可重置沙盒后重新练习")
        submitted_answers = p.get("answers") if isinstance(p.get("answers"), dict) else {}
        normalized = {str(key): value for key, value in submitted_answers.items()}
        total = len(paper["questions"])
        correct = sum(
            1
            for question in paper["questions"]
            if _answer_correct(question, normalized.get(str(question["id"])))
        )
        score = round(correct * 100 / max(1, total))
        sub = {
            "id": session.new_id(),
            "assignmentID": assignment["id"],
            "studentID": student["id"],
            "studentName": student["name"],
            "score": score,
            "correct": correct,
            "total": total,
            "knowledge": paper["knowledge"],
            "accuracy": score,
            "wrongCount": total - correct,
            "source": "student_training",
        }
        session.data["submissions"].append(sub)
        session.data["points"].append({"id": session.new_id(), "studentID": student["id"], "points": correct, "source": "练习完成"})
        for question in paper["questions"]:
            answer = normalized.get(str(question["id"]))
            if not _answer_correct(question, answer):
                session.data["wrong_questions"].append({"id": session.new_id(), "questionID": question["id"], "knowledge": question["knowledge"], "prompt": question["prompt"]})
        session.data["targeted_practices"].append({"id": session.new_id(), "studentID": student["id"], "knowledge": paper["knowledge"], "basedOnSubmissionID": sub["id"], "questionCount": 4, "status": "assigned"})
        session.progress["answer"] = "done"
        _event(session, action, f"submission={sub['id']}:score={score}")
        return

    if session.primary_role == "student" and action == "complete_student_practice":
        practice = _need(session.data["targeted_practices"], "提交一次作业后生成针对性练习")
        practice["status"] = "completed"
        session.progress["practice"] = "done"
        _event(session, action, f"practice={practice['id']}:completed")
        return

    if session.primary_role == "admin" and action == "admin_create_account":
        role = str(p.get("role", "teacher")).strip()
        if role not in {"teacher", "parent"}:
            raise HTTPException(400, "管理员练习只创建教师或家长账号")
        obj = {"id": session.new_id(), "name": str(p.get("name", "练习账号"))[:100], "username": str(p.get("username", f"demo{session.next_id}"))[:100], "role": role, "status": "正常"}
        session.data["accounts"].append(obj)
        session.data["audit"].append({"id": session.new_id(), "action": "账号创建", "detail": f"{role}:{obj['username']}", "actor": "当前沙盒管理员"})
        session.progress["users"] = "done"
        _event(session, action, f"account={obj['id']}:{role}")
        return

    if session.primary_role == "admin" and action == "admin_create_class":
        teachers = [x for x in session.data["accounts"] if x.get("role") == "teacher"]
        teacher = teachers[-1] if teachers else None
        if not teacher:
            raise HTTPException(409, "请先创建教师账号")
        obj = {"id": session.new_id(), "name": str(p.get("name", "五年级实操班"))[:120], "grade": int(p.get("grade", 5)), "teacher": teacher["name"], "teacherID": teacher["id"]}
        session.data["classes"].append(obj)
        session.data["audit"].append({"id": session.new_id(), "action": "班级创建", "detail": obj["name"], "actor": "当前沙盒管理员"})
        session.progress["classes"] = "done"
        _event(session, action, f"class={obj['id']}")
        return

    if session.primary_role == "admin" and action == "admin_set_point_rule":
        obj = {"id": session.new_id(), "name": str(p.get("name", "课堂参与"))[:80], "points": max(0, min(int(p.get("points", 2)), 100)), "active": True}
        session.data["point_rules"].append(obj)
        session.data["audit"].append({"id": session.new_id(), "action": "积分规则", "detail": f"{obj['name']}:+{obj['points']}", "actor": "当前沙盒管理员"})
        session.progress["points"] = "done"
        _event(session, action, f"point_rule={obj['id']}")
        return

    if session.primary_role == "admin" and action == "admin_set_system":
        key = str(p.get("key", "trainingFeature"))[:60]
        value = str(p.get("value", "开启"))[:120]
        session.data["system_settings"][key] = value
        session.data["audit"].append({"id": session.new_id(), "action": "系统设置", "detail": f"{key}={value}", "actor": "当前沙盒管理员"})
        session.progress["system"] = "done"
        _event(session, action, f"system={key}")
        return

    if session.primary_role != "teacher":
        raise HTTPException(400, "当前身份的这个步骤只读；请使用页面上的完成/跳过继续")

    if action == "create_class":
        name = str(p.get("name", "")).strip() or "五年级一班"
        grade = int(p.get("grade", 5))
        if not 1 <= grade <= 12:
            raise HTTPException(400, "年级无效")
        obj = {"id": session.new_id(), "name": name[:120], "grade": grade, "teacher": "当前沙盒教师"}
        session.data["classes"].append(obj)
        session.progress["create_class"] = "done"
        _event(session, action, f"class={obj['id']}:{obj['name']}")
        return

    if action == "add_student":
        cls = _need(session.data["classes"], "建立班级")
        name = str(p.get("name", "")).strip() or "小禾"
        username = str(p.get("username", "")).strip() or f"sandbox{session.new_id()}"
        obj = {
            "id": session.new_id(),
            "name": name[:100],
            "username": username[:100],
            "classID": cls["id"],
            "className": cls["name"],
            "grade": cls["grade"],
        }
        session.data["students"].append(obj)
        session.progress["add_student"] = "done"
        _event(session, action, f"student={obj['id']}:{obj['name']}")
        return

    if action == "create_paper":
        cls = _need(session.data["classes"], "建立班级")
        count = max(1, min(int(p.get("questionCount", 8)), 30))
        subject = str(p.get("subject", "数学"))[:30]
        knowledge = str(p.get("knowledge", "小数乘法"))[:120]
        if knowledge == "小数乘法" and subject in {"语文", "英语"}:
            knowledge = {"语文": "词语理解与表达", "英语": "基础词汇与句型"}[subject]
        textbook = str(p.get("textbook", "人教版"))[:80]
        questions = _sample_questions(session, knowledge=knowledge, count=count, subject=subject)
        obj = {
            "id": session.new_id(),
            "title": str(p.get("title", f"{subject}练习"))[:160],
            "grade": cls["grade"],
            "subject": subject,
            "textbook": textbook,
            "knowledge": knowledge,
            "questions": questions,
            "reviewed": False,
        }
        session.data["papers"].append(obj)
        session.progress["paper"] = "done"
        _event(session, action, f"paper={obj['id']}:questions={count}")
        return

    if action == "review_paper":
        paper = _need(session.data["papers"], "组卷")
        paper["reviewed"] = True
        paper["reviewNote"] = str(p.get("note", "题型、答案方式、难度和积分已检查"))[:300]
        session.progress["review"] = "done"
        _event(session, action, f"paper={paper['id']}:reviewed")
        return

    if action == "assign":
        cls = _need(session.data["classes"], "建立班级")
        paper = _need(session.data["papers"], "组卷")
        if not paper.get("reviewed"):
            raise HTTPException(409, "请先审核试卷")
        students = [x for x in session.data["students"] if x["classID"] == cls["id"]]
        if not students:
            raise HTTPException(409, "请先添加学生")
        obj = {
            "id": session.new_id(),
            "title": str(p.get("title", paper["title"]))[:160],
            "classID": cls["id"],
            "paperID": paper["id"],
            "studentIDs": [x["id"] for x in students],
            "due": str(p.get("due", "本周五"))[:40],
            "status": "open",
        }
        session.data["assignments"].append(obj)
        session.progress["assign"] = "done"
        _event(session, action, f"assignment={obj['id']}:students={len(students)}")
        return

    if action in {"switch_to_student", "simulate_student_submission", "student_submit"}:
        assignment = _need(session.data["assignments"], "布置作业")
        student = _need(session.data["students"], "添加学生")
        paper = _need(session.data["papers"], "组卷")
        if action == "switch_to_student":
            session.current_role = "student"
            session.linked_mode = "switch"
            _event(session, action, f"student={student['id']}")
            return
        if action == "student_submit" and session.current_role != "student":
            raise HTTPException(409, "请先切换到虚拟学生视角，或选择自动模拟")
        total = len(paper["questions"])
        submitted_answers = p.get("answers")
        if action == "student_submit" and isinstance(submitted_answers, dict):
            normalized = {str(key): value for key, value in submitted_answers.items()}
            correct = sum(
                1
                for question in paper["questions"]
                if _answer_correct(question, normalized.get(str(question["id"])))
            )
        else:
            correct = max(0, min(total, int(p.get("correct", max(1, round(total * 0.75))))))
        score = round(correct * 100 / max(1, total))
        existing = [x for x in session.data["submissions"] if x["assignmentID"] == assignment["id"] and x["studentID"] == student["id"]]
        if existing:
            raise HTTPException(409, "这份沙盒作业已经提交，可重置沙盒后重新练习")
        obj = {
            "id": session.new_id(),
            "assignmentID": assignment["id"],
            "studentID": student["id"],
            "studentName": student["name"],
            "score": score,
            "correct": correct,
            "total": total,
            "knowledge": paper["knowledge"],
            "accuracy": score,
            "wrongCount": total - correct,
            "source": "manual_virtual_student" if action == "student_submit" else "simulated_linked_role",
        }
        session.data["submissions"].append(obj)
        session.data["points"].append({
            "id": session.new_id(),
            "studentID": student["id"],
            "points": correct,
            "source": "练习完成",
        })
        if action == "simulate_student_submission":
            session.progress["student_submission"] = "done"
        _event(session, action, f"submission={obj['id']}:score={score}")
        return

    if action == "return_primary_role":
        session.current_role = session.primary_role
        _event(session, action, "return_primary")
        return

    if action == "create_targeted_practice":
        submission = _need(session.data["submissions"], "学生提交或自动模拟提交")
        obj = {
            "id": session.new_id(),
            "studentID": submission["studentID"],
            "knowledge": submission["knowledge"],
            "basedOnSubmissionID": submission["id"],
            "questionCount": max(3, min(int(p.get("questionCount", 6)), 15)),
            "status": "draft",
        }
        session.data["targeted_practices"].append(obj)
        session.progress["targeted"] = "done"
        _event(session, action, f"targeted={obj['id']}")
        return

    if action == "create_class_review":
        submission = _need(session.data["submissions"], "至少一次学生提交")
        cls = _need(session.data["classes"], "建立班级")
        obj = {
            "id": session.new_id(),
            "classID": cls["id"],
            "knowledge": submission["knowledge"],
            "summary": f"围绕{submission['knowledge']}生成课堂复盘草稿",
            "status": "draft",
        }
        session.data["class_reviews"].append(obj)
        session.progress["class_review"] = "done"
        _event(session, action, f"class_review={obj['id']}")
        return

    if action == "run_interactive_classroom":
        review = _need(session.data["class_reviews"], "生成课堂复盘")
        obj = {
            "id": session.new_id(),
            "reviewID": review["id"],
            "mode": str(p.get("mode", "师生共讲"))[:30],
            "quickCheck": True,
            "studentResponse": str(p.get("studentResponse", "已完成"))[:30],
        }
        session.data["classroom_events"].append(obj)
        session.progress["interactive"] = "done"
        _event(session, action, f"classroom={obj['id']}")
        return

    if action == "archive_history":
        cls = _need(session.data["classes"], "建立班级")
        obj = {"id": session.new_id(), "classID": cls["id"], "className": cls["name"], "status": "read_only"}
        session.data["history"].append(obj)
        session.progress["history"] = "done"
        _event(session, action, f"history={obj['id']}")
        return

    if action == "create_transition":
        student = _need(session.data["students"], "添加学生")
        obj = {
            "id": session.new_id(),
            "studentID": student["id"],
            "from": str(p.get("from", f"{student['grade']}年级")),
            "to": str(p.get("to", f"{student['grade'] + 1}年级")),
            "status": "practice_plan",
        }
        session.data["transitions"].append(obj)
        session.progress["transition"] = "done"
        _event(session, action, f"transition={obj['id']}")
        return

    if action == "review_points":
        _need(session.data["points"], "学生提交")
        session.progress["points"] = "done"
        _event(session, action, "points_reviewed")
        return

    raise HTTPException(400, "未知沙盒操作")


def install_v1_training_sandbox_routes(implementation: ModuleType) -> None:
    app = implementation.app
    if getattr(app.state, "v1_training_sandbox_routes_installed", False):
        return

    router = APIRouter()

    @router.post(TRAINING_PREFIX + "/start", include_in_schema=False)
    def start_training(body: StartTrainingBody, user=Depends(implementation.current_user)):
        role = _role(user)
        item = STORE.create(int(user.id), role, body.linked_mode)
        return _payload(item)

    @router.get(TRAINING_PREFIX + "/cleanup-preview", include_in_schema=False)
    def preview_training_cleanup(user=Depends(implementation.current_user)):
        count = STORE.count_for_owner(int(user.id))
        return {
            "ok": True,
            "marker": "changying_v1_training_cleanup_v1",
            "scope": "ephemeral_training_sessions_only",
            "eligibleSessionCount": count,
            "productionDataAffected": False,
            "requiresConfirmation": count > 0,
        }

    @router.post(TRAINING_PREFIX + "/cleanup-all", include_in_schema=False)
    def cleanup_training_sessions(user=Depends(implementation.current_user)):
        cleared = STORE.clear_for_owner(int(user.id))
        return {
            "ok": True,
            "marker": "changying_v1_training_cleanup_v1",
            "scope": "ephemeral_training_sessions_only",
            "clearedSessionCount": cleared,
            "productionDataAffected": False,
        }

    @router.get(TRAINING_PREFIX + "/{session_id}", include_in_schema=False)
    def read_training(session_id: str, user=Depends(implementation.current_user)):
        try:
            item = STORE.get(session_id, int(user.id))
        except KeyError:
            raise HTTPException(404, "实操沙盒不存在或已过期") from None
        return _payload(item)

    @router.post(TRAINING_PREFIX + "/{session_id}/action", include_in_schema=False)
    def training_action(session_id: str, body: TrainingActionBody, user=Depends(implementation.current_user)):
        try:
            item = STORE.get(session_id, int(user.id))
        except KeyError:
            raise HTTPException(404, "实操沙盒不存在或已过期") from None
        apply_training_action(item, body.action, body.payload)
        return _payload(item)

    @router.post(TRAINING_PREFIX + "/{session_id}/reset", include_in_schema=False)
    def reset_training(session_id: str, user=Depends(implementation.current_user)):
        try:
            item = STORE.reset(session_id, int(user.id))
        except KeyError:
            raise HTTPException(404, "实操沙盒不存在或已过期") from None
        return _payload(item)

    app.include_router(router)
    app.state.v1_training_sandbox_routes_installed = True


__all__ = [
    "ROLE_FLOW",
    "ROLE_MENU_PAGE_IDS",
    "SCENARIO_PRESETS",
    "STEP_RELATIONSHIPS",
    "STORE",
    "TRAINING_PREFIX",
    "TrainingSandboxStore",
    "apply_training_action",
    "install_v1_training_sandbox_routes",
]



