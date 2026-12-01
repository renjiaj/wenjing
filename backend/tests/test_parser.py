"""文档解析测试：空文本、超长文本、超 10MB、docx、编码、不足样本。"""

import io

import pytest
from docx import Document

from app.core.errors import AppException
from app.services.parser import MAX_FILE_SIZE, parse_bytes, parse_text


def _docx_bytes(paragraphs: list[str]) -> bytes:
    document = Document()
    for text in paragraphs:
        document.add_paragraph(text)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_empty_text() -> None:
    """空文本应返回空段落并标记样本不足。"""
    result = parse_text("")
    assert result["text"] == ""
    assert result["paragraphs"] == []
    assert result["char_count"] == 0
    assert result["insufficient_sample"] is True


def test_insufficient_sample_flag() -> None:
    """少于 200 中文字符应标记 insufficient_sample。"""
    result = parse_text("短文本内容")
    assert result["char_count"] < 200
    assert result["insufficient_sample"] is True


def test_oversized_cjk_rejected() -> None:
    """中文字符超过 5 万应被拒绝。"""
    with pytest.raises(AppException):
        parse_text("中" * 50001)


def test_oversized_bytes_rejected() -> None:
    """超过 10MB 的字节应被拒绝。"""
    data = b"a" * (MAX_FILE_SIZE + 1)
    with pytest.raises(AppException):
        parse_bytes(data, "big.txt")


def test_unsupported_suffix_rejected() -> None:
    """不支持的扩展名应被拒绝。"""
    with pytest.raises(AppException):
        parse_bytes(b"hello", "note.pdf")


def test_parse_txt_utf8() -> None:
    """txt 按 UTF-8 解析并保留分段。"""
    content = "第一段内容。\n\n第二段内容。"
    result = parse_bytes(content.encode("utf-8"), "sample.txt")
    assert "第一段内容。" in result["text"]
    assert result["paragraphs"] == ["第一段内容。", "第二段内容。"]


def test_parse_docx_paragraphs() -> None:
    """docx 应按段落提取文本。"""
    data = _docx_bytes(["第一段。", "第二段。", "第三段。"])
    result = parse_bytes(data, "sample.docx")
    assert result["paragraphs"] == ["第一段。", "第二段。", "第三段。"]
    assert result["filename"] == "sample.docx"
