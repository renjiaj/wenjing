"""FastAPI 应用入口（含安全中间件、结构化日志）。

- 统一 CORS 白名单（环境变量）；
- 全局异常统一响应；
- 生产环境关闭 /docs /redoc /openapi；
- 安全响应头 + 非敏感 SameSite=Lax Cookie + request_id + JSON 访问日志；
- 提交类接口限流（20/min）。
"""

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

import app.models  # noqa: F401
from app.api.v1.router import api_router
from app.core import rate_limit
from app.core.config import settings
from app.core.crypto import ensure_configured
from app.core.errors import AppException, ErrorCode
from app.core.logging import configure_logging, reset_request_id, set_request_id
from app.core.response import error_response, success
from app.db.base import Base
from app.db.session import async_session_factory, engine
from app.services.bootstrap import bootstrap_admin

configure_logging()
access_logger = logging.getLogger("wenjing.access")
logger = logging.getLogger("wenjing")

SUBMIT_RATE_PREFIXES = (
    "/api/v1/submissions",
    "/api/v1/process",
    "/api/v1/ai-usage-logs",
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    ensure_configured()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_session_factory() as session:
        await bootstrap_admin(session)
    logger.info({"event": "startup", "llm_mode": settings.llm_mode})
    yield
    await engine.dispose()


def _register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppException)
    async def _handle_app_exception(_: Request, exc: AppException):
        return error_response(exc.code, exc.message, exc.http_status)

    @app.exception_handler(RequestValidationError)
    async def _handle_validation_exception(_: Request, exc: RequestValidationError):
        details = [
            {"loc": list(err.get("loc", [])), "msg": err.get("msg", "")}
            for err in exc.errors()
        ]
        return error_response(
            ErrorCode.VALIDATION_ERROR, "参数校验失败", http_status=422, data=details
        )

    @app.exception_handler(StarletteHTTPException)
    async def _handle_http_exception(_: Request, exc: StarletteHTTPException):
        code = ErrorCode.NOT_FOUND if exc.status_code == 404 else ErrorCode.BAD_REQUEST
        return error_response(code, str(exc.detail), exc.status_code)

    @app.exception_handler(Exception)
    async def _handle_unexpected_exception(_: Request, exc: Exception):
        logger.error({"event": "unhandled_exception", "error": type(exc).__name__})
        return error_response(ErrorCode.INTERNAL_ERROR, "服务器内部错误", http_status=500)


def create_app() -> FastAPI:
    is_prod = settings.ENV == "prod"
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="文镜（WenJing）——面向高校作业的 AI 写作合规检测与循环复核平台",
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        openapi_url=None if is_prod else "/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def _security_and_logging(request: Request, call_next):
        request_id = uuid.uuid4().hex
        token = set_request_id(request_id)
        client_ip = request.client.host if request.client else "unknown"

        # 提交类限流：每分钟 20 次（内存计数）
        if request.method in ("POST", "PUT", "DELETE") and any(
            request.url.path.startswith(prefix) for prefix in SUBMIT_RATE_PREFIXES
        ):
            try:
                rate_limit.check_rate("submit", client_ip, limit=20)
            except AppException as exc:
                reset_request_id(token)
                return error_response(exc.code, exc.message, exc.http_status)

        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception as exc:  # noqa: BLE001
            access_logger.info(
                {
                    "event": "http_access",
                    "method": request.method,
                    "path": request.url.path,
                    "status": 500,
                    "duration_ms": round((time.perf_counter() - start) * 1000, 2),
                }
            )
            logger.error({"event": "middleware_exception", "error": type(exc).__name__})
            reset_request_id(token)
            raise

        access_logger.info(
            {
                "event": "http_access",
                "method": request.method,
                "path": request.url.path,
                "status": response.status_code,
                "duration_ms": round((time.perf_counter() - start) * 1000, 2),
            }
        )
        reset_request_id(token)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.set_cookie(
            "wenjing_samesite", "1", samesite="lax", httponly=True, path="/"
        )
        return response

    _register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @app.get("/", include_in_schema=False)
    async def _root():
        return success({"name": settings.APP_NAME, "version": settings.APP_VERSION})

    return app


app = create_app()
