"""结构化 JSON 日志与 request_id 上下文。

- 日志以 JSON 输出，携带 request_id；
- 正文/答案/提示/回复/密钥/密码不落日志（调用方只记录元数据与哈希）；
- 提供邮箱、手机号脱敏工具。
"""

import json
import logging
from contextvars import ContextVar, Token

_request_id: ContextVar[str] = ContextVar("request_id", default="")


def set_request_id(value: str) -> Token:
    return _request_id.set(value)


def reset_request_id(token: Token) -> None:
    _request_id.reset(token)


def get_request_id() -> str:
    return _request_id.get()


def mask_email(value: str | None) -> str | None:
    if not value or "@" not in value:
        return value
    name, domain = value.split("@", 1)
    head = name[0] if name else "*"
    return f"{head}***@{domain}"


def mask_phone(value: str | None) -> str | None:
    if not value or len(value) < 7:
        return value
    return f"{value[:3]}****{value[-2:]}"


class JsonFormatter(logging.Formatter):
    """将日志记录格式化为 JSON，并附加 request_id。"""

    def format(self, record: logging.LogRecord) -> str:
        if isinstance(record.msg, dict):
            payload: dict = dict(record.msg)
        else:
            payload = {"message": record.getMessage()}
        payload.setdefault("level", record.levelname)
        payload.setdefault("logger", record.name)
        if not get_request_id() and record.name:
            pass
        rid = get_request_id()
        if rid:
            payload["request_id"] = rid
        return json.dumps(payload, ensure_ascii=False)


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)
