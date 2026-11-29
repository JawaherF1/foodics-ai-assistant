import hmac
import logging
import secrets
from datetime import datetime, timedelta, timezone
from html import escape
from uuid import UUID

from psycopg.errors import UniqueViolation

from app.core.config import get_settings
from app.core.database import Database
from app.core.errors import AppError
from app.core.gateway import GatewayClient, GatewayError
from app.core.rate_limit import SlidingWindowRateLimiter
from app.repositories.restaurant_repo import RestaurantRepo
from app.repositories.user_repo import UserRepo
from app.schemas.auth import RegisterRequest, SessionUser
from app.services.preference_service import add_allergy

logger = logging.getLogger(__name__)

INVALID_CREDENTIALS = AppError(401, "invalid_credentials", "البريد الإلكتروني أو كلمة المرور غير صحيحة.")

# Per email: at most 5 code checks and 3 code emails per 10 minutes. After 5 checks the code is
# cleared, so a 6-digit code cannot be guessed; the customer asks for a new one.
OTP_ATTEMPTS = SlidingWindowRateLimiter(5, 600)
OTP_SENDS = SlidingWindowRateLimiter(3, 600)


def _normalize_email(email: str) -> str:
    return email.strip().lower()


async def login(database: Database, email: str, password: str) -> UUID:
    record = await UserRepo(database).get_login_record(_normalize_email(email))
    # Passwords are plain text by JAWAHER's decision (README limitation); compare in constant time.
    if record is None or not hmac.compare_digest(record["password"].encode(), password.encode()):
        raise INVALID_CREDENTIALS
    if not record["email_verified"]:
        raise AppError(403, "email_not_verified", "فعّل حسابك بالرمز المرسل إلى بريدك أولًا.")
    return record["id"]


async def load_session_user(database: Database, user_id: UUID) -> SessionUser:
    row = await UserRepo(database).get_session_user(user_id)
    if row is None:
        raise INVALID_CREDENTIALS
    return SessionUser(**row)


async def _send_otp(database: Database, gateway: GatewayClient, user_id: UUID, email: str, full_name: str) -> bool:
    if not OTP_SENDS.allow(email):
        raise AppError(429, "otp_send_limited", "طلبت رموزًا كثيرة. انتظر 10 دقائق ثم حاول.")
    settings = get_settings()
    otp_code = f"{secrets.randbelow(1_000_000):06d}"
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.otp_minutes)
    await UserRepo(database).set_otp(user_id, otp_code, expires_at)
    html = (
        f'<div dir="rtl" style="font-family:Arial,sans-serif">'
        f"<p>مرحبًا {escape(full_name)}،</p>"
        f"<p>رمز تفعيل حسابك هو:</p>"
        f'<p style="font-size:28px;font-weight:bold;letter-spacing:4px">{otp_code}</p>'
        f"<p>ينتهي الرمز بعد {settings.otp_minutes} دقائق.</p></div>"
    )
    try:
        await gateway.send_email(sender=settings.email_from, recipient=email, subject="رمز تفعيل حسابك", html=html)
    except GatewayError:
        return False
    return True


async def register(database: Database, gateway: GatewayClient, request: RegisterRequest) -> bool:
    email = _normalize_email(request.email)
    users = UserRepo(database)
    if await users.email_exists(email):
        raise AppError(409, "email_taken", "هذا البريد مسجّل مسبقًا.")
    countries = {row["code"]: row["id"] for row in await RestaurantRepo(database).list_countries()}

    try:
        async with database.transaction() as tx:
            user_id = await UserRepo(tx).create_customer(
                email=email,
                password=request.password,
                full_name=request.full_name.strip(),
                gender=request.gender,
                birth_date=request.birth_date,
                country_id=countries[request.country_code],
            )
            for allergen_code in dict.fromkeys(request.allergen_codes):
                await add_allergy(tx, user_id, allergen_code, source="form")
    except UniqueViolation:
        # Two registrations with the same email at the same moment: the second one loses.
        raise AppError(409, "email_taken", "هذا البريد مسجّل مسبقًا.") from None

    return await _send_otp(database, gateway, user_id, email, request.full_name.strip())


async def resend_otp(database: Database, gateway: GatewayClient, email: str) -> bool:
    record = await UserRepo(database).get_otp_record(_normalize_email(email))
    if record is None or record["email_verified"]:
        # Same answer either way, so the endpoint does not reveal which emails exist.
        return True
    return await _send_otp(database, gateway, record["id"], _normalize_email(email), record["full_name"])


async def verify_otp(database: Database, email: str, code: str) -> UUID:
    users = UserRepo(database)
    normalized_email = _normalize_email(email)
    record = await users.get_otp_record(normalized_email)
    invalid_code = AppError(400, "invalid_otp", "الرمز غير صحيح أو منتهي.")
    if record is None or record["email_verified"] or not record["otp_code"]:
        raise invalid_code
    if not OTP_ATTEMPTS.allow(normalized_email):
        await users.set_otp(record["id"], None, None)
        raise AppError(429, "otp_attempts_exceeded", "محاولات كثيرة. اطلب رمزًا جديدًا.")
    if record["otp_expires_at"] < datetime.now(timezone.utc):
        raise invalid_code
    if not hmac.compare_digest(record["otp_code"], code):
        raise invalid_code
    await users.mark_email_verified(record["id"])
    return record["id"]
