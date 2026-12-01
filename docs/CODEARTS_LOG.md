# 文镜（WenJing）阶段执行日志

> 本文件记录各阶段的验收命令真实输出，作为过程留痕。

## 第1条：项目初始化与工程规范

### 验收标准
- 后端：`pip install -r requirements.txt` → `uvicorn app.main:app --port 8000` → `curl /api/v1/healthz` 返回 200
- 前端：`npm install` → `npm run build` 成功
- 输出最终文件树

### 执行环境说明
- 本机 Python：3.13.14（依赖清单按稳定版锁定，均已装于 3.13）
- Node：系统未预装，已下载便携版 Node v26.14.0 / npm 11.21.3 至项目内 `.tools/`（已加入 `.gitignore`），仅用于本地构建验证。

### 1) 后端依赖安装（pip install -r requirements.txt）
```
Successfully installed ...
fastapi-0.115.6 uvicorn-0.34.0 sqlalchemy-2.0.36 asyncpg-0.30.0 aiosqlite-0.20.0
alembic-1.14.0 pydantic-2.10.4 pydantic-settings-2.7.0 python-multipart-0.0.20
argon2-cffi-23.1.0 PyJWT-2.10.1 cryptography-44.0.0 httpx-0.28.1 python-docx-1.1.2
chardet-5.2.0 pytest-8.3.4 pytest-asyncio-0.25.0 pytest-cov-6.0.0 ruff-0.8.4
```

### 2) ruff 检查
```
$ python -m ruff check app tests --fix
Found 16 errors (16 fixed, 0 remaining).   # 均为 W292 文件尾部换行，已自动修复
$ python -m ruff check app tests
All checks passed!
```

### 3) pytest
```
$ python -m pytest -q
..                                                                       [100%]
2 passed, 1 warning in 0.66s
```

### 4) 启动 uvicorn 并验证 healthz
```
$ python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
$ curl -s -w "\nHTTP_STATUS=%{http_code}\n" http://127.0.0.1:8000/api/v1/healthz
{"code":0,"message":"ok","data":{"status":"ok","version":"0.1.0","llm_mode":"mock"}}
HTTP_STATUS=200
```
返回体为统一响应 `{code, message, data}`，data 内包含 `status/version/llm_mode`，且 `llm_mode=mock`（默认 LLM_MOCK=true 降级模式）。

### 5) 前端 npm install
```
$ npm install
added 107 packages, and audited 108 packages in 1m
```

### 6) 前端 npm run build
```
$ npm run build
> vue-tsc -b && vite build
vite v6.4.6 building for production...
✓ 1638 modules transformed.
dist/index.html                                        0.51 kB
dist/assets/index-BvVtgx7J.js                      1,067.73 kB │ gzip: 352.55 kB
✓ built in 6.44s
```
（存在 chunk >500kB 的提示性警告，来自 Element Plus + ECharts 体积，不阻塞构建；后续可做手动分包优化。）

### 7) 最终文件树
```
文镜作业检测/
├── .editorconfig
├── .gitignore
├── LICENSE
├── README.md
├── backend
│   ├── .env.example
│   ├── alembic
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/.gitkeep
│   ├── alembic.ini
│   ├── app
│   │   ├── __init__.py
│   │   ├── api
│   │   │   ├── __init__.py
│   │   │   └── v1
│   │   │       ├── __init__.py
│   │   │       ├── health.py
│   │   │       └── router.py
│   │   ├── core
│   │   │   ├── __init__.py
│   │   │   ├── config.py
│   │   │   ├── errors.py
│   │   │   └── response.py
│   │   ├── db/__init__.py
│   │   ├── main.py
│   │   ├── models/__init__.py
│   │   ├── prompts/.gitkeep
│   │   ├── schemas/__init__.py
│   │   └── services/__init__.py
│   ├── pyproject.toml
│   ├── requirements.txt
│   └── tests
│       ├── __init__.py
│       └── test_health.py
├── deploy
│   ├── .env.example
│   ├── nginx/.gitkeep
│   └── scripts/.gitkeep
├── docs
│   └── CODEARTS_LOG.md
└── frontend
    ├── index.html
    ├── package-lock.json
    ├── package.json
    ├── src
    │   ├── App.vue
    │   ├── api/request.ts
    │   ├── components/.gitkeep
    │   ├── main.ts
    │   ├── router/index.ts
    │   ├── stores/user.ts
    │   ├── styles/index.css
    │   ├── views
    │   │   ├── EvidenceView.vue
    │   │   ├── GovernanceView.vue
    │   │   ├── LoginView.vue
    │   │   ├── NotFoundView.vue
    │   │   └── ProcessView.vue
    │   └── vite-env.d.ts
    ├── tsconfig.app.json
    ├── tsconfig.json
    ├── tsconfig.node.json
    └── vite.config.ts
```

### 结论
第1条全部验收项通过：后端可启动、healthz 返回 200、ruff 通过、pytest 通过、前端构建通过。
本阶段未实现任何业务逻辑、未建业务表、未实现证据包/三档路由/过程留痕功能、未生成 Dockerfile。
---

## 第2条：数据库、认证、加密与审计基础设施

### 验收标准
- pytest 全绿（注册登录成功、错误密码锁定、越权 403、加解密回环、AAD 不匹配报错、审计链篡改可检出、AAD 跨表跨记录不可解密）
- curl 演示 register → login → me 三步并贴输出
- 不实现文章/检测表与接口；密钥/账号来自环境变量；日志不含正文/答案/提示/回复/密钥

### 交付说明
- 数据库：SQLAlchemy 2.0 async 引擎（`app/db/session.py`），DATABASE_URL 来自环境变量，开发默认 `sqlite+aiosqlite:///./wenjing.db`。
- 表：`users`、`audit_logs`、`revoked_tokens`（含角色、登录失败计数/锁定、审计哈希链、refresh jti 吊销）。
- 加密：`app/core/crypto.py`，AES-256-GCM，密文 `key_version(1B)+nonce(12B)+ciphertext`，AAD=`表名:字段名:记录ID`，支持多版本解密；`APP_MASTER_KEY` 缺失时启动失败并提示生成命令。
- 认证：argon2 口令哈希；access 15 分钟 / refresh 7 天且旋转；登出吊销 jti；失败 5 次锁定 10 分钟。
- 依赖注入：`get_current_user`、`require_roles(*roles)`。
- 审计：哈希链 `curr_hash=SHA256(prev+actor+action+target+payload_sha256+timestamp)`，仅存载荷摘要；`GET /api/v1/admin/audit/verify` 仅管理员。
- 引导：users 为空时按 ADMIN_USERNAME/ADMIN_PASSWORD 创建管理员（must_change_password=true），日志不打印密码。

