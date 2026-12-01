# 文镜部署指南（华为云 ECS + Docker Compose + Nginx + HTTPS）

> 安全约束：数据库/Redis 不暴露公网端口；仅 `127.0.0.1:8080` 对外经主机 Nginx 反代；密钥只来自 `deploy/.env`，镜像内不写死。

## 1. 购买 ECS 与安全组
1. 华为云购买 ECS：Ubuntu 22.04，建议 2C4G 起。
2. 安全组仅放行入方向 `22`、`80`、`443`；**不要**放行 5432/6379/8000/8080 到公网。
3. 绑定弹性公网 IP，记录公网 IP。

## 2. 初始化服务器（幂等）
```bash
ssh root@<ECS_IP>
REPO_URL=<你的仓库地址> APP_DIR=/opt/wenjing bash /opt/wenjing/deploy/scripts/init_server.sh
```
脚本会：安装 Docker 与 compose 插件、ufw 仅放行 22/80/443、拉取代码、首次生成 `deploy/.env`（随机 JWT/APP_MASTER_KEY/POSTGRES_PASSWORD）、`docker compose up -d --build`。

## 3. 配置 deploy/.env
```bash
cd /opt/wenjing/deploy
vi .env
```
必填/确认：
- `APP_ENV=prod`（关闭 /docs）
- `CORS_ORIGINS=https://your-domain.example`
- `LLM_MOCK=true`（无外网/Key 时离线降级）或真实 `LLM_BASE_URL/LLM_API_KEY/LLM_MODEL`
- `ADMIN_PASSWORD` 首次登录后及时修改
- `AI_THRESHOLD_DEFAULT`、`UPLOAD_MAX_MB`、`ROUTING_*` 按需
- `APP_MASTER_KEY` 务必单独保管（丢失将无法解密正文/证据）

重启：
```bash
docker compose up -d
docker compose ps
```

## 4. 验证（每步命令）
```bash
# 后端健康检查（容器内网）
docker compose exec -T backend python -c "import urllib.request;print(urllib.request.urlopen('http://127.0.0.1:8000/api/v1/healthz').read().decode())"
# 前端（仅本机回环端口）
curl -s http://127.0.0.1:8080/ | head
# 登录（演示管理员）
curl -s -X POST http://127.0.0.1:8080/api/v1/auth/login -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"<ADMIN_PASSWORD>"}'
```
预期：healthz 返回 `{"code":0,...,"status":"ok"}`；登录返回 access/refresh token。

完整闭环（登录后）：学生上传 → 检测 → 打回/通过 → 出题 → 答题 → 完成/人工复核（详见 README 与接口文档）。

## 5. 配置 HTTPS
1. 域名解析 A 记录到 ECS 公网 IP。
2. 安装证书：
```bash
apt-get install -y certbot
certbot certonly --standalone -d your-domain.example
```
3. 复制 `deploy/nginx/wenjing.conf` 到 `/etc/nginx/sites-available/wenjing.conf`，替换 `your-domain.example`，软链到 `sites-enabled`：
```bash
ln -sf /etc/nginx/sites-available/wenjing.conf /etc/nginx/sites-enabled/wenjing.conf
nginx -t && systemctl reload nginx
```
4. 验证：浏览器访问 `https://your-domain.example`，应 200 且 80 自动跳 443。

## 6. 备份与数据保留
- 备份：`bash deploy/scripts/backup.sh`，输出到 `deploy/backups/`，保留 7 天。
- crontab：`0 2 * * * /opt/wenjing/deploy/scripts/backup.sh >> /var/log/wenjing-backup.log 2>&1`
- **证据包、过程留痕、AI 日志、申诉快照、正文/答案均加密存储**：数据库备份里是密文，必须同时安全备份 `APP_MASTER_KEY`（或密钥管理系统），否则备份不可解密。
- 数据保留：作业结课后建议保留一个学期用于复核/申诉；到期按课程批量删除密文列与关联数据，审计可保留哈希与元数据。删除与导出均写审计。
- 密钥轮换：使用 `backend/scripts/rotate_key.py`（SQLite 开发库）；生产 PG 在维护窗口执行等价脚本，轮换后更新 `APP_MASTER_KEY/APP_KEY_VERSION`。

## 7. 常见报错
| 现象 | 排查 |
|---|---|
| 502 Bad Gateway | `docker compose ps` 看 backend 是否 healthy；`docker compose logs backend`；多为 `APP_MASTER_KEY` 缺失或迁移失败 |
| 401 Unauthorized | 令牌过期/未带 `Authorization: Bearer`；前端会自动 refresh 一次，失败跳登录 |
| 请求超时 | 检测/LLM 超时；检查 `LLM_BASE_URL` 与网络；`LLM_MOCK=true` 可离线降级 |
| 磁盘满 | `df -h`；清理 `deploy/backups/` 旧备份、`docker system prune -af`（谨慎）、日志轮转 |
| 上传 413 | 前端 nginx `client_max_body_size` 与主机 nginx 均需 ≥12m；后端上限 `UPLOAD_MAX_MB` |
| 迁移报 "already exists" | 若库由 create_all 建过，先 `alembic stamp head` 再升级（见 CODEARTS_LOG 环境修复） |

## 8. 常用运维
```bash
docker compose ps
docker compose logs -f backend frontend
docker compose restart backend
docker compose down            # 保留数据卷
docker compose up -d --build   # 更新镜像
```
数据卷：`pgdata`、`redisdata`（`docker volume ls` 查看）。

## 9. 合规提示
平台不自动裁决学术不端、不输出单一确定 AI 率作为事实、不替代师生沟通、不把检测结果直接用于惩罚；证据与复核结论仅作线索，需人工判断。