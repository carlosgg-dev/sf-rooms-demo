from collections.abc import Callable

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from rooms_api.api.health import health_router

INTERNAL_ERROR_BODY = {"detail": "Internal server error"}


async def _internal_error(_request: Request, _error: Exception) -> JSONResponse:
    # The client never sees the cause: the server log already records the traceback.
    return JSONResponse(status_code=500, content=INTERNAL_ERROR_BODY)


def create_app(check_database: Callable[[], None]) -> FastAPI:
    app = FastAPI(title="Rooms API")
    app.add_exception_handler(Exception, _internal_error)
    app.include_router(health_router(check_database))
    return app
