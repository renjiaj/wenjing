"""健康检查接口。"""

from fastapi import APIRouter

from app.core.config import settings
from app.core.response import success

router = APIRouter(tags=["健康检查"])


@router.get("/healthz")
async def healthz() -> dict:
    """健康检查：返回服务状态、版本与当前 LLM 运行模式。"""
    return success(
        {
            "status": "ok",
            "version": settings.APP_VERSION,
            "llm_mode": settings.llm_mode,
        }
    )