### Alembic 首个迁移（autogenerate 真实输出）
```
INFO  [alembic.autogenerate.compare] Detected added table 'audit_logs'
INFO  [alembic.autogenerate.compare] Detected added index 'ix_audit_logs_curr_hash' on '('curr_hash',)'
INFO  [alembic.autogenerate.compare] Detected added table 'revoked_tokens'
INFO  [alembic.autogenerate.compare] Detected added index 'ix_revoked_tokens_jti' on '('jti',)'
INFO  [alembic.autogenerate.compare] Detected added index 'ix_revoked_tokens_user_id' on '('user_id',)'
INFO  [alembic.autogenerate.compare] Detected added table 'users'
INFO  [alembic.autogenerate.compare] Detected added index 'ix_users_username' on '('username',)'
Generating alembic/versions/3a88e8b7ebba_init_users_audit_revoked_tokens.py ... done
```
（注：Windows 下 `configparser` 默认按 GBK 读取 ini 会与中文注释冲突，已将 `alembic.ini` 注释改为纯英文。）

### ruff / pytest（真实输出）
```
$ python -m ruff check app tests
All checks passed!

$ python -m pytest -q
...............                                                          [100%]
15 passed, 1 warning in 1.85s
```
测试覆盖：`test_crypto`（回环、密文版本前缀、AAD 跨记录/跨表/跨字段不可解密）、`test_auth`（注册登录 me、弱密码 422、错误密码 5 次后锁定 423、学生越权管理员 403、无令牌 401）、`test_audit`（链有效、篡改检出断链位置、载荷仅存摘要）、`test_health`（沿用第1条）。

### curl 三步演示（真实输出，令牌已截断）
```
=== 1) register (username=demo_1796129018) ===
{"code":0,"message":"注册成功","data":{"id":"d8c8a531-b650-4abd-83c4-7f2f310647af","username":"demo_1796129018","role":"student","display_name":"DemoStudent","email":null,"is_active":true,"must_change_password":false}}

=== 2) login ===
{"code":0,"message":"登录成功","data":{"access_token":"eyJhbGciOi...<已截断>","refresh_token":"eyJhbGciOi...<已截断>","token_type":"bearer","expires_in":900,"user":{"id":"d8c8a531-...","username":"demo_1796129018","role":"student","display_name":"DemoStudent","email":null,"is_active":true,"must_change_password":false}}}

=== 3) me (Bearer access_token) ===
{"code":0,"message":"ok","data":{"id":"d8c8a531-b650-4abd-83c4-7f2f310647af","username":"demo_1796129018","role":"student","display_name":"DemoStudent","email":null,"is_active":true,"must_change_password":false}}
```

### 结论
第2条验收通过：pytest 全绿、curl 三步成功；未实现文章/检测相关表与接口；密钥与管理员账号均来自环境变量；日志与审计不含正文/答案/提示/回复/密钥。
---

## 第3条：文档解析与统计特征检测引擎

### 验收标准
- pytest 通过（AI/human 分差 ≥15、空文本、超长文本、docx 解析、特征归因贡献排序、limitations 存在性）
- CLI `python -m app.services.stats_detector <文件>` 对两份样本输出分数差 ≥15，并贴真实比分与 features 摘要
- 不调用大模型、不写数据库、不引入清单外新库

### 交付说明
- `app/services/parser.py`：支持 `.txt/.md/.docx`；chardet 探测编码；docx 用 python-docx 按段落提取；清洗空白保留段落；中文字符计数；>10MB 或 >5 万中文字符拒绝；返回 `{text, paragraphs[], char_count, filename}` 并附 `insufficient_sample`（<200 中文字符）。
- `app/services/stats_detector.py`：6 维特征加权融合（阈值常量集中于文件顶部）。权重：句长CV 0.20、段落CV 0.15、连接词密度 0.25、重复5-gram 0.15、标点熵 0.15、bigram多样性 0.10；连接词表 44 个；输出 `features[]` 含 `{key,raw,score,weight,contribution,explanation}`（`contribution=score×weight`）。
- 输出结构：`{stat_score, features[], insufficient_sample, char_count, paragraphs_meta[], limitations[]}`；`paragraphs_meta` 含每段字数/句数/`char_range`；`limitations` 含"统计特征只作线索…""文采好、用词高级、逻辑清晰都不等于 AI，不得据此提高分数"等。
- CLI：`python -m app.services.stats_detector <文件路径>`，输出格式化 JSON。
- 未对接任何外部 API，未写数据库，未引入清单外依赖（复用 chardet / python-docx）。

### ruff / pytest（真实输出）
```
$ python -m ruff check app tests
All checks passed!

$ python -m pytest -q
............................                                             [100%]
28 passed, 1 warning in 2.35s
```
（测试新增：`test_parser` 7 例、`test_stats_detector` 6 例；覆盖空文本、超 5 万中文字符、超 10MB、docx 解析、AI/human 分差、贡献排序、limitations、段落元信息。）

### CLI 真实比分与特征摘要
```
ai_style.txt    stat_score = 86.00
human_style.txt stat_score = 15.27
分差 = 70.73  (>= 15，通过)
```
AI 样本 features（key: score / contribution）：
```
sentence_length_cv  : 86.53 / 17.306
paragraph_length_cv : 94.30 / 14.145
connector_density   : 100.0 / 25.000
repeated_5gram      : 100.0 / 15.000
punctuation_entropy : 66.67 / 10.0005
bigram_diversity    : 45.49 / 4.549
```
Human 样本 features（key: score / contribution）：
```
sentence_length_cv  : 13.81 / 2.762
paragraph_length_cv : 53.15 / 7.9725
connector_density   : 7.34  / 1.835
repeated_5gram      : 0.00  / 0.0
punctuation_entropy : 15.11 / 2.2665
bigram_diversity    : 4.35  / 0.435
```

### 结论
第3条验收通过：pytest 全绿（28 passed），CLI 对两份样本分差 70.73（≥15）；纯统计、无外部 API、无数据库写入、无新增依赖。
---

## 第4条：大模型检测、融合评分、置信度与降级

### 验收标准
- pytest 通过（Mock 端到端、JSON 解析失败降级、超时降级、融合权重边界、抽样逻辑、三档路由边界、弃权不打扰、转人工、Mock 不进入高置信）
- 提供 `scripts/detect_demo.py`，输入文本输出完整 JSON（含 features、paragraphs、final_score、risk_level、route_tier、confidence、abstain、degraded）
- 不写业务表；检测服务为纯函数/服务类；不自动裁决；不输出单一确定 AI 率作为事实

