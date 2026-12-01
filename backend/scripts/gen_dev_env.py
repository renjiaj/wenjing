"""生成本地开发用 backend/.env（已存在则不覆盖）。

生成随机 APP_MASTER_KEY / JWT_SECRET，默认 SQLite + Mock 模式，便于一键启动。
用法（在 backend 目录）：python scripts/gen_dev_env.py
"""

import base64
import os
import secrets
from pathlib import Path


def main() -> None:
    env_path = Path(".env")
    if env_path.exists():
        print("backend/.env 已存在，保留现有配置（不覆盖）。")
        return

    master_key = base64.b64encode(os.urandom(32)).decode()
    jwt_secret = secrets.token_hex(32)
    content = (
        "# 本地开发环境（由 scripts/gen_dev_env.py 生成，禁止提交）\n"
        f"APP_MASTER_KEY={master_key}\n"
        f"JWT_SECRET={jwt_secret}\n"
        "DATABASE_URL=sqlite+aiosqlite:///./wenjing.db\n"
        "LLM_MOCK=true\n"
        "ADMIN_USERNAME=admin\n"
        "ADMIN_PASSWORD=ChangeMe123!\n"
        "RATE_LIMIT_ENABLED=true\n"
    )
    env_path.write_text(content, encoding="utf-8")
    print("已生成 backend/.env（随机密钥、SQLite、Mock 模式）。")
    print("请勿提交 .env；如需真实 LLM，请设置 LLM_MOCK=false 并配置 LLM_BASE_URL/LLM_API_KEY。")


if __name__ == "__main__":
    main()
