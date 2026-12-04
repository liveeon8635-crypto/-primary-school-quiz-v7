"""Pure assistant routing hints; never a data-authorization decision."""

from collections.abc import Mapping
from urllib.parse import parse_qs, urlsplit


def resolve_assistant_context(body, user) -> dict:
    """Resolve capability from the authenticated user's role and UI context.

    ``body`` may be a request model or a mapping. Its role, identity and
    capability fields are deliberately ignored. ``active_assessment`` and
    ``business_stage`` are UI hints, not verified assessment or teaching state.
    Class/course identifiers are neither validated nor returned. Callers must
    retain role-scoped data queries, consent checks and direct-answer guards.

    ``stage`` is one of navigation, assessment, game, before_class, in_class,
    after_class, learning or office. A recognized business_stage may refine
    teacher-office context; it can never change the selected capability.
    ``local_preferred`` tells the caller to use deterministic local handling
    for navigation and game rules before considering a model call.
    """
    def field(name, default=None):
        return body.get(name, default) if isinstance(body, Mapping) else getattr(body, name, default)

    role = getattr(user, "role", "")
    role = role if isinstance(role, str) else ""
    question = field("question", "")
    question = question.strip().lower() if isinstance(question, str) else ""
    raw_page = field("page", "")
    raw_page = raw_page.strip() if isinstance(raw_page, str) else ""
    try:
        url = urlsplit(raw_page)
        # Accept only site-relative UI paths. Drop query identifiers and other
        # query values, retaining only a recognized legacy page selector below.
        page = url.path.rstrip("/") or "/v1"
        if url.scheme or url.netloc or not page.startswith("/") or "\\" in page:
            page = "/v1"
        selector = parse_qs(url.query).get("page", [""])[0] if page in ("/v1/tool", "/classic") else ""
    except ValueError:
        page, selector = "/v1", ""

    routes = {
        "/v1/knowledge-battle": "game",
        "/v1/math-star-map": "knowledge_map",
        "/v1/english-star-map": "knowledge_map",
        "/v1/chinese-star-map": "knowledge_map",
        "/v1/knowledge-map": "knowledge_map",
        "/v1/my-knowledge-map": "knowledge_map",
        "/v1/exam-prep": "exam_prep",
        "/v1/exam-paper": "exam_prep",
        "/v1/exam-report": "exam_prep",
        "/v1/weekend-plan": "weekend",
        "/v1/weekend": "weekend",
        "/v1/weekend-board": "weekend",
        "/v1/weekend-practice": "weekend",
        "/v1/weekend-report": "weekend",
        "/v1/homework": "homework",
        "/v1/training": "training",
        "/v1/workspace": "assistant",
    }
    selectors = {
        "assignments": "assignments", "practice": "practice",
        "quiz": "assessment", "assessment": "assessment", "test": "assessment",
        "knowledgeBattle": "game", "knowledgeMap": "knowledge_map",
        "homework": "homework", "classrooms": "teaching",
        "students": "student_profile", "feedback": "feedback",
    }
    module = selectors.get(selector, routes.get(page, "unknown"))
    if selector in selectors:
        page += "?page=" + selector

    # Destination/feature questions beat the surrounding assessment page.
    explicit_navigation = any(term in question for term in (
        "在哪", "哪里", "入口", "打开", "进入", "跳转", "返回", "怎么进", "如何进",
        "找不到", "怎么用", "如何用", "怎么操作", "页面用途", "这个页面", "功能介绍",
        "从哪里开始", "现在该做", "下一步做什么",
        "where is", "where can", "how to open", "go to", "navigate", "back to",
    ))
    # "下一步怎么做" alone is product guidance, but "这题下一步怎么做"
    # belongs to the active question rather than an unrelated feature card.
    academic_question = any(term in question for term in (
        "这题", "题目", "解题", "计算", "选项", "答案", "为什么", "不会",
    ))
    workflow_navigation = any(
        prefix + action in question
        for prefix in ("怎么", "如何", "怎样")
        for action in ("布置", "上传", "导入", "查看", "创建", "提交", "审核", "发布")
    ) or any(term in question for term in ("保存到哪", "试卷保存", "导入的试卷", "导入的题目", "上传的题目"))
    # Academic phrasing can contain “哪里” or “怎么用” too. A clear product
    # destination still wins; a question about the current problem does not.
    product_destination = any(term in question for term in (
        "入口", "页面", "功能", "工作台", "反馈记录", "作业列表", "知识地图",
        "打开", "进入", "跳转", "返回", "上传", "导入", "布置", "发布",
    ))
    navigation = workflow_navigation or (
        explicit_navigation and (not academic_question or product_destination)
    ) or ("下一步" in question and not academic_question)
    game_question = any(term in question for term in ("知识对战", "对战", "王塔", "游戏规则", "knowledge battle"))
    if game_question:
        module = "game"

    capability = "navigation"
    if not navigation:
        if role == "teacher":
            capability = "teacher_office"
        elif role == "parent":
            capability = "parent_learning"
        elif role == "student":
            if module == "game":
                capability = "game"
            elif field("active_assessment", False) is True or any(
                term in question for term in ("题", "知识点", "分数", "理解", "不会", "思路", "讲解", "学会")
            ):
                capability = "answer_help"

    stage = {
        "navigation": "navigation", "answer_help": "assessment",
        "game": "game", "parent_learning": "learning", "teacher_office": "office",
    }[capability]
    if capability == "teacher_office":
        stage = {
            "/v1/weekend-plan": "before_class", "/v1/weekend": "in_class",
            "/v1/weekend-board": "in_class", "/v1/weekend-report": "after_class",
            "/v1/exam-report": "after_class",
        }.get(page, stage)
        business_stage = field("business_stage")
        if isinstance(business_stage, str) and business_stage in (
            "before_class", "in_class", "after_class",
        ):
            stage = business_stage

    return {
        "version": "1",
        "role": role,
        "page": page,
        "module": module,
        "stage": stage,
        "capability": capability,
        "local_preferred": capability in ("navigation", "game"),
    }