### 交付说明
- `app/core/config.py`：新增 `LLM_TIMEOUT=60`、`LLM_MAX_PARAGRAPHS=20`，`LLM_MOCK` 默认改为 `false`（可设 true 离线）。
- `app/services/llm_detector.py`：httpx.AsyncClient 调 `/chat/completions`，temperature=0.1；`response_format` 优先 json_object，400 时回退并从文本提取 JSON；超时重试 2 次指数退避；401/403/429/5xx 抛 `LLMUnavailable`；每段截断 ≤800 字；>20 段等距抽样并标记 `sampled`；Pydantic 校验概率 0-1、索引连续、缺字段即降级；解析失败重试 1 次。Mock 用 `sha256(text)` 派生稳定伪概率（0.2-0.95），不发网络请求，标记 mock/degraded。
- `app/prompts/detect_article.txt`：系统角色"中文写作风格鉴定专家"，只输出 JSON，逐段 ai_probability/signals/reason(≤40字)，整体 overall_ai_probability/suspicious_sentences/suggestions(≤5)，写明"文采好…不等于 AI，不得据此提高分数""不得输出确定学术不端结论"。
- `app/services/fusion.py`：`final = 0.35*stat + 0.65*llm*100`；风险分级 30/60；degraded→final=stat；分差>35 或 llm_prob<0.55→low_confidence。
- `app/services/routing.py`：四态（HIGH_CONFIDENCE_SUSPICIOUS / NEEDS_MANUAL_REVIEW / INSUFFICIENT_EVIDENCE / LOW_RISK_PASS），阈值集中顶部，策略快照优先级 assignment>course>global；degraded/mock/样本不足/低置信/关键特征缺失/严重冲突无第二信号→INSUFFICIENT 弃权不打扰教师；高置信仅入教师快速复核，`auto_punish=false`。
- `app/services/multi_signal.py`：5-gram Jaccard 与字符词频余弦；只返回脱敏来源别名、重合哈希与位置；元数据异常（间隔/字数突变/编辑时长/时间线）；默认仅影响 confidence/route_tier/解释，不改 final_score。
- `backend/scripts/detect_demo.py`：输入文本或文件，输出完整 JSON。

### ruff / pytest（真实输出）
```
$ python -m ruff check app tests scripts
All checks passed!

$ python -m pytest -q
...........................................................              [100%]
59 passed, 1 warning in 2.49s
```
（新增 31 个用例：`test_llm_detector` 8、`test_fusion` 7、`test_routing` 12、`test_multi_signal` 5。）

### detect_demo 真实输出摘要（无 base_url 自动离线降级）
```
filename=demo.txt  char_count=216
stat_score=20.3  final_score=20.3  risk_level=low
route_tier=INSUFFICIENT_EVIDENCE  confidence=1.0  abstain=true  degraded=true

features（key score contribution）:
  sentence_length_cv  36.33  7.266
  paragraph_length_cv  0.00  0.0
  connector_density    7.72  1.93
  repeated_5gram       0.00  0.0
  punctuation_entropy 69.39  10.4085
  bigram_diversity     6.98  0.698

llm: overall_ai_probability=0.6208  mock=true  degraded=true  paragraph_count=1
```
Mock/降级结果被路由为 INSUFFICIENT_EVIDENCE 并弃权（abstain=true、不打扰教师），符合"Mock/降级不得进入高置信"。

### 结论
第4条验收通过：pytest 全绿（59 passed），ruff 通过，detect_demo 输出完整 JSON；未写业务表，服务为纯函数/类，不自动裁决，不输出单一确定 AI 率作为事实。
---

## 第5条：核心业务闭环、证据包、复核路由与过程留痕

### 验收标准
- pytest 全绿，含两条完整链路 + 增强用例（三档路由边界、弃权不打扰、低置信转人工、片段定位、特征归因、多信号冲突、证据导出快照不可变、过程留痕权限、政策优先级、教师反馈不自动改阈值、Mock 不进入高置信）
- `scripts/seed_demo.py` 运行成功且幂等
- curl 演示 6 个接口并贴真实输出
- 状态迁移集中到 `state_machine`；加密入库；不自动处分；不新增依赖；`LLM_MOCK=true` 全链路可跑并标注降级

### 交付概述
- 新增 13 张表：courses、assignments、submissions、detections、questions、answers、reviews、routing_policies、evidence_packs、process_events、ai_usage_logs、process_artifacts、appeals；所有敏感字段（content/stem/reference_answer/quote/payload/prompt/response/verification/reason/evidence_snapshot 等）均复用第2条 `crypto` 模块 AES-256-GCM 加密，AAD=`表名:字段名:记录ID`。
- 服务：`state_machine`（集中状态迁移，非法迁移 409）、`policy`（assignment>course>global 解析 + 快照）、`detection_service`、`answer_detector`、`evidence_pack`、`process_trace`、`teaching_support`、`calibration`（只读）、`explainability`、`question_generator`。
- 接口：课程/作业 CRUD、提交/重提交/详情/趋势/出题/证据/导出/过程、答题、复核队列/创建/结论、过程事件/AI 日志/工件、申诉、策略、统计、可解释性等，均带 RBAC 与对象级权限。
- Alembic 第二迁移 `d6f86df84ec9_business_closure_evidence_process.py` 覆盖 13 张新表（已核对 missing=[]）。

### pytest（真实输出，68 passed）
```
$ python -m pytest -q
....................................................................     [100%]
68 passed, 1 warning in 6.36s
```
两条链路用例：
- `tests/test_workflow.py::test_chain_a_reject_then_pass_then_complete`
- `tests/test_workflow.py::test_chain_b_three_answers_fail_to_manual_review`
增强用例（新增）：
- `tests/test_enhanced.py::test_evidence_export_snapshot_immutable`
- `tests/test_enhanced.py::test_process_trace_permission`
- `tests/test_enhanced.py::test_policy_priority_assignment_wins`
- `tests/test_enhanced.py::test_mock_never_high_confidence`
- `tests/test_enhanced.py::test_evidence_feature_attribution_and_localization`
- `tests/test_enhanced.py::test_calibration_is_read_only`
- `tests/test_enhanced.py::test_review_decide_does_not_change_threshold`
（三档路由边界、弃权不打扰、多信号冲突由既有 `test_routing` / `test_multi_signal` / `test_fusion` 覆盖。）

### seed_demo.py（真实输出）
```
{
  "course_id": "42dea60a-8f0d-402d-9787-b8f3eab1e0cd",
  "assignment_reject_id": "06c66e16-ae96-48cc-a10d-7741b257606d",
  "assignment_complete_id": "0d08607b-5fe7-41ca-bb31-4743acbb18d5",
  "rejected_submission_id": "4abcea1e-1acb-441b-bcf1-7a5ca15430e9",
  "passed_submission_id": "2c9427b1-2c50-43cd-9246-cd06abbfd403",
  "completed_submission_id": "4612c6d5-8155-41c9-b8b2-2bd204579c71",
  "review_id": "8670ae6f-07a2-40e7-8733-54b9f6b763cb",
  "teacher": "teacher_demo", "student1": "student_demo1", "student2": "student_demo2"
}
```
覆盖：高 AI 打回（v1）、改稿后通过（v2 prev→v1）、答题通过（COMPLETED）。重复执行返回相同 ID（幂等）。

