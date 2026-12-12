"""Auth router: register + token + logout."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.limiter import limiter
from app.db.session import get_db
from app.db.models import User
from app.schemas.auth import RegisterRequest, TokenResponse, UserResponse
from app.services.auth import (
    authenticate_user, get_current_user, register_user, revoke_token,
    oauth2_scheme,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse, status_code=201)
@limiter.limit(get_settings().auth_rate_limit)
async def register(
    request: Request,
    data: RegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    # Public registration always creates investigator accounts.
    # Admin creation requires an existing admin token (handled inside register_user).
    from fastapi import Header
    from jose import JWTError
    requesting_user: User | None = None
    try:
        token = await oauth2_scheme(request)
        requesting_user = await get_current_user(token=token, db=db)
    except Exception:
        pass
    user = await register_user(db, data, requesting_user)
    return UserResponse(
        id=user.id, email=user.email, role=user.role,
        is_active=user.is_active, created_at=user.created_at,
    )


@router.post("/token", response_model=TokenResponse)
@limiter.limit(get_settings().auth_rate_limit)
async def login(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    token = await authenticate_user(db, form.username, form.password)
    return TokenResponse(access_token=token)


@router.post("/logout", status_code=204)
async def logout(token: str = Depends(oauth2_scheme)) -> None:
    """Blacklist the current token so it can no longer be used."""
    revoke_token(token)


@router.get("/me", response_model=UserResponse)
async def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse(
        id=current_user.id, email=current_user.email, role=current_user.role,
        is_active=current_user.is_active, created_at=current_user.created_at,
    )
