"""密钥轮换脚本：用新密钥重加密既有密文字段，并写入新 key_version。

用法（在 backend 目录）：
    ROTATE_OLD_KEY=<旧 Base64 32B> ROTATE_NEW_KEY=<新 Base64 32B> \
    ROTATE_OLD_VERSION=1 ROTATE_NEW_VERSION=2 python scripts/rotate_key.py

轮换完成后，将应用的 APP_MASTER_KEY 设为新密钥、APP_KEY_VERSION 设为新版本，
并在确认无旧密文后可移除 APP_MASTER_KEY_LEGACY。
本脚本只处理 SQLite（开发库）；生产 PostgreSQL 请在维护窗口用等价的 SQL/ORM 脚本执行。

脚本只打印各字段的轮换条数，不打印任何明文。
"""

import argparse
import base64
import os
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.crypto import decrypt_bytes_with_keys, encrypt_bytes_with_key  # noqa: E402

# (表, 加密列, AAD 中使用的字段名)
TARGETS = [
    ("submissions", "content_enc", "content"),
    ("questions", "stem_enc", "stem"),
    ("questions", "reference_answer_enc", "reference_answer"),
    ("answers", "content_enc", "content"),
    ("detections", "abstain_reason_enc", "abstain_reason"),
    ("evidence_packs", "quote_enc", "quote"),
    ("evidence_packs", "abstain_reason_enc", "abstain_reason"),
    ("process_events", "payload_enc", "payload"),
    ("ai_usage_logs", "prompt_enc", "prompt"),
    ("ai_usage_logs", "response_enc", "response"),
    ("ai_usage_logs", "verification_enc", "verification"),
    ("process_artifacts", "content_enc", "content"),
    ("appeals", "reason_enc", "reason"),
    ("appeals", "evidence_snapshot_enc", "evidence_snapshot"),
    ("reviews", "comment_enc", "comment"),
    ("reviews", "evidence_snapshot_enc", "evidence_snapshot"),
]


def _sqlite_path(database_url: str) -> str:
    match = re.match(r"sqlite\+aiosqlite:///(.*)", database_url)
    if not match:
        raise SystemExit(
            "仅支持 SQLite（sqlite+aiosqlite:///...）；生产 PG 请在维护窗口执行等价脚本"
        )
    return match.group(1)


def _decode_key(raw: str, label: str) -> bytes:
    try:
        key = base64.b64decode(raw, validate=True)
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"{label} 不是合法 Base64") from exc
    if len(key) != 32:
        raise SystemExit(f"{label} 解码后必须为 32 字节")
    return key


def rotate(
    db_path: str,
    old_key: bytes,
    old_version: int,
    new_key: bytes,
    new_version: int,
) -> dict:
    connection = sqlite3.connect(db_path)
    cursor = connection.cursor()
    counts: dict[str, int] = {}
    skipped = 0

    for table, column, field in TARGETS:
        try:
            rows = cursor.execute(
                f"select id, {column} from {table} where {column} is not null"
            ).fetchall()
        except sqlite3.OperationalError:
            continue
        for record_id, value in rows:
            if not value:
                continue
            try:
                blob = base64.b64decode(value, validate=True)
            except Exception:  # noqa: BLE001
                skipped += 1
                continue
            if not blob:
                continue
            if blob[0] == new_version:
                continue
            if blob[0] != old_version:
                skipped += 1
                continue
            plaintext = decrypt_bytes_with_keys(
                blob,
                keys={old_version: old_key},
                table=table,
                field=field,
                record_id=record_id,
            )
            new_blob = encrypt_bytes_with_key(
                plaintext,
                key=new_key,
                version=new_version,
                table=table,
                field=field,
                record_id=record_id,
            )
            cursor.execute(
                f"update {table} set {column} = ? where id = ?",
                (base64.b64encode(new_blob).decode("ascii"), record_id),
            )
            key_name = f"{table}.{column}"
            counts[key_name] = counts.get(key_name, 0) + 1

    connection.commit()
    connection.close()
    return {"counts": counts, "skipped": skipped, "new_version": new_version}


def main() -> None:
    parser = argparse.ArgumentParser(description="文镜密文字段密钥轮换（SQLite）")
    parser.add_argument("--db", default=None, help="SQLite 路径（默认读取 DATABASE_URL）")
    parser.add_argument("--old-key", default=None, help="旧密钥 Base64（默认读 ROTATE_OLD_KEY）")
    parser.add_argument("--new-key", default=None, help="新密钥 Base64（默认读 ROTATE_NEW_KEY）")
    parser.add_argument("--old-version", type=int, default=None)
    parser.add_argument("--new-version", type=int, default=None)
    args = parser.parse_args()

    from app.core.config import settings

    db_path = args.db or _sqlite_path(settings.DATABASE_URL)
    old_raw = args.old_key or os.getenv("ROTATE_OLD_KEY", "")
    new_raw = args.new_key or os.getenv("ROTATE_NEW_KEY", "")
    if not old_raw or not new_raw:
        raise SystemExit(
            "必须提供旧密钥与新密钥（--old-key/--new-key 或 "
            "ROTATE_OLD_KEY/ROTATE_NEW_KEY）"
        )

    old_key = _decode_key(old_raw, "旧密钥")
    new_key = _decode_key(new_raw, "新密钥")
    old_version = args.old_version or int(os.getenv("ROTATE_OLD_VERSION", "1"))
    new_version = args.new_version or int(os.getenv("ROTATE_NEW_VERSION", str(old_version + 1)))

    result = rotate(db_path, old_key, old_version, new_key, new_version)
    print(result)


if __name__ == "__main__":
    main()
