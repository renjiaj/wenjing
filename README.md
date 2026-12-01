# 文镜 WenJing

面向高校作业的 **AI 写作合规检测与循环复核平台**。

> 本平台不自动裁决学术不端，不输出单一"确定 AI 率"作为事实，不替代师生沟通，
> 也不将检测结果直接用于惩罚；高置信标记只进入复核流程，不构成处分依据。

## 技术栈

- 前端：Vue 3 + TypeScript + Vite + Pinia + Vue Router + Element Plus + ECharts
- 后端：Python 3.11 + FastAPI + SQLAlchemy 2.0(async) + Pydantic v2 + Alembic
- 数据库：生产 PostgreSQL 15 / 开发 SQLite(aiosqlite)
- 模型：华为云 ModelArts Studio DeepSeek（OpenAI 兼容 /chat/completions）
- 部署：Docker Compose + Nginx + HTTPS（华为云 ECS Ubuntu 22.04）

## 目录结构

```
backend/    后端服务（FastAPI）
frontend/   前端应用（Vite + Vue3）
deploy/     部署配置（Nginx / 脚本 / 环境变量示例）
docs/       文档与阶段执行日志
```

## 本地开发

后端：

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --port 8000
# 健康检查：curl http://127.0.0.1:8000/api/v1/healthz
```

前端：

```bash
cd frontend
npm install
npm run dev      # 开发服务器 http://localhost:5173
npm run build    # 生产构建
```

> 本项目支持 `LLM_MOCK=true` 离线降级模式：无外网、无密钥时也可跑通完整业务闭环，
> 界面会明确标注"降级检测"。

## 阶段进度

详见 `docs/CODEARTS_LOG.md`。

## 许可证

MIT License，详见 `LICENSE`。