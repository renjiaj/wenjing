#!/usr/bin/env bash
# 数据库备份：pg_dump + gzip，保留 7 天。
# 用法：bash deploy/scripts/backup.sh
# crontab 示例（每天 02:00）：
#   0 2 * * * /opt/wenjing/deploy/scripts/backup.sh >> /var/log/wenjing-backup.log 2>&1
set -euo pipefail

cd "$(dirname "$0")/.."
BACKUP_DIR="${BACKUP_DIR:-$(pwd)/backups}"
mkdir -p "$BACKUP_DIR"

STAMP="$(date +%Y%m%d_%H%M%S)"
TARGET="$BACKUP_DIR/wenjing_${STAMP}.sql.gz"

# 使用容器内 POSTGRES_USER / POSTGRES_DB 环境变量，避免在外层解析 .env
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$TARGET"

# 保留 7 天
find "$BACKUP_DIR" -name 'wenjing_*.sql.gz' -mtime +7 -delete

echo "backup done: $TARGET"
echo "注意：备份仅含数据库密文；请单独备份 APP_MASTER_KEY（缺失将无法解密证据/正文）。"