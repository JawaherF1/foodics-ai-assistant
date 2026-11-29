from fastapi import APIRouter, Depends, Request, Response

from app.core.auth import end_session, get_current_user, get_database, start_session
from app.core.database import Database
from app.schemas.auth import EmailRequest, LoginRequest, RegisterRequest, RegisterResponse, SessionUser, VerifyOtpRequest
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=SessionUser)
async def login(body: LoginRequest, response: Response, database: Database = Depends(get_database)) -> SessionUser:
    user_id = await auth_service.login(database, body.email, body.password)
    start_session(response, user_id)
    return await auth_service.load_session_user(database, user_id)


@router.post("/logout", status_code=204)
async def logout(request: Request, response: Response) -> None:
    end_session(request, response)


@router.get("/me", response_model=SessionUser)
async def me(user: SessionUser = Depends(get_current_user)) -> SessionUser:
    return user


@router.post("/register", response_model=RegisterResponse, status_code=201)
async def register(body: RegisterRequest, request: Request, database: Database = Depends(get_database)) -> RegisterResponse:
    otp_sent = await auth_service.register(database, request.app.state.gateway, body)
    return RegisterResponse(email=body.email.lower(), otp_sent=otp_sent)


@router.post("/resend-otp", response_model=RegisterResponse)
async def resend_otp(body: EmailRequest, request: Request, database: Database = Depends(get_database)) -> RegisterResponse:
    otp_sent = await auth_service.resend_otp(database, request.app.state.gateway, body.email)
    return RegisterResponse(email=body.email.lower(), otp_sent=otp_sent)


@router.post("/verify-otp", response_model=SessionUser)
async def verify_otp(body: VerifyOtpRequest, response: Response, database: Database = Depends(get_database)) -> SessionUser:
    user_id = await auth_service.verify_otp(database, body.email, body.code)
    start_session(response, user_id)
    return await auth_service.load_session_user(database, user_id)
