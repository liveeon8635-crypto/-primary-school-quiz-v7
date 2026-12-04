# P1-A 统一长缨助手：施工与验收记录

状态：Draft PR 交付准备中；未合并、未部署。真实 iPad：`REAL_DEVICE_UNVERIFIED`。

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

数学页面学习建议改为文档流内展示，求助按钮打开公共面板；不再自动弹出另一浮动建议面板。题目页原提示展开、地图返回、模块选择与提交防重逻辑继续由原页面执行。

## 上下文与请求生命周期

`assistant_lifecycle.js` 持有 scope/generation/serial 和可用时的 AbortController。scope 变化清理会话、输入、附件和反馈视图，收起面板。请求返回和图片读取完成都再次核对 ticket；即使 abort 无效也不接纳旧响应。聊天及题目上下文不持久化。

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

截图 `artifacts/p1a/before-mobile.png` 来自施工前未登录页面，`after-mobile.png` 来自隔离 fixture 下的助手交互及缩小视口。二者状态不同，只记录各自环境，不能作为严格同状态视觉对比；真实 iPad 软键盘与触摸仍需人工验收。

最终测试统计、精确 SHA、PR-head CI 与冲突检查在 Draft PR 描述中记录。

## 并行改动、风险和回退

施工起点 `30b5ca75750566387612d026c8ee0119c719f5b7`。只读复查时，原并行 PR（head `b03e4f09461e03e23bab8a22f9ab631c346995a0`）已由他人合并，main 为 `1b819aa5e848437a863ca31070a8722db260df16`。交集为 Safari manifest、实操沙盒与维护指南。施工分支须重放到最新 main，保留对方 1～9 年级规则与说明，随后重新生成 Safari 产物；不修改、关闭或代合并对方 PR。

风险等级：黄。跨页面共享上下文与反馈通知时机有可观察变化；真机键盘和新增教学流程仍需独立复核。回退时整体撤销本 P1-A 提交及对应 Safari 产物，不回滚年级扩展提交；本轮没有 schema、迁移、生产配置或历史数据变更。

交付终点为 Draft PR 和证据，不合并 main、不部署 Render、不更新 Secrets，不提前实施 P1-B/P1-C/P1-D/P2。文档和沙盒变更需要负责人独立审核及人工合并。
