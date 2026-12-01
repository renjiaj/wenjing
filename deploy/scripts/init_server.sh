#!/usr/bin/env bash
# 华为云 ECS（Ubuntu 22.04）初始化脚本：幂等安装 Docker、配置 ufw、拉代码、生成 .env、启动 compose。
# 用法：
#   REPO_URL=<你的仓库地址> APP_DIR=/opt/wenjing bash deploy/scripts/init_server.sh
set -euo pipefail

REPO_URL="${REPO_URL:-}"
APP_DIR="${APP_DIR:-/opt/wenjing}"

if [ -z "$REPO_URL" ] && [ ! -d "$APP_DIR/.git" ]; then
  echo "请通过 REPO_URL 指定仓库地址，例如：REPO_URL=git@... bash init_server.sh" >&2
  exit 1
fi

# 1) 安装 Docker（已安装则跳过）
if ! command -v docker >/dev/null 2>&1; then
  echo ">>> 安装 Docker"
  apt-get update
  apt-get install -y ca-certificates curl gnupg git
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  ARCH="$(dpkg --print-architecture)"
  CODENAME="$(. /etc/os-release && echo "$VERSION_CODENAME")"
  echo "deb [arch=${ARCH} signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu ${CODENAME} stable" \
    > /etc/apt/sources.list.d/docker.list
  apt-get update
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
else
  echo ">>> Docker 已安装，跳过"
fi

systemctl enable --now docker || true

# 2) ufw：仅放行 22/80/443（幂等）
if command -v ufw >/dev/null 2>&1; then
  echo ">>> 配置 ufw"
  ufw allow 22/tcp || true
  ufw allow 80/tcp || true
  ufw allow 443/tcp || true
  ufw --force enable || true
  ufw status || true
fi

# 3) 拉取代码（幂等）
if [ ! -d "$APP_DIR/.git" ]; then
  echo ">>> 克隆代码到 $APP_DIR"
  mkdir -p "$(dirname "$APP_DIR")"
  git clone "$REPO_URL" "$APP_DIR"
else
  echo ">>> 更新代码"
  git -C "$APP_DIR" pull --ff-only || true
fi

cd "$APP_DIR/deploy"

# 4) 生成 .env 模板（仅当不存在，幂等）
if [ ! -f .env ]; then
  echo ">>> 生成 deploy/.env（请随后填写 CORS_ORIGINS / LLM_* 等）"
  cp .env.example .env
  JWT_SECRET="$(openssl rand -hex 32)"
  DB_PASSWORD="$(openssl rand -hex 16)"
  if command -v python3 >/dev/null 2>&1; then
    APP_MASTER_KEY="$(python3 -c 'import os,base64;print(base64.b64encode(os.urandom(32)).decode())')"
  else
    APP_MASTER_KEY="$(openssl rand -base64 32 | tr -d '\n')"
  fi
  sed -i "s|^JWT_SECRET=.*|JWT_SECRET=${JWT_SECRET}|" .env
  sed -i "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=${DB_PASSWORD}|" .env
  sed -i "s|^APP_MASTER_KEY=.*|APP_MASTER_KEY=${APP_MASTER_KEY}|" .env
  echo ">>> 已写入随机 JWT_SECRET / APP_MASTER_KEY / POSTGRES_PASSWORD；请修改 CORS_ORIGINS 与 LLM 配置。"
else
  echo ">>> deploy/.env 已存在，保留现有配置"
fi

# 5) 启动
echo ">>> docker compose up -d --build"
docker compose up -d --build
docker compose ps