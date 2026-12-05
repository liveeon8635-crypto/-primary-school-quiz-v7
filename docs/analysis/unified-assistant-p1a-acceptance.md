# P1-A 统一长缨助手：施工与验收记录

状态：Draft PR，2026-12-05 已恢复原分支施工并补齐周末课堂与反馈交互；尚未验收通过，未合并、未部署。真实 iPad：`REAL_DEVICE_UNVERIFIED`。

2026-12-05 恢复基线为 main `f7bb476899c266e02f7b5f7b157f7e41c939c3be`，原 PR HEAD 为 `8f3df5b92ef8eb8609180accad5a9424fdfdb229`；保留原分支及现有 Draft PR 1277，用保留历史的同步提交接入最新 main，未强推。此次补齐教师真实班级选择器、课堂环节、学生真实选择题/快捷求助接线，以及反馈历史追加文字/附件回显、确认后继续追加和伙伴软键盘避让。最新证据入口见 [`恢复验证记录`](../../artifacts/p1a/resume-verification-20261205.md)，历史测试数字不能替代当前 HEAD 的结果。

2026-12-04 复核补充：精确 main 全仓 CI 为 1952 passed / 23 failed / 25 skipped，修复前 PR 为 2040 passed / 33 failed / 26 skipped。两次失败名单逐项比较，新增五项页面安全检查和五项周末课堂 DOM 模拟失败；先前 287 项本地定向通过不能替代全仓验收。修复范围、基线 23 项逐项分类及最新验证入口见 [`CI 回归修复记录`](../../artifacts/p1a/ci-regression-repair.md)。

## 范围和运行接线

复用 `v1_product_assistant.py` 的面板、query 路由、学习数据与 AI 授权链。历史 `include_standalone_assistant` 页面改挂同一个面板；伙伴形象、身份胶囊、奖励动效、题目提示仍由原模块负责。助手默认收起，页面快捷按钮只打开公共面板并填入问题，不自动发送。

| 能力 | 真实运行路径 | 本轮边界 |
|---|---|---|
| 网站导航 | query → `resolve_assistant_context` → `_guidance_cards` / `_local_answer` | 本地处理页面与功能问法，不读学情、不调用模型 |
| 答题辅助 | 页面可见题干/选项 → query → 直接索答守卫 → 现有 `_ai_call` | 仅学生题目上下文；保留监护同意、外发授权与配额；不读取隐藏答案 |
| 游戏助手 | 游戏页面/游戏问题 → 本地玩法说明及 `/v1/knowledge-battle` | 不代答、不操作对局、不改积分；未新增对局策略引擎 |
| 教师办公 | 真实 teacher 身份 → 既有本地教学生产流程说明 | 保留讲义审核、发布与课堂流程说明；不自动生成并写入教学记录，不外发未审核自由文本 |
| 家长学情 | 真实 parent 身份 → 现有绑定孩子摘要 → 现有授权链/本地降级 | 显式孩子必须为本校有效关联学生；多孩子未选定时拒绝 AI；不扩大数据可见范围 |

`assistant_context.py` 是调度提示，不能授予权限。角色来自服务端用户；客户端 identity/role/capability 不改变角色。class_id/course_id/business_stage 是界面上下文，不授权查询，不加入学生数据提示。底座不设置年级上下限。

## 统一与保留的入口

统一：原产品助手入口、历史独立神话助手入口（Arena、周末课、晚托等）、数学学习建议的页面内求助按钮，均指向公共 `window.ChangyingAssistant`。公开接口包含 open/close/context/invalidate。

保留在原业务：题目分步提示、晚托阶梯教学、老师办公表单与审核、课堂/系统通知、伙伴奖励动效、反馈提交及反馈记录页。它们承担具体业务，不伪装成新的聊天能力。课堂大屏继续不挂聊天助手。

三科地图与专项页面学习建议改为文档流内展示，求助按钮打开公共面板；不再自动弹出另一浮动建议面板。题目页原提示展开、地图返回、模块选择与提交防重逻辑继续由原页面执行。对战和最新 main 新增的教师对战储备台也接入公共面板，身份胶囊沿用现有会话读取。

## 上下文与请求生命周期

`assistant_lifecycle.js` 持有 scope/generation，以及问答、反馈各自的 serial 和可用时的 AbortController；两通道互不取消。scope 变化清理会话、输入、附件和反馈视图，恢复问答标签并收起面板。请求返回和图片读取完成都再次核对 ticket；即使 abort 无效也不接纳旧响应。反馈记录读取仅捕获范围，不取消问答。聊天及题目上下文不持久化。

实际题干从三科 `.ma-q-text` 读取，已选选项从 `.ma-opt.picked` 读取；周末课堂选择题用显式可见题干标记和 `aria-pressed` 读取已选项，按刚操作的题目选择上下文。测试走真实开题/点选/快捷求助流程确认。含“这题错在哪里/怎么用乘法”的学科问句不会被“哪里/怎么用”误归为页面导航。URL 指定助手标签时，先等待身份及初始界面范围稳定再打开，主动关闭会取消未消费的打开意图。

指纹包括账号、身份、URL/Classic 页面、孩子、课程、班级、业务阶段、当前题干/选项/位置；也观察既有课程选择状态、选择框和显式上下文事件。测试中的课程/班级/孩子切换使用隔离状态 fixture，不能替代所有真实教学页面的现场验收。未来新增页面应提供既有 state/query 约定或 `data-assistant-*` / `changying:assistant-context` 接口。

