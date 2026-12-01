"""统一响应构造工具。

所有接口返回统一结构 {code, message, data}：
- code：0 表示成功，非 0 为业务错误码（见 core.errors.ErrorCode）
- message：中文提示信息
- data：业务数据载荷
"""

from typing import Any

from fastapi.responses import JSONResponse

from app.core.errors import ErrorCode


def success(data: Any = None, message: str = "ok") -> dict[str, Any]:
    """构造成功响应体。"""
    return {"code": int(ErrorCode.SUCCESS), "message": message, "data": data}


def error_response(
    code: int,
    message: str,
    http_status: int,
    data: Any = None,
) -> JSONResponse:
    """构造错误响应体（HTTP 状态码可自定义）。"""
    return JSONResponse(
        status_code=http_status,
        content={"code": int(code), "message": message, "data": data},
    )