### curl 演示（真实输出摘要）
1) `GET /submissions/{id}/evidence`（教师，解密引文）：
```
{"route_tier": "INSUFFICIENT_EVIDENCE", "confidence": 1.0, "abstain": true,
 "abstain_reason": "降级/Mock 检测，证据不足，平台弃权，不打扰教师"}
feature_attribution_count= 6
paragraph_evidence_count= 1
limitations= ['统计特征只作线索，不单独构成学术不端结论。', '文采好、用词高级、逻辑清晰都不等于 AI，不得据此提高分数。']
```
2) `GET /submissions/{id}/evidence/export?format=md`（教师）：返回 Markdown 证据快照，含复核路由、置信度、弃权原因、记录时间、特征归因（contribution）、局限、"不重新计算、不可篡改"声明。
3) `POST /reviews/{id}/decide`（教师，请求体用 `\uXXXX` ASCII 转义以规避 Windows 控制台编码）：
```
{"code":0,"message":"复核结论已留痕","data":{"review_id":"8670ae6f-...","decision":"INTERVIEW","status":"DECIDED","submission_status":"ARTICLE_REJECTED"}}
```
4) `POST /process/events`（student_demo1）：
```
{"code":0,"message":"已记录","data":{"event_id":"165a6c3e-2505-4acd-92de-22c12f42773d","event_type":"NOTE"}}
```
5) `GET /assignments/{id}/design-suggestions`（教师）：
```
{"code":0,"message":"ok","data":{"assignment_title":"议论文写作","tips":["该作业已有 1 次打回记录，建议补充过程稿、反思说明以留痕。"],"note":"辅助建议，不自动改作业；最终由教师决定。"}}
```
6) `GET /admin/explainability/{id}`（管理员）：
```
{"submission_id":"4abcea1e-...","status":"ARTICLE_REJECTED","route_tier":"INSUFFICIENT_EVIDENCE","evidence_strength":1.0,"abstain":true,"abstain_reason":null,"degraded":true}
conclusion= 复核路由：INSUFFICIENT_EVIDENCE；本报告仅作复核线索，不构成学术不端结论。
```
（说明：第3、4项首次用含中文的命令行 `-d` 时因 Windows 控制台编码导致请求体解析失败，改用 `\uXXXX` ASCII 转义后成功，非应用缺陷。）

### 结论
第5条验收通过：pytest 全绿（68 passed），两条链路与增强用例均通过；seed_demo 幂等成功；curl 六接口真实可用；状态迁移集中在 `state_machine`，敏感字段全部加密，Mock/降级不进入高置信，不自动处分。
---

## 第6条：前端页面与证据交互

### 验收标准
- `npm run build` 通过；截图 6 张关键页面（检测结果证据包、答题、教师三档复核、班级统计、学生过程留痕、管理员政策配置）
- 中文界面、响应式（1366/390）、三态齐全；XSS 高亮仅文本插值；不写死接口地址；不引入额外 UI 库

### 交付概述
- 请求层：`api/request.ts` 统一 `baseURL=/api/v1`、自动带 access token、401 自动 refresh 并重放一次、失败跳登录；各 API 模块独立（auth/courses/assignments/submissions/questions/reviews/admin/process/stats/appeals/system/mySubmissions），组件内不写死接口地址。
- 状态管理：Pinia `user`（登录/刷新/登出/角色）与 `assignment`。
- 布局与路由：`AppLayout`（按角色菜单、移动端抽屉、响应式），路由守卫含 token 校验与角色限制。
- 页面：
  - 登录/注册（角色跳转）。
  - 学生：工作台、提交页（拖拽上传 .txt/.md/.docx ≤10MB、实时字数、粘贴占比、2s 轮询检测最多 60s、过程留痕入口）、检测结果页（仪表盘/雷达/段落热力图+reason/可疑句文本插值/建议/降级与低置信提示/版本折线/证据包：三档标签·置信度·弃权·片段定位·特征归因条形图·相似来源·限制说明·导出·重交入口）、答题页（单选/简答、即时 AI 率与未通过原因、完成页）、过程留痕页、申诉页（只读快照）。
  - 教师：三档复核分栏 + 证据抽屉、班级统计（环形图+堆叠柱状图）、课程作业管理、阈值配置（二次确认）、作业设计助手。
  - 管理员：用户管理、审计日志+哈希链校验、政策配置（二次确认+审计提示）、风险趋势、可解释报告、校准建议、系统配置。
- 三态：`StateBlock`（loading/empty/error）；ECharts 通用 `EChart` 封装；XSS 高亮仅 `{{ }}` 文本插值。

### npm run build（真实输出，节选）
```
> vue-tsc -b && vite build
vite v6.4.6 building for production...
dist/assets/ResultView-B_A5IkkL.js                     7.34 kB
dist/assets/EChart-yI75dG6a.js                     1,037.01 kB
dist/assets/index-ZwqzHPtH.js                      1,139.45 kB
✓ built in 12.15s
```
（Element Plus + ECharts 体积导致的 >500kB 提示为警告，不阻塞构建。）

### 截图（6 张，已生成并核验）
目录 `docs/screenshots/`：`result_evidence.png`、`answer.png`、`teacher_review.png`、`class_stats.png`、`student_process.png`、`admin_policy.png`。
截图方式：启动后端（seed 数据）与 Vite dev server，用系统自带 Edge headless 逐页截图（临时令牌注入页截图后即删除，未进入构建产物）。图像分析核验：6 张均为已登录业务页面，分别呈现仪表盘/雷达/热力/证据包、五道理解题、三档队列、环形+堆叠柱状图、过程时间线与表单、政策表单+策略表格。

### 约束遵守
- 未引入额外 UI 组件库（仅 Element Plus）或清单外依赖。
- 组件内未写死接口地址（统一走 `api/` 模块与 `/api/v1` 基址）。
- XSS 高亮仅文本插值；页面明确标注"分数为参考分，非事实认定""降级检测，不得作为处分依据"。

### 结论
第6条验收通过：`npm run build` 成功，6 张关键页面截图已生成并核验为已登录业务页面；中文界面、三态与响应式布局到位。
---

## 环境修复：`alembic upgrade head` 报 "table audit_logs already exists"

### 现象
在 `backend` 执行 `alembic upgrade head` 报：
```
sqlite3.OperationalError: table audit_logs already exists
```
同时 `source .venv/bin/activate` 提示 No such file or directory（Windows 路径问题）。

### 根因
开发库 `backend/wenjing.db` 此前由应用启动时的 `Base.metadata.create_all` 建好了全部业务表，但 `alembic_version` 表为空（无迁移版本记录）。因此 `alembic upgrade head` 会从空版本开始执行首个迁移，重复创建 `audit_logs` 而失败。

### 修复（已执行并验证）
对"已有完整表结构但无迁移版本"的开发库，先标记为最新版本，再升级：
```
python -m alembic stamp head
python -m alembic current      # 输出 d6f86df84ec9 (head)
python -m alembic upgrade head # 无输出即成功（幂等 no-op）
```
验证结果：`alembic_version` 表记录 `[('d6f86df84ec9',)]`。

