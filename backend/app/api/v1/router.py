"""API v1 聚合路由。"""

from fastapi import APIRouter

from app.api.v1 import (
    admin,
    admin_extra,
    appeals,
    assignments,
    auth,
    courses,
    health,
    metrics,
    process,
    questions,
    reviews,
    stats,
    submissions,
    submissions_extra,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(metrics.router)
api_router.include_router(auth.router)
api_router.include_router(courses.router)
api_router.include_router(assignments.router)
api_router.include_router(submissions.router)
api_router.include_router(submissions_extra.router)
api_router.include_router(questions.router)
api_router.include_router(reviews.router)
api_router.include_router(process.router)
api_router.include_router(appeals.router)
api_router.include_router(stats.router)
api_router.include_router(admin.router)
api_router.include_router(admin_extra.router)
