"""Authentication endpoints: register, email verification, login, refresh, logout.

Sign-up flow:
1. POST /auth/register  -> account created, 6 digit code sent by email, no tokens
2. POST /auth/verify-email -> code checked, email marked verified, tokens issued
3. POST /auth/login     -> tokens for a verified account

Existing accounts that were created before email verification are treated as
verified, so no user is locked out.
"""
import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    code_matches,
    create_access_token,
    create_refresh_token,
    generate_verification_code,
    hash_password,
    hash_verification_code,
    verify_password,
)
from app.models import EmailVerification, PasswordReset, RefreshToken, User, get_db
from app.schemas import (
    ForgotPasswordRequest,
    MessageResponse,
    RegisterResponse,
    ResendVerificationRequest,
    ResetPasswordRequest,
    TokenRefresh,
    TokenResponse,
    UserLogin,
    UserRegister,
    UserResponse,
    VerifyEmailRequest,
)
from app.services.email import (
    EmailNotConfigured,
    EmailSendError,
    email_configured,
    send_password_reset_email,
    send_verification_email,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])


def _now_naive() -> datetime:
    """SQLite stores naive datetimes; compare in UTC without tzinfo."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


async def _issue_tokens(db: AsyncSession, user: User) -> TokenResponse:
    access = create_access_token(str(user.id))
    refresh = create_refresh_token(str(user.id))
    db.add(RefreshToken(
        user_id=user.id,
        token=refresh,
        expires_at=_now_naive() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    ))
    await db.commit()
    await db.refresh(user)
    return TokenResponse(
        access_token=access,
        refresh_token=refresh,
        user=UserResponse.model_validate(user),
    )


async def _find_user_by_email(db: AsyncSession, email: str) -> User | None:
    return (
        await db.execute(select(User).where(User.email == email))
    ).scalar_one_or_none()


async def _find_verification(db: AsyncSession, user_id: int) -> EmailVerification | None:
    return (
        await db.execute(
            select(EmailVerification).where(EmailVerification.user_id == user_id)
        )
    ).scalar_one_or_none()


async def _deliver_code(user: User, code: str, sender) -> tuple[str, str | None]:
    """Try to deliver a code. sender is send_verification_email or the reset one.

    Returns (delivery, dev_code). Outside production the code is also returned
    so the page can show it, next to the email that carries it. This is on when
    SHOW_VERIFICATION_CODE is true and is always off in production.
    """
    show_code = settings.SHOW_VERIFICATION_CODE and not settings.is_production
    try:
        await sender(user.email, user.username, code)
        if show_code:
            logger.info(
                "Email sent to %s; the code is %s (demo display only)",
                user.email,
                code,
            )
            return "email", code
        return "email", None
    except EmailNotConfigured:
        if settings.is_production:
            raise HTTPException(
                status_code=503,
                detail=(
                    "Email sending is not configured on this server. Set SMTP_HOST, "
                    "SMTP_FROM and the other SMTP_* variables in the backend .env."
                ),
            )
        logger.warning(
            "SMTP not configured; code for %s is %s (development only)",
            user.email,
            code,
        )
        return "console", code
    except EmailSendError as exc:
        logger.warning("Could not send email to %s: %s", user.email, exc)
        if not show_code:
            return "failed", None
        # Development: a broken mail server must not block sign-in.
        logger.warning(
            "Email send failed; code for %s is %s (development only)",
            user.email,
            code,
        )
        return "failed", code


async def _send_code(user: User, verification: EmailVerification, code: str) -> tuple[str, str | None]:
    return await _deliver_code(user, code, send_verification_email)


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UserRegister, db: AsyncSession = Depends(get_db)):
    """Create an account and send a verification code."""
    email_taken = await _find_user_by_email(db, payload.email)
    if email_taken:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists. Sign in instead.",
        )
    username_taken = (
        await db.execute(select(User).where(User.username == payload.username))
    ).scalar_one_or_none()
    if username_taken:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This username is already taken. Choose another one.",
        )

    if settings.REQUIRE_EMAIL_VERIFICATION and settings.is_production and not email_configured():
        raise HTTPException(
            status_code=503,
            detail=(
                "Account creation is paused: the server cannot send verification "
                "email yet. Ask the administrator to set the SMTP_* variables."
            ),
        )

    user = User(
        email=payload.email,
        username=payload.username,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        role="passenger",
    )
    db.add(user)
    await db.flush()

    if not settings.REQUIRE_EMAIL_VERIFICATION:
        # Explicit opt-out for a private deployment. Default is verification on.
        await db.commit()
        await db.refresh(user)
        return RegisterResponse(
            email=user.email,
            username=user.username,
            verification_required=False,
            message="Account created. You can sign in now.",
            delivery="none",
        )

    code = generate_verification_code()
    now = _now_naive()
    verification = EmailVerification(
        user_id=user.id,
        code_hash=hash_verification_code(user.email, code),
        expires_at=now + timedelta(minutes=settings.VERIFICATION_CODE_TTL_MINUTES),
        attempts=0,
        last_sent_at=now,
    )
    db.add(verification)
    await db.commit()
    await db.refresh(user)

    delivery, dev_code = await _send_code(user, verification, code)
    if delivery == "failed" and dev_code:
        message = (
            "Account created, but the email could not be sent right now. "
            "Your code is shown below, so you can continue."
        )
    elif delivery == "failed":
        message = (
            "Account created, but the verification email could not be sent. "
            "Use Resend code to try again."
        )
    elif delivery == "console":
        message = (
            "Account created. Email is not set up on this server yet, so your "
            "code is shown below."
        )
    else:
        message = f"Account created. We sent a 6 digit code to {user.email}."

    return RegisterResponse(
        email=user.email,
        username=user.username,
        verification_required=True,
        message=message,
        delivery=delivery,
        dev_code=dev_code,
    )


@router.post("/verify-email", response_model=TokenResponse)
async def verify_email(payload: VerifyEmailRequest, db: AsyncSession = Depends(get_db)):
    """Check the emailed code and sign the user in."""
    user = await _find_user_by_email(db, payload.email)
    if not user:
        raise HTTPException(status_code=404, detail="No account found for this email.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="This account is deactivated.")

    verification = await _find_verification(db, user.id)
    if verification is None:
        raise HTTPException(
            status_code=400,
            detail="This account does not need email verification. Sign in instead.",
        )
    if verification.verified_at is not None:
        raise HTTPException(
            status_code=409,
            detail="This email is already verified. Sign in instead.",
        )
    if verification.attempts >= settings.VERIFICATION_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=429,
            detail="Too many wrong codes. Request a new code and try again.",
        )

    expires = verification.expires_at.replace(tzinfo=None)
    if expires < _now_naive():
        raise HTTPException(
            status_code=410,
            detail="This code has expired. Request a new code.",
        )

    if not code_matches(user.email, payload.code, verification.code_hash):
        verification.attempts += 1
        await db.commit()
        remaining = max(settings.VERIFICATION_MAX_ATTEMPTS - verification.attempts, 0)
        raise HTTPException(
            status_code=400,
            detail=f"The code is not correct. {remaining} attempt(s) left.",
        )

    verification.verified_at = _now_naive()
    verification.attempts = 0
    user.last_login = _now_naive()
    await db.commit()
    return await _issue_tokens(db, user)


@router.post("/resend-verification", response_model=RegisterResponse)
async def resend_verification(
    payload: ResendVerificationRequest, db: AsyncSession = Depends(get_db)
):
    """Send a new code, with a cooldown between requests."""
    user = await _find_user_by_email(db, payload.email)
    generic = "If this email needs verification, a new code has been sent."
    if not user or not user.is_active:
        # Do not reveal whether an account exists.
        return RegisterResponse(
            email=payload.email,
            username="",
            verification_required=True,
            message=generic,
            delivery="none",
        )

    verification = await _find_verification(db, user.id)
    if verification is None or verification.verified_at is not None:
        return RegisterResponse(
            email=payload.email,
            username=user.username,
            verification_required=False,
            message="This email is already verified. Sign in instead.",
            delivery="none",
        )

    elapsed = (_now_naive() - verification.last_sent_at.replace(tzinfo=None)).total_seconds()
    if elapsed < settings.VERIFICATION_RESEND_SECONDS:
        wait = int(settings.VERIFICATION_RESEND_SECONDS - elapsed) + 1
        raise HTTPException(
            status_code=429,
            detail=f"Please wait {wait} seconds before asking for another code.",
        )

    code = generate_verification_code()
    now = _now_naive()
    verification.code_hash = hash_verification_code(user.email, code)
    verification.expires_at = now + timedelta(minutes=settings.VERIFICATION_CODE_TTL_MINUTES)
    verification.attempts = 0
    verification.last_sent_at = now
    await db.commit()

    delivery, dev_code = await _send_code(user, verification, code)
    if delivery == "email":
        message = f"A new code was sent to {user.email}."
    elif delivery == "console":
        message = "Email is not set up on this server yet, so your code is shown below."
    elif dev_code:
        message = "The email could not be sent, so your code is shown below."
    else:
        message = "The email could not be sent. Try again in a minute."

    return RegisterResponse(
        email=user.email,
        username=user.username,
        verification_required=True,
        message=message,
        delivery=delivery,
        dev_code=dev_code,
    )


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(
    payload: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)
):
    """Email a reset code. The reply is the same for every address."""
    generic = "If an account exists for that email, a reset code has been sent."
    user = await _find_user_by_email(db, payload.email)
    if not user or not user.is_active:
        return MessageResponse(message=generic)

    now = _now_naive()
    reset = (
        await db.execute(
            select(PasswordReset).where(PasswordReset.user_id == user.id)
        )
    ).scalar_one_or_none()

    if reset is not None:
        elapsed = (now - reset.last_sent_at.replace(tzinfo=None)).total_seconds()
        if elapsed < settings.VERIFICATION_RESEND_SECONDS:
            # Silently skip the send instead of revealing account state.
            return MessageResponse(message=generic)

    code = generate_verification_code()
    if reset is None:
        reset = PasswordReset(
            user_id=user.id,
            code_hash=hash_verification_code(user.email, code),
            expires_at=now + timedelta(minutes=settings.VERIFICATION_CODE_TTL_MINUTES),
            attempts=0,
            last_sent_at=now,
        )
        db.add(reset)
    else:
        reset.code_hash = hash_verification_code(user.email, code)
        reset.expires_at = now + timedelta(minutes=settings.VERIFICATION_CODE_TTL_MINUTES)
        reset.attempts = 0
        reset.used_at = None
        reset.last_sent_at = now
    await db.commit()

    delivery, dev_code = await _deliver_code(user, code, send_password_reset_email)
    if delivery == "failed":
        message = "The reset email could not be sent. Try again in a minute."
    elif delivery == "console":
        message = "Email is not configured on this server, so the reset code is shown here."
    else:
        message = f"A reset code was sent to {user.email}."
    return MessageResponse(message=message, delivery=delivery, dev_code=dev_code)


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(
    payload: ResetPasswordRequest, db: AsyncSession = Depends(get_db)
):
    """Set a new password with a valid emailed code."""
    user = await _find_user_by_email(db, payload.email)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=400,
            detail="The code is not correct or has expired. Request a new code.",
        )

    reset = (
        await db.execute(
            select(PasswordReset).where(PasswordReset.user_id == user.id)
        )
    ).scalar_one_or_none()
    if reset is None or reset.used_at is not None:
        raise HTTPException(
            status_code=400,
            detail="The code is not correct or has expired. Request a new code.",
        )
    if reset.attempts >= settings.VERIFICATION_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=429,
            detail="Too many wrong codes. Request a new code and try again.",
        )
    if reset.expires_at.replace(tzinfo=None) < _now_naive():
        raise HTTPException(
            status_code=410,
            detail="This code has expired. Request a new code.",
        )
    if not code_matches(user.email, payload.code, reset.code_hash):
        reset.attempts += 1
        await db.commit()
        remaining = max(settings.VERIFICATION_MAX_ATTEMPTS - reset.attempts, 0)
        raise HTTPException(
            status_code=400,
            detail=f"The code is not correct. {remaining} attempt(s) left.",
        )

    user.hashed_password = hash_password(payload.new_password)
    reset.used_at = _now_naive()
    reset.attempts = 0
    # A password change ends every existing session.
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.is_revoked == False)  # noqa: E712
        .values(is_revoked=True)
    )
    await db.commit()
    return MessageResponse(message="Password changed. Sign in with the new password.")


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin, db: AsyncSession = Depends(get_db)):
    """Authenticate and receive tokens."""
    user = (
        (await db.execute(select(User).where(User.email == payload.email))).scalar_one_or_none()
        or (await db.execute(select(User).where(User.username == payload.email))).scalar_one_or_none()
    )
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email/username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )

    if settings.REQUIRE_EMAIL_VERIFICATION:
        verification = await _find_verification(db, user.id)
        if verification is not None and verification.verified_at is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "Email not verified. Enter the 6 digit code we sent you. "
                    "You can request a new code if it expired."
                ),
            )

    user.last_login = _now_naive()
    return await _issue_tokens(db, user)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(payload: TokenRefresh, db: AsyncSession = Depends(get_db)):
    """Exchange a refresh token for new access/refresh tokens."""
    rt = (
        (await db.execute(
            select(RefreshToken).where(
                RefreshToken.token == payload.refresh_token,
                RefreshToken.is_revoked == False,
            )
        )).scalar_one_or_none()
    )
    if not rt:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )
    expires = rt.expires_at.replace(tzinfo=None) if rt.expires_at.tzinfo else rt.expires_at
    if expires < _now_naive():
        rt.is_revoked = True
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired",
        )
    user = (
        (await db.execute(
            select(User).where(User.id == rt.user_id, User.is_active == True)  # noqa: E712
        )).scalar_one_or_none()
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )
    rt.is_revoked = True
    rt.last_used_at = _now_naive()
    return await _issue_tokens(db, user)


@router.post("/logout")
async def logout(payload: TokenRefresh, db: AsyncSession = Depends(get_db)):
    """Revoke the refresh token."""
    rt = (
        (await db.execute(
            select(RefreshToken).where(
                RefreshToken.token == payload.refresh_token,
                RefreshToken.is_revoked == False,
            )
        )).scalar_one_or_none()
    )
    if rt:
        rt.is_revoked = True
        await db.commit()
    return {"status": "ok", "message": "Logged out successfully"}