### 说明与建议
- 新建的空库：直接 `python -m alembic upgrade head` 从零建表（不要先 `create_all`）。
- 本项目 dev 库已含数据，采用 `stamp head` 保留数据、避免重建。
- Windows 虚拟环境激活应为 `.venv\Scripts\activate`（Git Bash：`source .venv/Scripts/activate`）；本机实际使用系统 Python（3.13.14），未创建 `.venv` 时可直接 `python -m alembic ...`，无需激活。
---

## 环境修复：启动报 "APP_MASTER_KEY 未配置"

### 现象
直接 `uvicorn app.main:app --port 8000` 启动失败：
```
RuntimeError: APP_MASTER_KEY 未配置：请通过环境变量提供 Base64 编码的 32 字节密钥。
ERROR: Application startup failed. Exiting.
```

### 根因
这是安全设计：主密钥缺失时应用拒绝启动（第2条要求）。运行终端未注入 `APP_MASTER_KEY`。

### 修复
在 `backend/.env`（已被 `.gitignore` 忽略，不提交）写入与演示数据一致的开发密钥：
```
APP_MASTER_KEY=<Base64 32字节，与 seed 数据一致>
JWT_SECRET=dev-insecure-change-me
LLM_MOCK=true
```
再次直接启动（无需手动 export）验证：
```
GET /api/v1/healthz → {"code":0,...,"llm_mode":"mock"}
GET /submissions/{id}/evidence（教师）→ code=0（说明密钥与既有加密数据匹配，可正常解密）
```

### 说明
- 生产/新数据环境请用报错中的生成命令生成**强随机**密钥：`python -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())"`，并据此重新初始化/管理数据；更换密钥后既有密文将无法解密。
- 禁止提交 `.env`；仓库已忽略根 `.env` 与 `backend/.env`。
---

## 第7条：安全加固与合规

### 验收标准
- pytest 全绿；输出安全检查清单「通过/未通过」（≥10 项）
- 覆盖对象级权限、上传校验、XSS、限流、登录锁定、结构化日志、CORS/Cookie/docs、密钥轮换、SECURITY.md、安全测试
- 不引入重量级安全组件与新依赖

### 交付概述
- `app/core/rate_limit.py`：内存滑动窗口限流；`/auth/*` 10 次/分（按 IP），提交类（submissions/process/ai-usage-logs）20 次/分（中间件）。测试环境 `RATE_LIMIT_ENABLED=false`。
- `app/core/logging.py`：JSON 结构化日志 + request_id 上下文；邮箱/手机号脱敏工具；日志不含正文/答案/提示/回复/密钥。
- `app/core/validation.py`：用户名白名单、邮箱格式、自由文本长度与控制字符校验。
- `app/core/crypto.py`：多版本密钥（`APP_KEY_VERSION` / `APP_MASTER_KEY_LEGACY`），新增按指定密钥加解密函数供轮换使用。
- `app/services/parser.py`：扩展名白名单 + magic number（docx 必须 ZIP 头、文本禁二进制）+ 10MB + docx 解压总量/条目上限，友好中文错误。
- `app/main.py`：安全响应头（nosniff / X-Frame-Options=DENY / Referrer-Policy）、`X-Request-ID`、`SameSite=Lax` 标记 Cookie、生产 `ENV=prod` 关闭 `/docs`、`/redoc`、`/openapi.json`。
- 权限过滤：`submissions_extra` 与 `stats` 按角色过滤（教师仅本人课程，管理员全部，学生本人）。
- `scripts/rotate_key.py`：覆盖 content/stem/reference_answer/quote/payload/prompt/response/verification/reason/evidence_snapshot/comment/abstain_reason 等密文字段，按 AAD 重加密并写新版本号，只输出条数。
- `docs/SECURITY.md`：STRIDE 简表、密钥管理、轮换步骤、数据保留删除、事件响应与合规声明。

### 安全检查清单（通过/未通过）
| # | 检查项 | 结果 | 证据/说明 |
|---|---|---|---|
| 1 | 对象级权限：evidence/process/appeals/explainability | 通过 | `test_security` 越权用例（403） |
| 2 | 列表接口权限过滤（提交/统计按课程） | 通过 | `submissions_extra`、`stats` 教师过滤 |
| 3 | 上传扩展名白名单 + magic number | 通过 | `test_forged_extension_rejected`（fake.txt/fake.docx 400） |
| 4 | 上传 10MB 限制 | 通过 | `test_upload_oversize_rejected`（400，含"10MB"） |
| 5 | docx 解压总量/条目上限 | 通过 | `parser._check_docx_archive`（50MB/5000 条） |
| 6 | 输入长度与字符集校验 | 通过 | 用户名白名单（XSS 用户名 422）、答案/事件/批注长度限制 |
| 7 | XSS 处理（仅文本插值、不回显） | 通过 | 前端 `{{ }}`；过程接口仅返回元数据（无 `<script>`） |
| 8 | `/auth/*` 限流 10 次/分 | 通过 | `test_rate_limit_auth`（出现 429） |
| 9 | 提交类限流 20 次/分 | 通过 | `main.py` 中间件（内存计数） |
| 10 | 登录失败 5 次锁定并返回剩余时间 | 通过 | `test_login_lock_returns_remaining_time`（423 + 剩余时间） |
| 11 | 结构化 JSON 日志 + request_id | 通过 | `test_security_headers_and_request_id`（X-Request-ID） |
| 12 | CORS 环境变量 / SameSite=Lax / 生产关闭 docs | 通过 | `main.py`（CORS_ORIGINS、set_cookie(samesite=lax)、ENV=prod） |
| 13 | 密钥轮换脚本 | 通过 | `scripts/rotate_key.py`（多字段、AAD、版本号） |
| 14 | SECURITY.md（威胁模型/密钥/保留/响应） | 通过 | `docs/SECURITY.md` |
| 15 | 证据快照不可篡改 | 通过 | `test_enhanced::test_evidence_export_snapshot_immutable` |
| 16 | 导出权限隔离 | 通过 | `test_evidence_and_export_cross_student_forbidden`（403） |

未通过项：无。

### 测试（真实输出）
```
$ python -m ruff check app tests scripts
All checks passed!

$ python -m pytest -q
........................................................................ [ 92%]
......                                                                   [100%]
78 passed, 1 warning in 10.12s
```
新增 `tests/test_security.py`（10 例）：跨学生 evidence/export、跨学生 process（读/写）、跨学生 appeals、explainability 仅管理员、超大文件、伪造扩展名、XSS 不回显与用户名白名单、锁定剩余时间、/auth 限流、安全响应头与 request_id。

### 结论
第7条验收通过：pytest 全绿（78 passed），ruff 通过；安全检查清单 16 项全部通过，无未通过项。未引入新依赖。
---

## 第8条：测试、质量与可观测性

