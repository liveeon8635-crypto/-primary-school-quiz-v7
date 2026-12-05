# P1-A 验收证据

本目录只包含合成身份/隔离数据库证据，不含真实反馈、真实学情、登录凭据或服务密钥。

| 文件 | 含义与限制 |
|---|---|
| before-fixture-mobile.png | 从原施工基线 `30b5ca75…` 读取助手/伙伴/Arena Python 源码，显式 fixture 身份与空业务数据；旧独立面板 |
| after-fixture-mobile.png | 新统一面板；真实应用 HTML，账号和 query 响应是浏览器 fixture，学习列表由临时 SQLite 路由提供 |
| after-mobile.png | 新助手实际点击发送并展示 fixture 回复，缩小视口检查输入区；不是 iPad 软键盘实测 |
| capture_before.py | 原基线截图复现脚本；只读 git，临时 SQLite，不连接生产 |
| check_baseline_failures.py | main 原始生产 Python 源码加载器，独立复现两项既有对战测试失败；不改源码或 checkout |
| ci-regression-repair.md | 独立复核后十项新增 CI 回归的修复范围，以及精确 main 23 项失败逐项分类 |
| ci-failure-comparison.json | 精确 main 与修复前 PR 两次远端全仓 CI 的完整失败名单差集 |
| preview-evidence.json | 历史 Browser pane 中正常免费注册、登录后真实教师导航问答的观察结果；内部截图未导出 |
| resume-verification-20261205.md | 恢复原分支后的施工、当前测试结果、入口清单、边界、文件交集及回退办法 |
| resume-pr-overlap-20261205.json | 本轮与 PR 1274 / 1278 的只读文件交集 |
| autofix-smoke-20261205.md / autofix-smoke-comparison-20261205.json | e4eeb270 远端 smoke 对准确 main 的失败差集与课堂邀请 DOM fixture 修复 |
| autofix-weekend-20261205.xml | 邀请隔离、控制页、课堂练习及统一助手课堂/反馈的本次定向验证 |
| resume-weekend-class-20261205.png | 真实教师班级选择器切换到 B 后，旧请求回复未进入新范围（合成业务响应） |
| resume-weekend-question-20261205.png | 真实课堂题目按钮求助、选项接线及换题隔离后的助手（合成业务响应） |
| resume-feedback-records-20261205.png / resume-feedback-center-20261205.png | 文字及附件追加历史、确认后追加回显；Chromium fixture，不是真实用户反馈 |

前后截图的业务数据不完全相同，不能用作严格同状态像素对比；它们用于核对面板形态和唯一入口。页面源代码仍沿用各自伙伴形象、题目专业提示与反馈业务。

运行测试时 `tests/conftest.py` 强制临时 SQLite。测试 API 使用真实应用登录与权限；模型和 Freeman 由测试替身阻断。浏览器迟到响应测试刻意忽略 abort，验证 generation/请求序号检查有效。真实三科微测测试另验证 `.ma-q-text` 和 `.ma-opt.picked` 接线、原有返回/分发流程及小学/初中账号页面。

当前限制：`REAL_DEVICE_UNVERIFIED`。未合并、未部署。登录自动待验收提示改为主动读取反馈后更新，P2 才能治理有副作用的反馈 GET。

最终测试数量、PR-head CI、Harness Guard 和精确 HEAD 以 Draft PR 描述为准；详细接线与风险见 `docs/analysis/unified-assistant-p1a-acceptance.md`。
