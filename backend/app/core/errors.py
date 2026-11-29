import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg.errors import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class AppError(Exception):
    """An expected error with a stable code and a message safe to show the user."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def _error_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"error": {"code": code, "message": message}})


async def _handle_app_error(_: Request, error: AppError) -> JSONResponse:
    return _error_response(error.status_code, error.code, error.message)


FIELD_MESSAGES = {
    "email": "البريد الإلكتروني غير صحيح، مثال: name@gmail.com",
    "password": "كلمة المرور 8 أحرف على الأقل.",
    "full_name": "اكتب الاسم (حرفان على الأقل).",
    "birth_date": "تاريخ الميلاد غير صحيح.",
    "country_code": "اختر الدولة.",
    "gender": "اختر الجنس.",
    "code": "الرمز 6 أرقام.",
    "content": "الرسالة فارغة أو طويلة جدًا.",
    "price": "السعر غير صحيح.",
}


async def _handle_validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
    fields = sorted({str(item["loc"][-1]) for item in error.errors() if item["loc"]})
    # Field names only, never the submitted values.
    logger.info("Validation failed on %s %s: %s", request.method, request.url.path, ", ".join(fields))
    messages = list(dict.fromkeys(FIELD_MESSAGES.get(field, f"قيمة غير صالحة: {field}") for field in fields))
    return _error_response(422, "validation_error", " ".join(messages))


async def _handle_http_error(_: Request, error: StarletteHTTPException) -> JSONResponse:
    if error.status_code == 404:
        return _error_response(404, "not_found", "غير موجود.")
    if error.status_code == 405:
        return _error_response(405, "method_not_allowed", "العملية غير مسموحة.")
    return _error_response(error.status_code, "http_error", "تعذّر تنفيذ الطلب.")


async def _handle_integrity_error(request: Request, _: IntegrityError) -> JSONResponse:
    logger.warning("Database constraint rejected %s %s", request.method, request.url.path)
    return _error_response(409, "constraint_violation", "البيانات لا تطابق قيود قاعدة البيانات.")


async def _handle_unexpected_error(request: Request, _: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return _error_response(500, "internal_error", "حدث خطأ غير متوقع. حاول مرة أخرى.")


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _handle_app_error)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, _handle_validation_error)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, _handle_http_error)  # type: ignore[arg-type]
    app.add_exception_handler(IntegrityError, _handle_integrity_error)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, _handle_unexpected_error)
