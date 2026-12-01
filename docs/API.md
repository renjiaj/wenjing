# 文镜接口摘要（API）

> 统一前缀 `/api/v1`；统一响应 `{code, message, data}`；开发环境 OpenAPI：`GET /openapi.json`、`/docs`（生产关闭）。
> `code=0` 成功；非 0 为业务错误码。认证：`Authorization: Bearer <access_token>`。

## 错误码（节选）
| code | HTTP | 含义 |
|---|---|---|
| 0 | 200 | 成功 |
| 10001 | 400 | 请求错误 |
| 10002 | 422 | 参数校验失败 |
| 10004 | 404 | 资源不存在 |
| 10005 | 401 | 未认证 |
| 10006 | 403 | 无权限 |
| 11005 | 423 | 账号锁定（含剩余时间） |
| 11007 | 409 | 用户名已存在 |
| 11010 | 429 | 限流 |
| 12002 | 409 | 非法状态迁移 |

## 权限模型
- 角色：`student`（只读课程/作业，本人提交与过程）、`teacher`（本人课程/作业、复核）、`admin`（全局）。
- 对象级：学生仅本人 submission/answer/process/evidence 摘要；教师仅本人课程；管理员按授权。
- 列表/统计按角色过滤；证据导出与申诉快照需对象级权限。

## 接口分组

### 健康与可观测
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/healthz` | 公开 | `{status,version,llm_mode}` |
| GET | `/metrics` | admin | 请求数/检测数/耗时/LLM失败/降级/路由分布/弃权率/人工队列/复核耗时/证据导出 |

### 认证
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| POST | `/auth/register` | 公开 | 学生注册（用户名白名单、密码强度） |
| POST | `/auth/login` | 公开 | 登录；失败 5 次锁定 10 分钟（返回剩余时间）；/auth 限流 10/min |
| POST | `/auth/refresh` | 公开 | refresh 旋转（旧 jti 吊销） |
| POST | `/auth/logout` | 公开 | 吊销 refresh jti |
| GET | `/auth/me` | 登录 | 当前用户 |

### 课程 / 作业
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET/POST | `/courses` | 读:登录；写:teacher/admin | 课程 |
| GET/PUT/DELETE | `/courses/{id}` | 读:登录；写:owner/admin | 课程 |
| GET/POST | `/assignments` | 读:登录；写:teacher/admin | 作业 |
| GET/PUT/DELETE | `/assignments/{id}` | 读:登录；写:owner/admin | 作业 |
| GET | `/assignments/{id}/design-suggestions` | owner/admin | 设计建议（辅助建议，不自动改作业） |
| POST | `/assignments/{id}/templates` | owner/admin | 提交要求模板 Markdown |

### 提交与检测（含 evidence）
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| POST | `/submissions` | student/admin | multipart 上传→解析→检测→证据；超阈值 ARTICLE_REJECTED |
| POST | `/submissions/{id}/resubmit` | 本人/admin | version+1、prev_id；超 max_resubmit → MANUAL_REVIEW |
| GET | `/submissions` | 登录（按角色过滤） | 我的/本课程提交列表 |
| GET | `/submissions/{id}` | 本人/任课教师/管理员 | 聚合详情（含检测与证据摘要） |
| GET | `/submissions/{id}/trend` | 本人/教师/管理员 | 各版本 final_score |
| POST | `/submissions/{id}/questions/generate` | 本人/教师/管理员 | 文章通过后生成 3 单选+2 简答 |
| GET | `/submissions/{id}/evidence` | 本人（摘要）/教师/管理员（结构化） | 证据包；学生不含解密引文 |
| GET | `/submissions/{id}/evidence/export?format=json\|md` | 本人/教师/管理员 | 申诉材料快照（不重算、不可变） |
| GET | `/submissions/{id}/process` | 本人/教师/管理员 | 脱敏时间线 + 摘要 |

### 答题
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| POST | `/questions/{id}/answers` | 本人/admin | AI 率+切题度+重合度；不通过给原因；超次数转人工 |
| PUT | `/questions/{id}` | owner/admin | 教师编辑题干/参考答案 |

### 复核
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/reviews/queue?route_tier=&sort=` | teacher/admin | 三档筛选与排序 |
| POST | `/reviews` | owner/admin | 创建复核（固化证据快照） |
| POST | `/reviews/{id}/decide` | owner/admin | decision=CONFIRM\|EXCLUDE\|INTERVIEW\|ABSTAIN + comment（加密），写审计 |

### 过程留痕（process）
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| POST | `/process/events` | 本人/admin | 事件（UPLOAD/EDIT/SUBMIT/AI_QUERY/AI_RESPONSE/REFLECTION/DISCUSSION/NOTE） |
| POST | `/ai-usage-logs` | 本人/admin | AI 提问/回复/核验（加密） |
| POST | `/process/artifacts` | 本人/admin | 迭代稿/AI_LOG/REFLECTION/DISCUSSION/NOTE 工件（加密+sha256） |

### 申诉（appeals）
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| POST | `/appeals` | 本人/admin | 理由加密；证据快照固化 |
| GET | `/appeals/{id}/evidence` | 本人/教师/管理员 | 只读不可变快照 |

### 政策（policies）
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/admin/policies` | teacher/admin | 查看（教师仅本人课程/作业与全局） |
| PUT | `/admin/policies` | admin / 本人课程教师 | 作用域 GLOBAL/COURSE/ASSIGNMENT；优先级 assignment>course>global；写审计 |

### 可解释与统计
| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/admin/explainability/{submission_id}?format=json\|md` | admin | 结论/证据强度/局限/版本/阈值/弃权原因 |
| GET | `/admin/calibration` | admin | 阈值校准建议（只读，不自动改阈值） |
| GET | `/admin/audit/verify` | admin | 审计哈希链校验 |
| GET | `/admin/audit/logs` | admin | 审计日志列表 |
| GET | `/admin/users` / PUT `/admin/users/{id}/status` | admin | 用户管理 |
| GET | `/stats/overview` | teacher/admin | 通过率/平均分/打回分布（按角色过滤） |
| GET | `/stats/risk-trends` | teacher/admin | **risk-trends**：按课程/风险等级聚合，不暴露个体 |

## 调用示例
```bash
# 登录
curl -s -X POST http://127.0.0.1:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"ChangeMe123!"}'

# 指标（管理员）
curl -s http://127.0.0.1:8000/api/v1/metrics -H "Authorization: Bearer <token>"
```