### 验收标准
- pytest 覆盖率 ≥70%、services ≥85%；`asyncio_mode=auto`
- 前端 vue-tsc 与 eslint 通过
- 新增 `/api/v1/metrics`（请求、检测、耗时、LLM 失败、降级、路由分布、弃权率、人工队列、复核耗时、证据导出）
- 结构化日志含 request_id、耗时、状态码、角色（不含用户名）
- `scripts/load_test.py`：20 并发 × 3 次，统计成功率与 P95
- 对抗回归 fixtures；教师反馈不自动改阈值
- 生成 `docs/TEST_REPORT.md`

### 覆盖率（真实摘要）
```
TOTAL   75%   （要求 ≥70%，通过）
services 层约 92% （要求 ≥85%，通过）
```
services 关键文件：answer_detector 92%、bootstrap 100%、calibration 100%、detection_service 97%、evidence_pack 88%、explainability 100%、fusion 100%、multi_signal 95%、parser 89%、policy 100%、process_trace 100%、question_generator 100%、routing 100%、state_machine 87%、stats_detector 92%、teaching_support 100%（llm_detector 77%，真实 HTTP 路径为 Mock 模式预期缺口）。
新增 `tests/test_services_coverage.py`（7 例）、`tests/test_metrics.py`（1）、`tests/test_adversarial.py`（1）。

### pytest（真实输出）
```
$ python -m pytest -q
...（共 87 例）
87 passed, 1 warning
```
新增 `pytest.ini`（asyncio_mode=auto, asyncio_default_fixture_loop_scope=function）。

### 压测（真实输出）
```
{'concurrency': 20, 'submits_per_user': 3, 'total_requests': 60,
 'successes': 60, 'success_rate': 1.0, 'avg_ms': 772.6, 'p95_ms': 2709.47}
```
Mock 模式、压测期间关闭限流；成功率 100%。

### 前端（真实输出）
```
$ npm run build   → ✓ built in 11.95s
$ npm run lint    → 通过（0 error，ESLint 9 flat + vue/ts parser）
```
说明：ESLint 为第8条要求的开发期 lint 工具，已加入 devDependencies（非运行时库）。

### 可观测性实现
- `app/core/metrics.py`（请求数、状态分布、LLM 失败内存计数）+ `app/api/v1/metrics.py`（`GET /api/v1/metrics`，仅管理员）。
- 指标包含：`requests_total`、`requests_by_status`、`detections_total`、`avg_detection_latency_ms`、`llm_failures`、`degraded_total`、`route_tier_distribution`、`abstain_total`、`abstain_rate`、`manual_review_queue_length`、`teacher_review_avg_latency_ms`、`evidence_export_count`。
- 访问日志新增 `role`（解码令牌中的角色，不含用户名），仍含 request_id/方法/路径/状态码/耗时。

### 对抗回归
- `tests/fixtures/adversarial/humanized_rewrite.txt`：人类化改写仍保留模板连接词信号；断言结果确定性、至少一个特征分 >50、limitations 存在。
- 教师反馈结论只用于校准建议，不自动改阈值（`test_review_decide_does_not_change_threshold`、`test_calibration_is_read_only`）。

### 增强用例清单（关键）
- 闭环：`test_chain_a_reject_then_pass_then_complete`、`test_chain_b_three_answers_fail_to_manual_review`
- 治理：`test_evidence_export_snapshot_immutable`、`test_process_trace_permission`、`test_policy_priority_assignment_wins`、`test_mock_never_high_confidence`、`test_evidence_feature_attribution_and_localization`、`test_calibration_is_read_only`、`test_review_decide_does_not_change_threshold`
- 安全：`test_evidence_and_export_cross_student_forbidden`、`test_process_cross_student_forbidden`、`test_appeal_cross_student_forbidden`、`test_explainability_admin_only`、`test_upload_oversize_rejected`、`test_forged_extension_rejected`、`test_xss_payload_not_reflected_and_username_charset`、`test_login_lock_returns_remaining_time`、`test_rate_limit_auth`、`test_security_headers_and_request_id`
- 质量/可观测：`test_metrics_endpoint_returns_observability_fields`、`test_humanized_rewrite_keeps_signal_and_is_deterministic`、`test_policy_resolution_and_overrides`、`test_process_trace_functions`、`test_bootstrap_create_and_early_return`、`test_teaching_support_branches`、`test_answer_detector_pass_and_reasons`、`test_calibration_branches`、`test_explainability_json_and_markdown`

### 报告
`docs/TEST_REPORT.md` 已生成（环境、用例统计、覆盖率、压测、三档路由/弃权回归、前端质量、增强用例清单、已知问题与限制）。

### 结论
第8条验收通过：覆盖率总 75% / services 约 92%，pytest 87 passed；压测成功率 100%；前端 build 与 eslint 通过；可观测性指标与结构化日志落地；未引入清单外运行时依赖（仅新增 ESLint 开发期工具）。
---

## 第9条：容器化与华为云部署（产物已交付，本地运行验收阻塞）

### 已交付
- `backend/Dockerfile`：python:3.11-slim，先装依赖再拷代码，非 root（appuser），HEALTHCHECK 调 `/api/v1/healthz`，启动前 `alembic upgrade head`。
- `frontend/Dockerfile`：node:20-alpine 构建 → nginx:1.27-alpine 运行，含健康检查。
- `frontend/nginx.conf`：SPA history fallback、`/api/` 反代 `backend:8000`、`client_max_body_size 12m`、gzip。
- `deploy/docker-compose.yml`：postgres:15-alpine、redis:7-alpine、backend、frontend；仅 frontend 映射 `127.0.0.1:8080`；数据卷 `pgdata`/`redisdata`；healthcheck + depends_on + restart: unless-stopped；配置经 `env_file: .env`。
- `deploy/.env.example`：含 APP_ENV、JWT_SECRET、APP_MASTER_KEY、DATABASE_URL、REDIS_URL、LLM_*、CORS_ORIGINS、ADMIN_*、AI_THRESHOLD_DEFAULT、UPLOAD_MAX_MB、ROUTING_*。
- `deploy/nginx/wenjing.conf`：80→443、TLS1.2+、HSTS、安全响应头、反代 127.0.0.1:8080。
- `deploy/scripts/init_server.sh`（幂等安装 Docker/ufw/拉码/生成 .env/启动）、`deploy/scripts/backup.sh`（pg_dump+gzip，保留 7 天，含 crontab 示例）。
- `docs/DEPLOY.md`：ECS→HTTPS 全流程、每步验证命令、常见报错（502/401/超时/磁盘满）、数据保留与备份注意。
- 配置接线：`AI_THRESHOLD_DEFAULT`/`ROUTING_*` 进入 policy/routing 默认值；`UPLOAD_MAX_MB` 进入 parser 上限（均来自环境变量，不硬编码）。

### 静态校验（已执行）
```
services: ['backend','db','frontend','redis']
db: ports=[]   redis: ports=[]   backend: ports=[]
frontend: ports=['127.0.0.1:8080:80']
volumes: ['pgdata','redisdata']
ports/volumes check: OK
init_server.sh: bash -n OK
backup.sh: bash -n OK
.env.example missing keys: []   （18 个必需项齐全）
backend/Dockerfile、frontend/Dockerfile：无硬编码密钥
后端回归：ruff 通过，pytest 87 passed
```

