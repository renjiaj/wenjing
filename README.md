# 文镜 WenJing

面向高校作业的 **AI 写作合规检测与循环复核平台**（教育科技）。

> **合规底线（请务必阅读）**：本平台**不自动裁决学术不端**、**不输出单一确定的 AI 率作为事实**、
> **不替代师生沟通**、**不把检测结果直接用于惩罚**。所有分数仅为“复核参考线索”，高置信标记只进入复核流程。

## 核心功能
- 混合检测：统计特征 + LLM 分段判定 + 融合评分，`LLM_MOCK=true` 时离线降级并可复现。
- 三档复核路由：高置信可疑 / 需人工复核 / 证据不足弃权（另有内部低风险态，非“确定非 AI”）。
- 分层证据包：片段级定位、特征归因、可疑句（文本插值展示，无 innerHTML）、相似来源线索、限制说明、可导出申诉快照。
- 循环闭环：提交→打回→改稿重交→通过→自动出题→答题→答案检测→完成/转人工。
- 过程留痕：迭代稿、AI 使用日志、反思、讨论笔记，加密入库、脱敏时间线。
- 治理：政策阈值配置（assignment>course>global）、审计哈希链、可解释报告、校准建议（只读，不自动改阈值）。

## 架构图
```mermaid
flowchart LR
  B[浏览器 Vue3 + Element Plus + ECharts] --> N[前端 Nginx /api 反代]
  N --> A[FastAPI /api/v1]
  A --> DB[(PostgreSQL 15 / 开发 SQLite)]
  A --> R[(Redis 7, 预留)]
  A --> L[华为云 ModelArts DeepSeek\nOpenAI 兼容 /chat/completions]
  A --> S[统计特征 services]
  A --> E[证据包/路由/审计 services]
```

## 技术栈
- 前端：Vue 3 + TypeScript + Vite + Pinia + Vue Router + Element Plus + ECharts
- 后端：Python 3.11 + FastAPI + SQLAlchemy 2.0(async) + Pydantic v2 + Alembic
- 数据库：生产 PostgreSQL 15 / 开发 SQLite(aiosqlite)；Redis 7（预留）
- 模型：华为云 ModelArts Studio DeepSeek（OpenAI 兼容）
- 安全：AES-256-GCM 字段加密、argon2 口令、PyJWT、审计哈希链
- 部署：Docker Compose + Nginx + HTTPS（华为云 ECS Ubuntu 22.04）

## 快速开始（≤3 条命令）
```bash
# 1) 后端准备：依赖 + 本地 .env（随机密钥）+ 演示数据
cd backend && python -m pip install -r requirements.txt && python scripts/gen_dev_env.py && python scripts/seed_demo.py

# 2) 启动后端（新终端）
python -m uvicorn app.main:app --port 8000

# 3) 启动前端（再开一个终端）
cd frontend && npm install && npm run dev
```
打开 http://localhost:5173（开发）或 http://localhost:8080（容器化后）。

> 无外网/无 Key 时默认 `LLM_MOCK=true`（离线降级），界面会标注“降级检测，不得作为处分依据”。

## 部署指引
华为云 ECS + Docker Compose + HTTPS：见 [`docs/DEPLOY.md`](docs/DEPLOY.md)（含 `deploy/scripts/init_server.sh`、备份与常见报错）。

## 演示账号（seed 生成）
| 角色 | 用户名 | 密码 |
|---|---|---|
| 教师 | `teacher_demo` | `Teacher123!` |
| 学生 | `student_demo1` | `Student123!` |
| 学生 | `student_demo2` | `Student123!` |
| 管理员 | `admin` | `ChangeMe123!`（首次登录请修改） |

## 核心功能截图（占位路径）
- `docs/screenshots/result_evidence.png`：检测结果 + 证据包
- `docs/screenshots/answer.png`：理解题作答
- `docs/screenshots/teacher_review.png`：教师三档复核
- `docs/screenshots/class_stats.png`：班级统计
- `docs/screenshots/student_process.png`：学生过程留痕
- `docs/screenshots/admin_policy.png`：管理员政策配置

## 目录说明
```
backend/            FastAPI 后端（app/{api,core,db,models,schemas,services,prompts}、alembic、tests、scripts）
frontend/           Vue3 前端（src/{api,components,router,stores,views,styles}）
deploy/             docker-compose、Nginx、部署脚本、.env.example
docs/               架构/接口/演示/PPT/证据与留痕/部署/测试报告/阶段日志
scripts/           （仓库根）说明见 backend/scripts
```
- 阶段执行日志：`docs/CODEARTS_LOG.md`
- 架构：`docs/ARCHITECTURE.md`；接口：`docs/API.md`；演示：`docs/DEMO.md`
- 证据与复核：`docs/EVIDENCE_AND_REVIEW.md`；过程留痕：`docs/PROCESS_TRACE.md`
- PPT 大纲：`docs/PPT_OUTLINE.md`；测试报告：`docs/TEST_REPORT.md`；安全：`docs/SECURITY.md`

## 许可证
MIT，详见 [`LICENSE`](LICENSE)。