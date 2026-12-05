# PR 1277 smoke 自动修复（2026-12-05）

## 远端失败与准确基线

- 失败 head：`e4eeb27006452db53defd7617db0fb2331d0d4ac`。
- [smoke run 47478233136](https://github.com/liveeon8635-crypto/-primary-school-quiz-v7/actions/runs/47478233136)：2050 passed / 24 failed / 27 skipped；guard passed。
- 精确 main `f7bb476899c266e02f7b5f7b157f7e41c939c3be` 的 [run 47271592191](https://github.com/liveeon8635-crypto/-primary-school-quiz-v7/actions/runs/47271592191)：1949 passed / 27 failed / 25 skipped。
- 使用已有准确 main 原始日志与本次远端失败日志比较：新增失败 1 项，原有 4 项 Safari 编译漂移失败已不在本次名单，其余 23 项失败仍在。不能把本地定向通过或基线失败解释为远端全绿。完整用例集合见 `autofix-smoke-comparison-20261205.json`。

## 根因与补丁

新增失败 `test_weekend_invite_session.py::test_invitation_layout_and_late_old_response_do_not_replace_current_class` 的 Node DOM fixture 不实现标准 `setAttribute`。真实课堂 `paint()` 在发布新增 `data-assistant-*` 上下文时抛错，被原 refresh catch 捕获，测试后续读取 `requests[0].path` 时才报 undefined。真实浏览器拥有该方法，最终课堂浏览器交互已通过。

只为测试元素补充 `setAttribute(k,v){this.attrs[k]=String(v)}`，不删减或放宽原邀请内容、课堂切换、迟到响应及默认折叠断言。不修改生产代码或编译资产。测试数据库使用既有临时 SQLite，浏览器 API fixture 不外发 AI/Freeman。

## 验证与边界

首次本地扩大验证中，新增邀请失败用例通过；其余 6 项控制页用例因 Windows 默认 GBK 在向 Node 传递页面脚本时发生 `UnicodeEncodeError`，不是 CI 同一错误。按已有验证环境设置 `PYTHONUTF8=1` 重跑原套件，没有为此修改代码。最终邀请、控制页、课堂练习与统一助手课堂/反馈测试为 **22 passed / 0 failed / 0 skipped**，耗时 42.592 秒，结果见 `autofix-weekend-20261205.xml`。`5215771c` 的 Harness Guard passed。新提交远端 CI 由已开启的应用自动监控继续报告，不自行轮询。

剩余 23 项基线失败涉及题库/年级契约、对战、登录有效期、权限和页面等独立领域；本 P1-A 不修改授权服务/解绑/token 生命周期，不回退 1—9 年级成果，不放宽测试使 CI 变绿。仍保持 Draft、未合并、未部署，真实旧 iPad 仍为 REAL_DEVICE_UNVERIFIED。