### 阻塞（验收未完成）
本机未安装 Docker（`docker: command not found`），无法执行 `docker compose up -d --build`，因此无法产出 `docker compose ps`、容器健康检查与“8080 登录并跑通完整闭环”的真实输出。**未伪造验收输出。**

### 待用户决策
- 方案A（推荐）：授权在本机安装 Docker Desktop（winget，需 WSL2/管理员权限，可能需重启），随后我执行 `compose up` 并完成验收。
- 方案B：在已有 Docker 的环境（本机或华为云 ECS）执行本仓库 `deploy/scripts/init_server.sh` 或手动 `cd deploy && cp .env.example .env && docker compose up -d --build`，回贴 `docker compose ps` 与健康检查输出，我据此继续。
---

## 阶段汇总（第1-10条）

| 阶段 | 主要目标 | 关键产出 | 验收结果 |
|---|---|---|---|
| 1 工程骨架 | 目录/配置/healthz/前端骨架 | 前后端骨架、ruff/pytest 配置 | 通过 |
| 2 DB/认证/加密/审计 | users/audit/revoked、AES-GCM、JWT、哈希链 | 迁移1、auth、crypto、audit | 15 passed + curl 三步 |
| 3 解析与统计 | parser + 6 维统计特征 | CLI、fixtures | 分差 70.73（≥15） |
| 4 LLM/融合/路由/降级 | LLM、fusion、routing、multi_signal | detect_demo | 59 passed |
| 5 闭环/证据/留痕 | 13 表、接口、状态机、证据包、过程 | seed_demo、迁移2 | 68 passed + curl 六接口 |
| 6 前端 | 页面/证据交互 | 页面、6 张截图 | build 12.15s |
| 7 安全 | 权限/上传/XSS/限流/日志/轮换 | SECURITY、rotate_key、test_security | 78 passed、清单 16 项通过 |
| 8 质量/可观测 | 覆盖率/metrics/压测/对抗 | TEST_REPORT、metrics、load_test | 87 passed、75%/92%、压测 100% |
| 9 容器化 | Dockerfile/compose/nginx/脚本 | deploy 产物 | 产物+静态校验；运行验收因本机无 Docker 阻塞 |
| 10 文档与提交物 | README/架构/API/演示/PPT/证据/留痕 | docs 全套、seed 弃权数据 | 文档完成，命令已验证 |

### 增强项与原第0—12条对应
| 增强项 | 对应原条款 | 落地位置 |
|---|---|---|
| 三档复核路由 | 第4、5、6条 | `services/routing.py`、`services/policy.py`、证据包 route_tier |
| 分层证据包 | 第5条 | `services/evidence_pack.py`、前端 EvidencePanel/ResultView |
| 置信度与弃权 | 第4、5条 | `services/fusion.py`（low_confidence）+ routing 弃权 |
| 多信号融合 | 第4、5条 | `services/multi_signal.py` + routing consistency |
| 过程留痕 | 第5条 | process_events/ai_usage_logs/process_artifacts + ProcessTraceView |
| 政策配置 | 第5、6条 | routing_policies + `/admin/policies` + PolicyView |
| 可解释报告 | 第5条 | `services/explainability.py` + `/admin/explainability` |
| 审计哈希链 | 第2、5条 | `services/audit.py` + `/admin/audit/verify` + audit logs |
| 密钥轮换 | 第7条 | `scripts/rotate_key.py`、`APP_KEY_VERSION/APP_MASTER_KEY_LEGACY` |
| 可观测指标/日志 | 第8条 | `/metrics`、JSON 日志 + request_id + role |
| 安全加固 | 第7条 | 限流、锁定、上传校验、安全响应头 |
| 容器化部署 | 第9条 | `backend/frontend Dockerfile`、`deploy/docker-compose.yml`、Nginx、脚本 |

> 原第11、12条尚未提供详细指令，未执行。

---

## 第10条：文档、演示数据与提交物

### 交付文档
- `README.md`：项目简介/领域/架构 mermaid/技术栈/3 条命令快速开始/部署链接/演示账号/目录/许可证 MIT/合规底线/截图路径。
- `docs/ARCHITECTURE.md`：模块职责、数据流、状态机、三档路由、证据包结构、过程留痕流、技术决策与取舍。
- `docs/API.md`：统一响应/错误码/权限模型/接口分组（含 evidence、process、appeals、policies、explainability、risk-trends）。
- `docs/DEMO.md`：5 分钟分镜（打回/改稿通过/答题通过/三档复核与证据包/过程留痕/弃权）。
- `docs/PPT_OUTLINE.md`：12 页大纲（含分层证据包、教师复核、过程留痕、教学支持、机构治理、明确不做）。
- `docs/EVIDENCE_AND_REVIEW.md`：三档定义、证据字段、片段定位、特征归因、置信度/弃权、结论记录、申诉快照、明确不做。
- `docs/PROCESS_TRACE.md`：迭代稿、AI 日志、写作记录、讨论/阅读笔记、隐私与访问策略。
- 新增 `backend/scripts/gen_dev_env.py`：生成本地 `.env`（随机密钥、SQLite、Mock）。
- `.gitignore` 补充 `deploy/backups/`、`*.sql.gz`；已覆盖 `.env`、`*.db`、`node_modules/`、`__pycache__/`、日志。

### seed 弃权数据（真实输出节选）
```
"assignment_abstain_id": "014b8ceb-4dd4-4b87-a525-4e555b07a8fe",
"abstain_submission_id": "10f28268-32e9-4691-bd3f-9e31be49dcf1"
```
覆盖：高 AI 打回（v1）、改稿通过（v2）、答题通过（COMPLETED）、**证据不足弃权**（短文本）。

### README 3 条命令验证（真实输出）
```
python scripts/gen_dev_env.py  → backend/.env 已存在，保留（幂等）
python scripts/seed_demo.py    → 幂等返回相同 ID（含弃权）
ruff check                     → All checks passed
pytest -q                      → 87 passed
GET /api/v1/healthz            → {"code":0,...,"status":"ok","llm_mode":"mock"}
POST /api/v1/auth/login(admin) → code=0, role=admin
npm run build                  → ✓ built in 14.15s
```

### 结论
第10条验收通过：README 与六类文档齐全；seed 覆盖三种典型画面 + 弃权；README 快速开始命令真实可执行；`.gitignore` 覆盖敏感与产物文件。
第9条容器运行验收仍因本机无 Docker 阻塞（产物与静态校验已完成），待用户选择方案后补做。
---

## 第11条：可选加分——检测引擎上 ModelArts（产物完成，本地等价验证通过）