## 反馈保护与明确限制

普通助手初始化、打开、关闭、恢复及上下文变化不请求反馈列表。待验收通知消费用户主动打开反馈菜单/记录得到的数据；反馈中心将同次结果广播给通知，不为通知额外请求列表。换账号后丢弃旧记录响应。

**行为变化：登录后立即自动提示反馈待验收，改为主动查看反馈后更新提示。** 原 GET `/v1/product-feedback/mine` 仍有 token 更新、Freeman 同步和奖励写入副作用；本轮不修改该后端，不新增 Freeman 调用。无法在“不自动请求此 GET”的同时保留登录自动刷新。P2 应拆出无副作用状态读取后再恢复自动提示；当前不能声称该体验完全不变。

保留主动反馈、追加图片、验收入口、记录跳转、奖励与回执业务。本轮测试不提交或重放真实反馈；应用路由测试用隔离 SQLite 和 mock，浏览器记录是显式 fixture。

## 验证环境与证据口径

所有应用测试使用临时 SQLite；没有连接生产 PostgreSQL。模型与 Freeman 在针对性测试中 mock/禁止调用，没有用真实用户反馈或真实学情发外部请求。

- `test_assistant_context.py`：可信角色、导航优先、页面规范化、阶段和年级无硬编码。
- `test_unified_assistant_api.py`：真实登录用户与应用路由，五能力接线、伪造身份、跨家庭孩子拒绝及直接索答守卫。
- `test_unified_assistant_browser.py`：真实应用渲染 HTML + Chromium + 显式 API fixture；角色共享一个面板，主动反馈通知，快捷按钮，移动布局，以及账号/题目/孩子/课程/班级/页面切换的迟到响应。测试刻意移除 query 的 abort signal 验证返回归属检查。
- `test_math_mobile_practice_interaction.py`：隔离学生数据库、真实路由与真实业务交互；Safari 12 UA 仍由 Chromium 执行，不是 Safari 内核或 iPad 实机。
- 现有助手、反馈、实操沙盒、监护同意、晚托、对战与兼容测试用于检查回归。

CI 未安装 Playwright，新增 Chromium 模块在该环境明确 skip；本地 Chromium 结果单独记录，不将 CI 绿等同浏览器验收通过。Safari 编译产物检查仍由现有兼容测试与本地构建检查执行。

截图 `artifacts/p1a/before-fixture-mobile.png` 由 `capture_before.py` 读取原施工基线的助手/伙伴/Arena Python 源码，使用显式本地身份和空业务响应生成；`after-fixture-mobile.png` 是新面板，业务数据由隔离 SQLite 的真实学生路由提供；`after-mobile.png` 是缩小视口输入区。均为 Chromium，业务数据不完全相同，只用于识别面板和入口变化，不能作为严格同数据视觉对比。真实 iPad 软键盘与触摸仍需人工验收。

另在 Browser pane 使用临时 SQLite、正常免费注册与登录，完成真实 teacher 导航问答：query 200、navigation、一个面板、反馈列表请求 0、Freeman 请求 0、控制台错误 0；375×812 视口下边界为 x=11、width=353，没有横向溢出。观察结果见 `artifacts/p1a/preview-evidence.json`。预览工具内部截图未导出。

最终本地核心套件（含真实接口、浏览器、监护授权、反馈及沙盒）：**268 passed，0 failed，0 skipped**。Safari/三科完整流程与伙伴回归：**19 passed，0 failed，0 skipped**。两个不重叠的最终定向套件合计 **287 passed**，不是全仓统计；不把重复运行相加。本地 Harness Guard passed，未使用 wiring-exempt。编译漂移检查：54 routes、78 scripts、missing=[]、extra=[]。

扩大回归中两项对战失败保留：`test_battle_maps_tiers_and_trophy_protection` 期望 (70,-10)，实际 (80,0)；`test_battle_real_routes_and_student_flow` 期望第二次题目 grade=3，实际不符。通过只读加载 `1b819aa5…` 原始生产 Python 源码，在隔离 SQLite 独立重现同样两项失败；相关测试及规则/接口文件相对 main 未改。复现器为 `artifacts/p1a/check_baseline_failures.py`。这两项不是本轮全绿项，也没有为 P1-A 修改对战规则或放宽断言。

精确 SHA、PR-head CI、最终测试明细与冲突检查在 Draft PR 描述中记录。

## 并行改动、风险和回退

施工起点 `30b5ca75750566387612d026c8ee0119c719f5b7`。只读复查时，原并行 PR（head `b03e4f09461e03e23bab8a22f9ab631c346995a0`）已由他人合并，main 为 `1b819aa5e848437a863ca31070a8722db260df16`。交集为 Safari manifest、实操沙盒与维护指南。施工分支须重放到最新 main，保留对方 1～9 年级规则与说明，随后重新生成 Safari 产物；不修改、关闭或代合并对方 PR。

风险等级：黄。跨页面共享上下文与反馈通知时机有可观察变化；真机键盘和新增教学流程仍需独立复核。回退时整体撤销本 P1-A 提交及对应 Safari 产物，不回滚年级扩展提交；本轮没有 schema、迁移、生产配置或历史数据变更。

交付终点为 Draft PR 和证据，不合并 main、不部署 Render、不更新 Secrets，不提前实施 P1-B/P1-C/P1-D/P2。文档和沙盒变更需要负责人独立审核及人工合并。
