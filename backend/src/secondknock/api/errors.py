"""One shape for every error answer: {"error": {"code", "message"}}.

FastAPI's own answer to a bad request repeats the values that were sent. One of ours holds a
TMS key, so no answer here repeats anything the caller wrote.
"""

from collections.abc import Mapping
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException


class ApiError(Exception):
    """Raise it in a route. The message is public, so never put a value from outside in it."""

    def __init__(
        self, status: int, code: str, message: str, *, headers: Mapping[str, str] | None = None
    ) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.message = message
        self.headers = headers


def install_errors(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def ours(request: Request, error: ApiError) -> JSONResponse:
        return _answer(error.status, error.code, error.message, headers=error.headers)

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, error: RequestValidationError) -> JSONResponse:
        # A field we do not know has a name chosen by the caller. That name stays out.
        known = [problem for problem in error.errors() if problem["type"] != "extra_forbidden"]
        # A place is ("body", "awb"). Broken JSON gives a position instead of a field name.
        fields = {p["loc"][1] for p in known if len(p["loc"]) > 1 and isinstance(p["loc"][1], str)}
        return _answer(
            422, "invalid_request", "The request is not in the right form.", fields=sorted(fields)
        )

    @app.exception_handler(HTTPException)
    async def framework(request: Request, error: HTTPException) -> JSONResponse:
        status = HTTPStatus(error.status_code)
        return _answer(status, status.name.lower(), status.phrase, headers=error.headers)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, error: Exception) -> JSONResponse:
        # Starlette still raises the error afterwards, so the log gets its type and place.
        return _answer(500, "internal_error", "Something went wrong on our side.")


def _answer(
    status: int,
    code: str,
    message: str,
    *,
    fields: list[str] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    error: dict[str, str | list[str]] = {"code": code, "message": message}
    if fields is not None:
        error["fields"] = fields
    return JSONResponse({"error": error}, status_code=status, headers=headers)
