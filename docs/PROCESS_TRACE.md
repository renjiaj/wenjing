# 过程留痕（PROCESS_TRACE）

> 过程留痕是可解释与治理的一环：加密存档、脱敏展示、只作复核线索，**不单独提高 final_score**。

## 1. 迭代稿（ITERATION）
- 提交版本：`submissions.version` 递增，`prev_id` 指向上一版；重提交超过 `max_resubmit` 转人工复核。
- 过程工件：`process_artifacts.artifact_type = ITERATION`，`content_enc` 加密、`sha256` 校验。
- 用途：呈现“初稿→修改稿”的演进，辅助教师理解写作过程。

## 2. AI 使用日志（AI_LOG）
- 接口：`POST /api/v1/ai-usage-logs`。
- 字段：`prompt_enc` / `response_enc` / `verification_enc`（均 AES-256-GCM）、`tool_name`、`occurred_at`。
- 用途：记录是否使用生成式 AI、如何采纳与核验；不直接作为处分依据。

## 3. 写作过程记录（process_events）
- 接口：`POST /api/v1/process/events`。
- 事件类型：`UPLOAD / EDIT / SUBMIT / AI_QUERY / AI_RESPONSE / REFLECTION / DISCUSSION / NOTE`。
- 存储：`payload_enc` 加密、`payload_sha256` 摘要、`client_meta` 元数据、`occurred_at`。
- 展示：`GET /submissions/{id}/process` 返回**脱敏时间线**（类型、时间、摘要哈希、client_meta），不回显正文。
- 限流：提交类 20 次/分；仅本人/管理员可写，本人/任课教师/管理员可读。

## 4. 小组讨论与阅读笔记存档
- 工件类型：`DISCUSSION` / `NOTE` / `REFLECTION`（`POST /process/artifacts`）。
- 支持上传文件名与内容（加密），`sha256` 校验；用于讨论记录、阅读笔记、反思说明的留痕。
- 读取同样走脱敏时间线与摘要；不返回明文工件内容（后续可按授权扩展）。

## 5. 数据流
```mermaid
flowchart LR
  A[学生端: 提交页/结果页/过程留痕页] --> B[POST /process/events \n /ai-usage-logs \n /process/artifacts]
  B --> C[(加密存储: payload/prompt/response/verification/content)]
  B --> D[audit_logs: 元数据+sha256]
  C --> E[GET /submissions/{id}/process: 脱敏时间线 + summary]
  E --> F{访问控制: 本人/任课教师/管理员}
```

## 6. 隐私与访问策略
- 加密：所有留痕内容经 AES-256-GCM，AAD=`表名:字段名:记录ID`（`process_events:payload`、`ai_usage_logs:prompt/response/verification`、`process_artifacts:content`）。
- 权限：学生仅本人；教师仅本人课程；管理员按授权；越权返回 403。
- 日志：应用日志不记录正文/答案/提示/回复；过程访问写审计（action=`process.view`）。
- 限流：写接口 20 次/分（内存计数，生产可换 Redis）。
- 保留/删除：作业结课后建议保留一学期；到期按课程批量删除密文与关联数据，审计保留哈希元数据；删除需审批并写审计。
- 备份：数据库备份为密文；必须单独安全备份 `APP_MASTER_KEY`，否则备份不可解密。

## 7. 边界
- 过程留痕只影响置信度、路由与证据解释，**不直接修改 final_score**。
- “提交间隔突变/版本字数突变/编辑时长异常”等元数据异常只作复核线索，不单独构成结论。
- 不把过程留痕作为惩罚依据；不替代师生沟通。