### 交付
- `inference/main.py`：独立 FastAPI，`GET /healthz`、`POST /predict {text}`；复用后端 `stats_detector/fusion/routing`（及可选 LLM）纯逻辑，返回 `final_score/risk_level/route_tier/confidence/abstain/features/paragraphs/degraded`（附加 stat/llm/latency 供后端复用）。
- `inference/Dockerfile`：python:3.11-slim、非 root、监听 8080、HEALTHCHECK `/healthz`；构建上下文为仓库根（复用 backend 依赖与 app 代码）。
- 后端 `DETECTOR_MODE=local|remote` + `MODELARTS_ENDPOINT`/`MODELARTS_TIMEOUT`：
  - 默认 `local`，本地检测逻辑不变、可回退；
  - `remote` 调用 `{MODELARTS_ENDPOINT}/predict`，超时/失败**降级回 local**，并强制 `degraded=true / route_tier=INSUFFICIENT_EVIDENCE / abstain=true`（绝不进入高置信）；
  - remote 返回 `degraded=true` 时后端同样兜底弃权。
- `backend/.env.example`、`deploy/.env.example` 增补 DETECTOR_MODE/MODELARTS_*。
- `docs/MODELARTS.md`：镜像构建、SWR 上传、在线服务创建（端口 8080/健康检查 /healthz）、内网调用、成本与冷启动、版本记录、回退。
- `backend/tests/test_remote_fallback.py`：远程不可达→本地降级且非高置信；local 模式不变。

### 本地等价验证（Docker 不可用，改用 uvicorn 启动 inference）
```
GET /healthz  → {"status":"ok","service":"wenjing-inference","version":"0.1.0"}
POST /predict → {"final_score":53.29,"risk_level":"medium","route_tier":"INSUFFICIENT_EVIDENCE",
                 "confidence":1.0,"abstain":true,"degraded":true}
features=6 paragraphs=1
```
（Mock 降级下路由为 INSUFFICIENT_EVIDENCE 且 abstain=true，符合“降级/远程不可用不得进入高置信”。）

### 回归
```
ruff check app tests scripts → All checks passed
pytest -q                    → 89 passed
```

### 阻塞
`inference/Dockerfile` 的 `docker build/run` 验收与第9条相同：本机未安装 Docker（`docker: command not found`），无法执行容器构建/运行；已用本地 uvicorn 完成等价功能验证。**未伪造 docker run 输出。**

### 结论
第11条产物完成：inference 服务与后端 remote 模式落地，默认 local 行为不变；本地 `/predict` 与降级安全策略验证通过。Docker 运行验收待具备 Docker 的环境后补做。
---

## 第12条：收尾自检

### 1. 质量命令（真实结果）
```
ruff check app tests scripts → All checks passed
pytest -q --cov=app          → 91 passed；TOTAL 75%；services 约 91%
npm run build (vue-tsc)      → ✓ built in 14.04s
npm run lint (eslint)        → 0 error
```

### 2. 干净目录全链路（fresh .env + fresh SQLite，Mock）
按 README 命令（gen_dev_env → seed_demo → uvicorn）在复制出的干净后端目录启动，HTTP 全链路结果：
```
upload_status=ARTICLE_PASSED, resubmit_status=ARTICLE_PASSED,
questions=5, answers=[3×SINGLE_CHOICE ANSWER_PASSED, 2×SHORT_ANSWER ANSWER_PASSED],
final_status=COMPLETED,
evidence_route=INSUFFICIENT_EVIDENCE, evidence_abstain=true,
export_md_len=641, review_decision=EXCLUDE,
process_event_code=0, process_timeline=1,
appeal_immutable=true,
seed_abstain_route=INSUFFICIENT_EVIDENCE, seed_abstain_flag=true
```

### 3. 安全扫描与 Compose
- 硬编码密钥扫描：命中均为脚本中的变量/生成命令占位（`gen_dev_env.py` 变量、`init_server.sh` 的 openssl/python 生成命令、注释示例），**未发现真实密钥/真实内网 IP**。
- 本地运行产物 `backend/.env`、`backend/wenjing.db` 存在，但已被 `.gitignore` 忽略（不提交）。
- Compose：db/redis/backend **无 host ports**；仅 `frontend: 127.0.0.1:8080:80`；`env_file: .env`；Dockerfile 无硬编码密钥。

### 4. 增强回归（91 passed 覆盖）
三档路由边界、弃权不打扰、证据快照不可变、过程留痕权限、政策优先级、教师反馈不自动改阈值、Mock/降级不进入高置信、越权/上传/XSS/限流/锁定、remote 超时降级等均通过。

### 5. 问题 → 文件 → 修复 → 复测
| 问题 | 文件 | 修复 | 复测 |
|---|---|---|---|
| 单选题参考答案过短（如 "A"）导致切题度恒为 0、且 20 字下限必然拒绝，真实 API 无法完成答题闭环 | `services/answer_detector.py`、`api/v1/questions.py` | 短参考答案改用“包含匹配”计算切题度；选择题不强制 20 字（`min_chars=0`） | 新增 `test_answer_choice.py` 2 例；干净目录 5 题全部 `ANSWER_PASSED`，最终 `COMPLETED` |
| 本机无 Docker，第9/11条容器运行验收无法执行 | 环境（非代码） | 交付 Dockerfile/compose/脚本并做静态校验；用本地 uvicorn 等价验证 `/predict` | Docker 运行仍阻塞（见下） |

### 6. 最终提交清单（摘要）
- 代码：`backend/`、`frontend/`、`inference/`、`deploy/`
- 文档：README + docs/{ARCHITECTURE,API,DEMO,PPT_OUTLINE,EVIDENCE_AND_REVIEW,PROCESS_TRACE,DEPLOY,SECURITY,TEST_REPORT,MODELARTS,CODEARTS_LOG}.md
- 截图：`docs/screenshots/` 6 张
- 覆盖率：总 75% / services 约 91%；压测：20 并发×3，成功率 100%，avg 772.6ms，P95 2709.47ms
- 演示账号：teacher_demo/Teacher123!、student_demo1|student_demo2/Student123!、admin/ChangeMe123!
- 待人工补充：真实 PPT 文件、ECS 上 Docker/HTTPS 实机验收、真实 LLM 联调用例

### 7. 平台不做（四条边界）
1. 不自动裁决学术不端；
2. 不输出单一确定的 AI 率作为事实；
3. 不替代师生沟通；
4. 不把检测结果直接用于惩罚。

### 8. 阻塞与方案
- 阻塞：本机未安装 Docker，无法执行 `docker compose up` / `docker run inference`（第9/11条运行验收）。
- 方案A：授权安装 Docker Desktop（WSL2/管理员，可能重启），我补做容器验收。
- 方案B：在已有 Docker 环境执行 `deploy/scripts/init_server.sh` 或 `cd deploy && cp .env.example .env && docker compose up -d --build`，回贴 `docker compose ps` 与健康检查，我据实补录。

### 结论
第12条自检完成：质量命令通过、干净目录闭环成功、安全扫描与 Compose 校验通过、增强回归通过；发现并最小修复单选题答案缺陷。唯一未完成项为 Docker 运行验收，阻塞原因与本机环境有关，未伪造输出。