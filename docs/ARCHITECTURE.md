# 文镜架构说明（ARCHITECTURE）

> 合规底线：平台不自动裁决学术不端、不输出单一确定 AI 率作为事实、不替代师生沟通、不把检测结果直接用于惩罚。

## 1. 模块职责
| 模块 | 职责 |
|---|---|
| `backend/app/api/v1` | 路由与权限（RBAC + 对象级）、统一响应 |
| `backend/app/services` | 检测编排、统计特征、LLM、融合、路由、证据包、过程留痕、教学支持、校准、可解释、审计 |
| `backend/app/core` | 配置、加密、口令/JWT、错误码、限流、结构化日志、指标 |
| `backend/app/models` | SQLAlchemy 2.0 ORM（用户、课程作业、提交/检测、题目/答案、复核、策略、证据、过程、申诉、审计） |
| `backend/app/schemas` | Pydantic v2 请求/响应与输入校验 |
| `backend/app/db` | async 引擎/会话、声明式基类 |
| `backend/alembic` | 迁移（首个迁移 + 业务/证据/过程迁移） |
| `frontend/src` | Vue3 页面、API 封装（401 刷新重放）、Pinia、ECharts |
| `deploy` | Compose、Nginx、服务器初始化与备份脚本 |

## 2. 上传→检测→证据数据流
```mermaid
flowchart TD
  U[POST /submissions multipart] --> P[parser: 白名单+magic+10MB+docx解压上限]
  P --> Q[内容 AES-256-GCM 加密 + sha256]
  Q --> R{content_sha256 与历史相同?}
  R -- 是 --> R2[提示“与历史版本完全相同”，跳过重复检测]
  R -- 否 --> S[detection_service]
  S --> S1[stats_detector: 6 维特征]
  S --> S2[llm_detector: 分段判定 / Mock 降级]
  S2 --> S3[fusion: 0.35*stat + 0.65*llm]
  S3 --> S4[routing: 三档路由 + 弃权]
  S4 --> S5[多信号: 相似来源/元数据异常]
  S1 --> D[(detections: 分数/特征/段落/阈值快照/版本)]
  S4 --> D
  S5 --> E[(evidence_packs: 归因/定位/引文密文/限制)]
  D --> T{final >= 阈值?}
  T -- 是 --> TR[ARTICLE_REJECTED]
  T -- 否 --> TP[ARTICLE_PASSED]
```

## 3. 状态机（集中在 `services/state_machine.py`）
```mermaid
stateDiagram-v2
  [*] --> SUBMITTED
  SUBMITTED --> ARTICLE_PASSED: final < 阈值
  SUBMITTED --> ARTICLE_REJECTED: final >= 阈值
  SUBMITTED --> MANUAL_REVIEW: 超最大重提交/特殊
  ARTICLE_PASSED --> COMPLETED: 全部题目答案通过
  ARTICLE_PASSED --> MANUAL_REVIEW: 答案多次不过
  ARTICLE_REJECTED --> MANUAL_REVIEW: 转人工
  COMPLETED --> [*]
  MANUAL_REVIEW --> [*]
```
- 非法迁移返回 **409**，并说明当前状态与允许动作。
- 状态迁移不在路由层编写；三档路由是“复核路由”，不等同处分状态。

## 4. 三档复核路由（`services/routing.py`）
| 路由 | 含义 | 教师打扰 |
|---|---|---|
| `HIGH_CONFIDENCE_SUSPICIOUS` | 高置信可疑，进入教师快速复核 | 是（仅复核，不自动处分） |
| `NEEDS_MANUAL_REVIEW` | 需人工复核 | 是 |
| `INSUFFICIENT_EVIDENCE` | 证据不足，平台弃权 | 否 |
| `LOW_RISK_PASS` | 内部统计态低风险通过（非“确定非 AI”） | 否 |

- 阈值集中，优先级 **assignment > course > global**，落库 `threshold_snapshot`。
- Mock/降级**绝不**进入高置信；`char_count<200`、`degraded`、`low_confidence`、关键特征缺失、统计与 LLM 严重冲突且无第二信号 → 弃权。
- 输出：`route_tier / abstain / notify_teacher / confidence / auto_punish=false / reasons`。

## 5. 证据包结构（`services/evidence_pack.py`）
| 字段 | 说明 |
|---|---|
| route_tier / confidence / abstain | 路由与置信度、弃权 |
| abstain_reason_enc | 弃权原因（加密） |
| feature_attribution | 六维特征 `{key,raw,score,weight,contribution,explanation}` |
| paragraph_evidence | 每段字数/句数/`char_range`，附 LLM 段级 `ai_probability/reason` |
| suspicious_sentences | 脱敏引文哈希与长度 |
| quote_enc | 可疑句原文（AES-256-GCM，AAD=`evidence_packs:quote:记录ID`） |
| similar_sources | 脱敏来源别名、Jaccard/余弦、重合哈希与位置 |
| metadata_anomalies | 提交间隔/字数突变/编辑时长等异常 |
| limitations | “只作线索/不等于 AI/不构成结论”等 |
| engine_versions / threshold_snapshot | 可复现所需版本与阈值 |
| created_at | 快照时间 |

导出采用**既有字段**生成快照，不重新计算；申诉复用同一快照且不可变。

## 6. 过程留痕数据流
```mermaid
flowchart LR
  A[学生: 迭代稿/AI 日志/反思/讨论/笔记] --> B[POST /process/events, /ai-usage-logs, /process/artifacts]
  B --> C[(加密存储 payload_enc/prompt_enc/content_enc + sha256 元数据)]
  C --> D[GET /submissions/{id}/process: 脱敏时间线 + 摘要]
  D --> E{本人 / 任课教师 / 管理员}
```
- 过程留痕只作复核线索，**不单独提高 final_score**。
- 读取返回元数据与哈希，不回显正文；访问写审计。
- 写接口限流（提交类 20/min）；本人/管理员可写。

## 7. 关键技术决策与取舍
1. **字段级 AES-256-GCM + AAD**：`表名:字段名:记录ID` 防止跨表/跨记录复用密文；多版本密钥支持轮换。
2. **审计哈希链**：`SHA256(prev+actor+action+target+payload_sha256+timestamp)`，仅存载荷摘要，不存正文。
3. **Mock 降级**：`sha256(text)` 派生稳定伪概率，离线可复现，标记 `degraded/mock`；降级不得进入高置信。
4. **低置信口径**：按原第6条归入 `INSUFFICIENT_EVIDENCE`（弃权），中等分数段转 `NEEDS_MANUAL_REVIEW`。
5. **策略优先级**：assignment>course>global，阈值快照随检测落库，保证结论可复现。
6. **状态机集中**：避免路由层散落迁移逻辑，非法迁移 409。
7. **Redis 预留**：当前限流为内存实现，不引入新依赖；Compose 保留 redis 服务供后续扩展。
8. **前端安全**：可疑句只用文本插值（无 innerHTML）；401 自动 refresh 并重放一次。
9. **不夸大能力**：纯统计 + LLM 线索，limitations 随证据返回；不输出单一确定 AI 率。

## 8. 部署拓扑
`浏览器 → 主机 Nginx(443) → 127.0.0.1:8080(frontend:80) → /api 反代 backend:8000 → PostgreSQL/Redis`；数据库与 Redis 不暴露公网端口。配置全部来自 `deploy/.env`。