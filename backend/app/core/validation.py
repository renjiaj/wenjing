"""用户输入长度与字符集校验。"""

import re

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,64}$")


def validate_username(value: str) -> str:
    if USERNAME_PATTERN.match(value) is None:
        raise ValueError("用户名仅允许字母、数字、下划线，长度 3-64")
    return value


def validate_email(value: str | None) -> str | None:
    if value is None or value == "":
        return value
    if len(value) > 255 or "@" not in value or " " in value:
        raise ValueError("邮箱格式不合法")
    return value


def validate_free_text(
    value: str,
    *,
    field: str,
    max_len: int,
    allow_newlines: bool = True,
) -> str:
    """校验自由文本：长度上限 + 拒绝 NUL/非法控制字符（不做 HTML 解释，前端文本插值转义）。"""
    if len(value) > max_len:
        raise ValueError(f"{field}长度不能超过 {max_len}")
    for ch in value:
        code = ord(ch)
        if code == 0:
            raise ValueError(f"{field}包含非法空字符")
        if code < 32:
            if allow_newlines and ch in ("\n", "\r", "\t"):
                continue
            raise ValueError(f"{field}包含非法控制字符")
    return value
