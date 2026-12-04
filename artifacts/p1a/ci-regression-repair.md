# P1-A CI 回归修复记录

状态：两组修复已实现，等待最终全仓验证；PR 保持 Draft，未合并、未部署。以下远端结果属于修复前 HEAD，不能当作修复后的验收结果。

## 精确基线与远端证据

- main：`1b819aa5e848437a863ca31070a8722db260df16`。
- 修复前 PR HEAD：`27727ffcf35c8d827759f8222caf9d4ca435720e`。
- [main 全仓 CI](https://github.com/liveeon8635-crypto/-primary-school-quiz-v7/actions/runs/47245415662)：1952 passed、23 failed、25 skipped。
- [修复前 PR 全仓 CI](https://github.com/liveeon8635-crypto/-primary-school-quiz-v7/actions/runs/47251058042)：2040 passed、33 failed、26 skipped。
- 逐项比较两次远端失败名单：main 的 23 项全部仍在 PR 中；PR 额外 10 项；无 main 独有失败。机器可读名单见 `ci-failure-comparison.json`。
- GitHub 当前 main 未前进；其自动部署记录 8274079761 对应同一 SHA，状态 success。本轮没有触发部署或改动生产设置。

## 十项新增回归

| 文件 | 用例 | 修复目标 |
|---|---|---|
| test_homework_help.py | test_student_page_lets_the_student_frame_one_question_before_sending | 公共助手与反馈中心改安全 DOM |
| test_homework_knowledge_views.py | test_pages_show_the_record_read_only_in_the_existing_screens | 同上，保留整页安全断言 |
| test_homework_solve.py | test_page_always_carries_the_fixed_warning_text | 同上，保留固定警示与安全断言 |
| test_homework_teacher_help.py | test_page_has_the_help_tab_and_the_ask_teacher_button | 同上，保留教师帮助入口 |
| test_weekend_feedback_upgrade.py | test_pages_carry_the_new_teacher_and_parent_controls | 同上，保留教师与家长控件 |
| test_weekend_control_boot.py | test_routed_control_boots_and_starts_without_missing_card_function | 补齐测试 DOM，继续检验开课 |
| test_weekend_control_boot.py | test_board_new_context_consumes_staged_login_and_popup_fallback | 保留大屏登录交接和弹窗降级 |
| test_weekend_control_boot.py | test_teacher_selects_one_class_before_creating_classroom | 保留选班再建课 |
| test_weekend_control_boot.py | test_control_15s_poll_preserves_playing_audio_element | 保留音频跨轮询不重建 |
| test_weekend_control_boot.py | test_control_single_slide_stage_advances_via_next_stage_button | 保留单页课件进入下一环节 |

另恢复 `test_homework_guided_help.py`、`test_homework_notices.py` 的整页安全检查，覆盖新注入的公共脚本；不以缩小检查范围消除失败。

## main 既有 23 项：逐项归类

以下“既有”来自精确 main 的远端全仓日志，不是按文件是否改动猜测。子进程用例需以其内部断言为原因，日志开头的 StarletteDeprecationWarning 不是失败原因。

| 文件 | 用例 | 基线失败现象 |
|---|---|---|
| test_arena_reading_corpus.py | test_every_builtin_question_has_readable_speech_without_raw_math_symbols | 年级集合预期 3–6，与现有范围不同 |
| test_audit_log_localization.py | test_every_current_teacher_audit_action_has_a_chinese_label | 三个审计动作缺中文名称 |
| test_battle_api.py | test_battle_real_routes_and_student_flow | 真实对战流程子进程断言失败；此前已独立复现第二次题目年级不符 |
| test_battle_rules.py | test_battle_maps_tiers_and_trophy_protection | 奖杯保护预期 (70,-10)，实际 (80,0) |
| test_builtin_question_bank.py | test_language_catalog_reports_unique_content_not_re_skinned_variant_count | 预期 8，实际 9 |
| test_chinese_builtin_map_and_sprints.py | test_builtin_chinese_map_nodes_and_all_10_question_types | 语文题型集合不符 |
| test_chinese_builtin_map_and_sprints.py | test_chinese_sprints_sections_and_mixed_timing | 语文专项模块列表不符 |
| test_classroom_quick_login.py | test_quick_login_end_to_end_rules | 课堂快登流程子进程断言失败 |
| test_cross_subject_auto_practice_e2e.py | test_english_and_chinese_auto_practice_reach_real_submission_loop | 跨学科练习流程子进程断言失败 |
| test_english_builtin_map_and_sprints.py | test_builtin_english_map_nodes_and_all_10_question_types | 英语题型集合不符 |
| test_english_builtin_map_and_sprints.py | test_english_arena_end_to_end_flow | 英语练习流程子进程断言失败 |
| test_english_builtin_map_and_sprints.py | test_english_sprints_abilities_and_mixed_timing | KeyError: ability |
| test_individual_workspace.py | test_personal_workspace_is_one_account_that_owns_its_own_student_list | 预期 2，实际 3 |
| test_math_builtin_map_and_sprints.py | test_math_arena_end_to_end_flow | 数学练习流程子进程断言失败 |
| test_multi_grade_arena_expansion.py | test_all_chinese_grades_3_4_5_6_maps_and_sprints_with_age_assists | Chinese G1 未满足测试预期十种题型 |
| test_multi_grade_arena_expansion.py | test_all_english_grades_3_4_5_6_maps_and_sprints_with_age_assists | English G3 未满足测试预期十种题型 |
| test_multi_grade_arena_expansion.py | test_multi_grade_arena_end_to_end | 多年级流程子进程断言失败 |
| test_prelaunch_security_hardening.py | test_production_ai_base_requires_operator_host_allowlist | 平台域名允许清单校验返回 HTTP 400 |
| test_r3_cross_role_sync_and_auth.py | test_r3_09_transfer_clears_unsubmitted_and_rebind_revokes_consent | 预期 403，实际 200；权限相关，未擅自调整 |
| test_v1_fixed_navigation.py | test_v1_capsule_is_fixed_on_desktop_and_a_bottom_bar_on_mobile | 固定导航 CSS 字符串预期不符 |
| test_v1_mastery_evidence.py | test_status_labels_describe_evidence_not_mastery | 学情证据说明文案预期缺失 |
| test_v1_student_practice_expanded_bank.py | test_chinese_options_preview_exposes_real_module_inventory | 预期 129，实际 133 |
| test_v1_student_practice_expanded_bank.py | test_chinese_same_stem_questions_are_distinguished_by_options | 预期 129，实际 133 |

## 修复后验证

- `test_weekend_control_boot.py`：6 passed，覆盖全部原控制流程，未跳过或删除用例。
- 七种学习小图、动态导航卡片及卡片节点构建专项：8 passed；恶意标签仅按文字显示，`javascript:` 链接回退站内入口，正常站内链接保留。
- 共享设备隔离与反馈 DOM 浏览器用例已通过；新增 menu / records / center 三个表面安全文字显示检查，反馈中心追加操作发往隔离替身，未提交真实反馈。完整套件结果以修复提交对应的 PR 描述及 CI 为准，不累加重跑数量。
- Safari 离线重建：54 routes / 78 scripts / 32 compiled；`--check` 为 missing=[] / extra=[]。
- Python AST 比较确认本轮除 `_ASSISTANT_SNIPPET` 外全部 Python/backend AST 不变，未修改反馈后端或新增 Freeman 调用。
- Browser pane 临时 SQLite 页面 `/v1/feedback` 能显示真实弹窗、按钮与未登录错误提示，控制台和服务端错误均为零；该检查不代表登录后完整流程验收。真实交互另由上述隔离 Chromium 用例覆盖，旧 iPad 仍为 `REAL_DEVICE_UNVERIFIED`。

提交后运行完整本地测试及新 PR-head CI。最终统计与精确修复 HEAD 记录在 [Draft PR](https://github.com/liveeon8635-crypto/-primary-school-quiz-v7/pull/1277) 描述；本记录中的基线不能冒充新 HEAD 的 CI 结果。既有 23 项仍阻止宣布完整 CI 全绿；不得把“没有新增回归”表述成“验收通过”，也不得以本地定向通过代替远端 CI。
