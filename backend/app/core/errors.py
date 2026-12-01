"""业务异常与错误码定义。"""

from enum import IntEnum


class ErrorCode(IntEnum):
    SUCCESS = 0
    INTERNAL_ERROR = 10000
    BAD_REQUEST = 10001
    VALIDATION_ERROR = 10002
    NOT_FOUND = 10004
    UNAUTHORIZED = 10005
    FORBIDDEN = 10006
    CONFLICT = 10009
    # 认证 / 权限
    INVALID_CREDENTIALS = 11001
    TOKEN_INVALID = 11002
    TOKEN_EXPIRED = 11003
    PERMISSION_DENIED = 11004
    LOGIN_LOCKED = 11005
    ACCOUNT_DISABLED = 11006
    USERNAME_EXISTS = 11007
    PASSWORD_WEAK = 11008
    REFRESH_INVALID = 11009
    # 限流
    RATE_LIMITED = 11010
    # 业务通用占位
    RESOURCE_NOT_FOUND = 12001
    STATE_INVALID = 12002


ERROR_CODE_TO_HTTP_STATUS: dict[int, int] = {
    ErrorCode.SUCCESS: 200,
    ErrorCode.INTERNAL_ERROR: 500,
    ErrorCode.BAD_REQUEST: 400,
    ErrorCode.VALIDATION_ERROR: 422,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.UNAUTHORIZED: 401,
    ErrorCode.FORBIDDEN: 403,
    ErrorCode.CONFLICT: 409,
    ErrorCode.INVALID_CREDENTIALS: 401,
    ErrorCode.TOKEN_INVALID: 401,
    ErrorCode.TOKEN_EXPIRED: 401,
    ErrorCode.PERMISSION_DENIED: 403,
    ErrorCode.LOGIN_LOCKED: 423,
    ErrorCode.ACCOUNT_DISABLED: 403,
    ErrorCode.USERNAME_EXISTS: 409,
    ErrorCode.PASSWORD_WEAK: 400,
    ErrorCode.REFRESH_INVALID: 401,
    ErrorCode.RATE_LIMITED: 429,
    ErrorCode.RESOURCE_NOT_FOUND: 404,
    ErrorCode.STATE_INVALID: 409,
}


class AppException(Exception):
    def __init__(
        self,
        message: str,
        code: int = ErrorCode.BAD_REQUEST,
        http_status: int | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = int(code)
        self.http_status = http_status or ERROR_CODE_TO_HTTP_STATUS.get(self.code, 400)


class NotFoundError(AppException):
    def __init__(self, message: str = "资源不存在") -> None:
        super().__init__(message, ErrorCode.NOT_FOUND)


class UnauthorizedError(AppException):
    def __init__(self, message: str = "未认证或凭证无效") -> None:
        super().__init__(message, ErrorCode.UNAUTHORIZED)


class ForbiddenError(AppException):
    def __init__(self, message: str = "无权限访问该资源") -> None:
        super().__init__(message, ErrorCode.FORBIDDEN)


class ValidationBizError(AppException):
    def __init__(self, message: str = "参数校验失败") -> None:
        super().__init__(message, ErrorCode.VALIDATION_ERROR)
