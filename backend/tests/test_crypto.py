"""字段加密测试：回环、AAD 不匹配、跨表/跨字段/跨记录不可解密。"""

import pytest
from cryptography.exceptions import InvalidTag

from app.core.crypto import KEY_VERSION, decrypt_bytes, decrypt_text, encrypt_bytes, encrypt_text

TABLE = "articles"
FIELD = "body"


def test_roundtrip_text() -> None:
    """加解密回环：原文应可被还原。"""
    token = encrypt_text("这是一段测试正文。", table=TABLE, field=FIELD, record_id="r1")
    assert decrypt_text(token, table=TABLE, field=FIELD, record_id="r1") == "这是一段测试正文。"


def test_roundtrip_bytes() -> None:
    """字节加解密回环。"""
    blob = encrypt_bytes(b"binary\x00data", table=TABLE, field=FIELD, record_id="r1")
    assert decrypt_bytes(blob, table=TABLE, field=FIELD, record_id="r1") == b"binary\x00data"


def test_cipher_structure_has_version_prefix() -> None:
    """密文首字节应为 KEY_VERSION。"""
    blob = encrypt_bytes(b"x", table=TABLE, field=FIELD, record_id="r1")
    assert blob[0] == KEY_VERSION
    assert len(blob) >= 1 + 12 + 16  # version + nonce + 至少 tag


def test_aad_record_mismatch_raises() -> None:
    """同表同字段但记录 ID 不同，AAD 不匹配应解密失败。"""
    token = encrypt_text("机密", table=TABLE, field=FIELD, record_id="r1")
    with pytest.raises(InvalidTag):
        decrypt_text(token, table=TABLE, field=FIELD, record_id="r2")


def test_aad_cross_table_raises() -> None:
    """跨表复用密文应解密失败。"""
    token = encrypt_text("机密", table=TABLE, field=FIELD, record_id="r1")
    with pytest.raises(InvalidTag):
        decrypt_text(token, table="answers", field=FIELD, record_id="r1")


def test_aad_cross_field_raises() -> None:
    """跨字段复用密文应解密失败。"""
    token = encrypt_text("机密", table=TABLE, field=FIELD, record_id="r1")
    with pytest.raises(InvalidTag):
        decrypt_text(token, table=TABLE, field="title", record_id="r1")
