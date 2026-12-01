# 文镜（WenJing）测试与质量报告（第8条）

## 1. 环境
- 操作系统：Windows 11
- Python：3.13.14（依赖按 requirements.txt 锁定）
- Node：v26.14.0（项目内 `.tools` 便携版）+ npm 11.21.3
- 数据库：开发 SQLite（`sqlite+aiosqlite`）
- LLM：`LLM_MOCK=true`（离线降级），未调用外部 API
- 测试框架：pytest + pytest-asyncio（`asyncio_mode=auto`）、pytest-cov

## 2. 用例统计
- pytest 结果：**91 passed**（第12条自检后；含单选题答案修复用例）
- 覆盖范围：认证/加密/审计、文档解析与统计特征、LLM 检测与降级、融合与三档路由、业务闭环、证据包、过程留痕、申诉、治理、权限、上传安全、限流、指标、对抗回归、remote 降级、选择题答案。
- 关键增强用例见第 7 节。

## 3. 覆盖率（`pytest --cov=app --cov-report=term-missing`）
- 总体：**75%**（要求 ≥70%，通过）
- services 层：约 **91%**（要求 ≥85%，通过）

services 关键文件覆盖率：
| 文件 | 覆盖率 |
|---|---|
| answer_detector | 92% |
| bootstrap | 100% |
| calibration | 100% |
| detection_service | 84% |
| evidence_pack | 88% |
| explainability | 100% |
| fusion | 100% |
| llm_detector | 77% |
| multi_signal | 95% |
| parser | 89% |
| policy | 100% |
| process_trace | 100% |
| question_generator | 100% |
| routing | 100% |
| state_machine | 87% |
| stats_detector | 92% |
| teaching_support | 100% |

> 说明：`llm_detector._call_chat` 的真实 HTTP 路径（163-199 行）未覆盖，属 Mock 模式下的预期缺口，生产联调需补充真实网络用例。

## 4. 并发压测（`scripts/load_test.py`）
配置：20 并发 × 每人 3 次提交 = 60 请求；Mock 模式；压测期间关闭限流。

结果：
```
{'concurrency': 20, 'submits_per_user': 3, 'total_requests': 60,
 'successes': 60, 'success_rate': 1.0, 'avg_ms': 772.6, 'p95_ms': 2709.47}
```
- 成功率：100%
- 平均耗时：772.6 ms
- P95 耗时：2709.47 ms

## 5. 三档路由与弃权回归
- 四态：`HIGH_CONFIDENCE_SUSPICIOUS` / `NEEDS_MANUAL_REVIEW` / `INSUFFICIENT_EVIDENCE` / `LOW_RISK_PASS`（阈值集中、策略快照优先级 assignment>course>global）。
- Mock/降级绝不进入高置信（`test_mock_never_high_confidence`）。
- 弃权不打扰教师：`INSUFFICIENT_EVIDENCE` 时 `abstain=true`、`notify_teacher=false`。
- 低置信按规则归入 `INSUFFICIENT_EVIDENCE`（第6条口径）；中等分数段转 `NEEDS_MANUAL_REVIEW`。
- 证据不足（短文本/关键特征缺失/严重冲突无第二信号）弃权。

## 6. 前端质量
- `npm run build`（`vue-tsc -b && vite build`）：**通过**（built in 11.95s）。
- `npm run lint`（ESLint 9 flat config + vue/ts parser）：**通过**（0 error）。
- 说明：ESLint 为第8条要求的开发期 lint 工具，已加入 devDependencies（非运行时库）；未引入其它运行时依赖。

## 7. 增强用例清单
- 业务闭环：`test_chain_a_reject_then_pass_then_complete`、`test_chain_b_three_answers_fail_to_manual_review`
- 治理增强：`test_evidence_export_snapshot_immutable`、`test_process_trace_permission`、`test_policy_priority_assignment_wins`、`test_mock_never_high_confidence`、`test_evidence_feature_attribution_and_localization`、`test_calibration_is_read_only`、`test_review_decide_does_not_change_threshold`
- 安全：`test_evidence_and_export_cross_student_forbidden`、`test_process_cross_student_forbidden`、`test_appeal_cross_student_forbidden`、`test_explainability_admin_only`、`test_upload_oversize_rejected`、`test_forged_extension_rejected`、`test_xss_payload_not_reflected_and_username_charset`、`test_login_lock_returns_remaining_time`、`test_rate_limit_auth`、`test_security_headers_and_request_id`
- 质量与可观测：`test_metrics_endpoint_returns_observability_fields`、`test_humanized_rewrite_keeps_signal_and_is_deterministic`、`test_policy_resolution_and_overrides`、`test_process_trace_functions`、`test_bootstrap_create_and_early_return`、`test_teaching_support_branches`、`test_answer_detector_pass_and_reasons`、`test_calibration_branches`、`test_explainability_json_and_markdown`
- 路由/融合/多信号：`test_routing`（12）、`test_fusion`（7）、`test_multi_signal`（5）

## 8. 已知问题与限制
1. `llm_detector` 真实网络调用路径未在测试覆盖；当前依赖 Mock/降级，需要在有 Key 的环境补充真实联调用例。
2. `scripts/rotate_key.py` 仅支持 SQLite（开发库）；生产 PostgreSQL 需在维护窗口用等价 SQL/ORM 脚本执行。
3. `/metrics` 的请求总数与 LLM 失败数为内存计数（进程重启清零）；检测次数、路由分布、弃权率等由数据库聚合。
4. 前端 Element Plus + ECharts 打包体积较大（>500kB 警告，不阻塞构建），可后续做手动分包。
5. 测试环境未创建教师账号，教师“仅本人课程”的过滤以代码实现 + 学生越权用例覆盖；如需完整正向用例可补充教师种子。
6. 限流在测试环境默认关闭（避免干扰），限流用例单独开启验证；压测时也关闭限流以避免 429。
7. `low_confidence` 按第6条归入 `INSUFFICIENT_EVIDENCE`（弃权），与本项目“不自动裁决”原则一致。