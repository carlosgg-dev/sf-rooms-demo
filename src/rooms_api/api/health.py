from collections.abc import Callable

from fastapi import APIRouter
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str


def health_router(check_database: Callable[[], None]) -> APIRouter:
    router = APIRouter()

    @router.get("/health")
    def health() -> HealthResponse:
        check_database()
        return HealthResponse(status="ok")

    return router
