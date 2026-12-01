"""字段级加密（AES-256-GCM），支持多版本密钥与轮换。

密文结构：key_version(1B) || nonce(12B) || ciphertext
AAD：表名:字段名:记录ID
- 当前版本由 APP_KEY_VERSION 指定，使用 APP_MASTER_KEY 加密；
- 解密按密文首字节版本选择密钥：当前版本用 APP_MASTER_KEY，
  历史版本可用 register_key_version 或 APP_MASTER_KEY_LEGACY 提供。
"""

import base64
import os
from collections.abc import Callable

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import settings

KEY_VERSION: int = 1
_NONCE_LEN = 12
_KEY_LEN = 32

_KEY_RESOLVERS: dict[int, Callable[[], bytes]] = {}

_GENERATE_CMD = (
    'python -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())"'
)


def _decode_master_key(raw: str) -> bytes:
    if not raw:
        raise RuntimeError(
            "APP_MASTER_KEY 未配置：请通过环境变量提供 Base64 编码的 32 字节密钥。"
            f"生成命令：{_GENERATE_CMD}"
        )
    try:
        key = base64.b64decode(raw, validate=True)
    except Exception as exc:  # noqa: BLE001
        msg = f"APP_MASTER_KEY 必须是合法的 Base64 字符串。生成命令：{_GENERATE_CMD}"
        raise RuntimeError(msg) from exc
    if len(key) != _KEY_LEN:
        raise RuntimeError(
            f"APP_MASTER_KEY 解码后必须为 {_KEY_LEN} 字节（AES-256），实际 {len(key)} 字节。"
        )
    return key


def _current_key() -> bytes:
    return _decode_master_key(settings.APP_MASTER_KEY)


def _current_version() -> int:
    return int(getattr(settings, "APP_KEY_VERSION", KEY_VERSION) or KEY_VERSION)


def _legacy_key() -> bytes | None:
    raw = getattr(settings, "APP_MASTER_KEY_LEGACY", "")
    return _decode_master_key(raw) if raw else None


def register_key_version(version: int, resolver: Callable[[], bytes]) -> None:
    _KEY_RESOLVERS[version] = resolver


def ensure_configured() -> None:
    _current_key()


def _key_for_version(version: int) -> bytes:
    if version == _current_version():
        return _current_key()
    resolver = _KEY_RESOLVERS.get(version)
    if resolver is not None:
        return resolver()
    legacy = _legacy_key()
    if legacy is not None:
        return legacy
    raise RuntimeError(f"未知的密钥版本：{version}，无法解密（请配置 APP_MASTER_KEY_LEGACY）")


def _build_aad(table: str, field: str, record_id: str) -> bytes:
    return f"{table}:{field}:{record_id}".encode()


def encrypt_bytes_with_key(
    plaintext: bytes,
    *,
    key: bytes,
    version: int,
    table: str,
    field: str,
    record_id: str,
) -> bytes:
    nonce = os.urandom(_NONCE_LEN)
    aad = _build_aad(table, field, record_id)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, aad)
    return bytes([version]) + nonce + ciphertext


def decrypt_bytes_with_keys(
    blob: bytes,
    *,
    keys: dict[int, bytes],
    table: str,
    field: str,
    record_id: str,
) -> bytes:
    if len(blob) < 1 + _NONCE_LEN:
        raise ValueError("密文长度过短，数据损坏")
    version = blob[0]
    key = keys.get(version)
    if key is None:
        raise RuntimeError(f"缺少密钥版本 {version}，无法解密")
    nonce = blob[1 : 1 + _NONCE_LEN]
    ciphertext = blob[1 + _NONCE_LEN :]
    return AESGCM(key).decrypt(nonce, ciphertext, _build_aad(table, field, record_id))


def encrypt_bytes(plaintext: bytes, *, table: str, field: str, record_id: str) -> bytes:
    return encrypt_bytes_with_key(
        plaintext,
        key=_current_key(),
        version=_current_version(),
        table=table,
        field=field,
        record_id=record_id,
    )


def decrypt_bytes(blob: bytes, *, table: str, field: str, record_id: str) -> bytes:
    if len(blob) < 1 + _NONCE_LEN:
        raise ValueError("密文长度过短，数据损坏")
    key = _key_for_version(blob[0])
    return decrypt_bytes_with_keys(
        blob, keys={blob[0]: key}, table=table, field=field, record_id=record_id
    )


def encrypt_text(plaintext: str, *, table: str, field: str, record_id: str) -> str:
    blob = encrypt_bytes(
        plaintext.encode("utf-8"), table=table, field=field, record_id=record_id
    )
    return base64.b64encode(blob).decode("ascii")


def decrypt_text(token: str, *, table: str, field: str, record_id: str) -> str:
    blob = base64.b64decode(token.encode("ascii"), validate=True)
    return decrypt_bytes(blob, table=table, field=field, record_id=record_id).decode("utf-8")
