from collections.abc import Awaitable, Callable

from fastapi import Depends, Request, Response

from app.core.config import get_settings
from app.core.database import Database
from app.core.errors import AppError
from app.core.sessions import SESSION_COOKIE_NAME, create_session_token, read_session_token, revoke_session_token
from app.repositories.user_repo import UserRepo
from app.schemas.auth import Role, SessionUser


def get_database(request: Request) -> Database:
    return request.app.state.database


async def get_current_user(request: Request, database: Database = Depends(get_database)) -> SessionUser:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    user_id = read_session_token(token, get_settings().session_secret.get_secret_value()) if token else None
    if user_id is None:
        raise AppError(401, "not_authenticated", "سجّل الدخول أولًا.")
    row = await UserRepo(database).get_session_user(user_id)
    if row is None:
        raise AppError(401, "not_authenticated", "انتهت الجلسة. سجّل الدخول مرة أخرى.")
    return SessionUser(**row)


def require_role(*allowed_roles: Role) -> Callable[..., Awaitable[SessionUser]]:
    """The only place roles are checked."""

    async def dependency(user: SessionUser = Depends(get_current_user)) -> SessionUser:
        if user.role not in allowed_roles:
            raise AppError(403, "forbidden", "ليست لديك صلاحية لهذه العملية.")
        if user.role == "customer" and user.country_id is None:
            raise AppError(403, "missing_country", "حسابك بدون دولة.")
        if user.role == "restaurant" and user.restaurant_id is None:
            raise AppError(403, "missing_restaurant", "حسابك غير مرتبط بمطعم.")
        return user

    return dependency


def start_session(response: Response, user_id: object) -> None:
    settings = get_settings()
    lifetime_seconds = settings.session_days * 24 * 3600
    response.set_cookie(
        SESSION_COOKIE_NAME,
        create_session_token(user_id, settings.session_secret.get_secret_value(), lifetime_seconds),  # type: ignore[arg-type]
        max_age=lifetime_seconds,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


def end_session(request: Request, response: Response) -> None:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        revoke_session_token(token, get_settings().session_secret.get_secret_value())
    response.delete_cookie(SESSION_COOKIE_NAME, path="/")
