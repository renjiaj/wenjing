"""文档解析服务（含上传安全校验）。

支持 .txt / .md / .docx：
- 扩展名白名单；magic number 校验（docx 必须为 ZIP 头；文本不得含二进制 NUL）；
- 10MB 原始体积限制；docx 解压总量与条目数上限（防 zip bomb）；
- 解析异常返回友好中文错误。
"""

import io
import re
import zipfile
from pathlib import Path
from typing import Any

import chardet
from docx import Document

from app.core.config import settings
from app.core.errors import AppException, ErrorCode

MAX_FILE_SIZE = settings.UPLOAD_MAX_MB * 1024 * 1024  # 由 UPLOAD_MAX_MB 配置
MAX_CJK_CHARS = 50000
MIN_SAMPLE_CJK = 200
MAX_DOCX_UNCOMPRESSED = 50 * 1024 * 1024  # docx 解压总量 50MB
MAX_ZIP_ENTRIES = 5000

SUPPORTED_SUFFIXES = {".txt", ".md", ".docx"}

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def count_cjk(text: str) -> int:
    return len(_CJK_RE.findall(text))


def detect_encoding(data: bytes) -> str:
    encoding = chardet.detect(data).get("encoding")
    return encoding or "utf-8"


def clean_paragraphs(text: str) -> list[str]:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return [line.strip() for line in normalized.split("\n") if line.strip()]


def _decode(data: bytes, encoding: str) -> str:
    try:
        return data.decode(encoding)
    except (UnicodeDecodeError, LookupError):
        return data.decode("utf-8", errors="replace")


def _looks_binary(data: bytes) -> bool:
    return b"\x00" in data[:4096]


def _check_docx_archive(data: bytes) -> None:
    """校验 docx 为合法 ZIP，并限制解压总量与条目数（防 zip bomb）。"""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_ZIP_ENTRIES:
                raise AppException("docx 内部文件条目过多，已拒绝", ErrorCode.BAD_REQUEST, 400)
            total = sum(info.file_size for info in infos)
            if total > MAX_DOCX_UNCOMPRESSED:
                raise AppException(
                    "docx 解压后体积超过上限，已拒绝（疑似压缩炸弹）",
                    ErrorCode.BAD_REQUEST,
                    400,
                )
    except zipfile.BadZipFile as exc:
        raise AppException(
            "docx 文件损坏或内容与扩展名不符", ErrorCode.BAD_REQUEST, 400
        ) from exc


def _extract_docx_paragraphs(data: bytes) -> list[str]:
    document = Document(io.BytesIO(data))
    return [p.text.strip() for p in document.paragraphs if p.text.strip()]


def _build_result(paragraphs: list[str], filename: str) -> dict[str, Any]:
    text = "\n\n".join(paragraphs)
    char_count = count_cjk(text)
    if char_count > MAX_CJK_CHARS:
        raise AppException(
            f"中文字符数超过上限 {MAX_CJK_CHARS}，请拆分后再上传",
            ErrorCode.BAD_REQUEST,
            400,
        )
    return {
        "text": text,
        "paragraphs": paragraphs,
        "char_count": char_count,
        "filename": filename,
        "insufficient_sample": char_count < MIN_SAMPLE_CJK,
    }


def parse_bytes(data: bytes, filename: str) -> dict[str, Any]:
    """解析原始字节（含白名单、magic number、体积与解压上限校验）。"""
    if len(data) == 0:
        raise AppException("上传文件为空", ErrorCode.BAD_REQUEST, 400)
    if len(data) > MAX_FILE_SIZE:
        raise AppException(
            "文件超过 10MB 上限，请拆分后再上传", ErrorCode.BAD_REQUEST, 400
        )
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise AppException(
            "仅支持 .txt / .md / .docx 格式", ErrorCode.BAD_REQUEST, 400
        )

    if suffix == ".docx":
        if not data.startswith(b"PK\x03\x04"):
            raise AppException(
                "文件内容与 .docx 扩展名不符，请上传真实的 Word 文档",
                ErrorCode.BAD_REQUEST,
                400,
            )
        _check_docx_archive(data)
        paragraphs = _extract_docx_paragraphs(data)
    else:
        if _looks_binary(data):
            raise AppException(
                "文件内容疑似二进制，与文本扩展名不符", ErrorCode.BAD_REQUEST, 400
            )
        paragraphs = clean_paragraphs(_decode(data, detect_encoding(data)))
    return _build_result(paragraphs, filename)


def parse_file(path: str) -> dict[str, Any]:
    p = Path(path)
    if not p.exists() or not p.is_file():
        raise AppException(f"文件不存在：{path}", ErrorCode.BAD_REQUEST, 400)
    return parse_bytes(p.read_bytes(), p.name)


def parse_text(text: str, filename: str = "inline") -> dict[str, Any]:
    return _build_result(clean_paragraphs(text), filename)
