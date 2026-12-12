"""Auth service + FastAPI dependency."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.db.models import User
from app.db.session import get_db
from app.schemas.auth import RegisterRequest

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")

# In-process token blacklist: maps jti/token -> expiry timestamp
# Survives only for the process lifetime; sufficient since tokens are short-lived.
_revoked: dict[str, datetime] = {}


def revoke_token(token: str) -> None:
    try:
        payload = decode_access_token(token)
        exp = payload.get("exp")
        if exp:
            _revoked[token] = datetime.fromtimestamp(exp, tz=timezone.utc)
    except JWTError:
        pass
    # Prune expired entries to keep memory bounded
    now = datetime.now(timezone.utc)
    expired = [t for t, e in _revoked.items() if e <= now]
    for t in expired:
        del _revoked[t]


def _is_revoked(token: str) -> bool:
    return token in _revoked


async def register_user(db: AsyncSession, data: RegisterRequest, requesting_user: User | None = None) -> User:
    existing = await db.execute(select(User).where(User.email == data.email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered.")
    # Only admins can create admin accounts
    if data.role == "admin" and (requesting_user is None or requesting_user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admins can create admin accounts.")
    if data.role not in ("admin", "investigator"):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid role.")
    user = User(
        id=uuid.uuid4(),
        email=data.email,
        hashed_password=hash_password(data.password),
        role=data.role,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


async def authenticate_user(db: AsyncSession, email: str, password: str) -> str:
    """Returns a JWT access token or raises 401."""
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return create_access_token(str(user.id), user.role)


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(token)
        user_id: str | None = payload.get("sub")
        if user_id is None:
            raise credentials_exc
    except JWTError:
        raise credentials_exc

    if _is_revoked(token):
        raise credentials_exc

    result = await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise credentials_exc
    return user


def require_role(*roles: str):
    """Dependency factory: raises 403 if user's role is not in allowed roles."""
    async def _check(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions.")
        return user
    return _check
