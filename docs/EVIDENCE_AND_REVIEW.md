# 证据包与复核（EVIDENCE_AND_REVIEW）

> 平台不自动裁决学术不端、不输出单一确定 AI 率作为事实、不替代师生沟通、不把检测结果直接用于惩罚。

## 1. 三档复核路由定义
| 路由 tier | 含义 | 是否打扰教师 | 说明 |
|---|---|---|---|
| `HIGH_CONFIDENCE_SUSPICIOUS` | 高置信可疑 | 是（快速复核队列） | 仅进入复核，**不得自动处分** |
| `NEEDS_MANUAL_REVIEW` | 需人工复核 | 是（人工队列） | 中等分数段等 |
| `INSUFFICIENT_EVIDENCE` | 证据不足，平台弃权 | 否 | 不输出确定结论 |
| `LOW_RISK_PASS` | 内部统计态低风险通过 | 否 | 非“确定非 AI” |

弃权条件（命中任一即 `INSUFFICIENT_EVIDENCE`）：`char_count<200`、`degraded=true`、`low_confidence=true`、关键特征缺失、统计与 LLM 严重冲突且无第二信号支持。Mock/降级**绝不**进入高置信。

阈值优先级：**assignment > course > global**；检测落库 `threshold_snapshot` 以保证可复现。

## 2. 证据包字段（`evidence_packs`）
| 字段 | 类型 | 说明 |
|---|---|---|
| submission_id / detection_id | str | 关联提交与检测 |
| route_tier / confidence / abstain | str/float/bool | 路由、置信度、弃权 |
| abstain_reason_enc | 密文 | 弃权原因（AES-256-GCM，AAD=`evidence_packs:abstain_reason:记录ID`） |
| feature_attribution | JSON | 六维特征明细 `{key,raw,score,weight,contribution,explanation}` |
| paragraph_evidence | JSON | 段落字数/句数/`char_range`，附 LLM 段级 `ai_probability/reason` |
| suspicious_sentences | JSON | 脱敏引文 `{hash,length}` |
| quote_enc | 密文 | 可疑句原文（AAD=`evidence_packs:quote:记录ID`），仅教师/管理员可见 |
| similar_sources | JSON | 脱敏来源别名、Jaccard/余弦、重合哈希与位置 |
| metadata_anomalies | JSON | 提交间隔/字数突变/编辑时长等异常 |
| limitations | JSON | “仅作线索/不等于 AI/不构成结论”等 |
| engine_versions / threshold_snapshot | JSON | stat/llm/fusion/routing/prompt 版本与阈值 |
| created_at | datetime | 证据生成时间 |

## 3. 片段级定位
- 段落：`paragraph_evidence.char_range=[start,end]`（全文索引），`char_count/sentence_count`。
- 可疑句：`suspicious_sentences` 仅哈希与长度；`suspicious_sentences_text`（教师/管理员）解密原文。
- 前端高亮**只用文本插值** `{{ }}`，禁止 `innerHTML`，避免 XSS。

## 4. 特征归因
六维（越高越像 AI）：句长变异系数(0.20)、段落长度变异系数(0.15)、模板连接词密度(0.25)、重复 5-gram 比率(0.15)、标点多样性熵(0.15)、词汇多样性(0.10)。
- `contribution = score × weight`，`stat_score = Σ contribution`。
- 每条附 `explanation`，供教师理解“为何给出该分”。

## 5. 置信度与弃权
- 置信度 `confidence` 由多信号一致性与特征冲突度综合，区间 0-1。
- `low_confidence`：统计与 LLM 分差 >35 或 `llm_prob<0.55`。
- 弃权时 `abstain=true`、`notify_teacher=false`，证据包随附 `abstain_reason`。
- 平台不把弃权解释为“没问题”，而是“证据不足以判断”。

## 6. 教师结论记录（reviews）
- 决策枚举：`CONFIRM` / `EXCLUDE` / `INTERVIEW` / `ABSTAIN`。
- 批注 `comment_enc` 加密；证据快照 `evidence_snapshot_enc` 固化；`status=DECIDED`。
- 每次创建与结论均写 `audit_logs`（哈希链，仅元数据+载荷摘要）。
- **教师结论不会自动修改阈值**；阈值调整需管理员在政策页二次确认并写审计。

## 7. 申诉快照（appeals）
- 学生提交理由（`reason_enc` 加密）；系统固化当前证据快照（`evidence_snapshot_enc`）。
- 快照读取自既有证据字段，**不重新计算**，标记 `snapshot_immutable=true`。
- 导出 `format=json|md`；需对象级权限（本人/任课教师/管理员）；导出写审计 `evidence.export`。

## 8. 导出与权限
- 学生：证据摘要（含脱敏线索），不含解密引文。
- 教师/管理员：结构化证据包 + 解密引文 + 弃权原因。
- 所有访问与导出写审计；日志不含正文，仅元数据与哈希。

## 9. 明确不做
- 不自动判定学术不端、不自动处分。
- 不输出单一确定 AI 率作为事实；不把百分比做成“判决”。
- 不替代师生沟通、不把检测结果直接用于惩罚。
- 不因“文采好/用词高级/逻辑清晰”提高分数；过程异常只作线索，不单独提高 `final_score`。