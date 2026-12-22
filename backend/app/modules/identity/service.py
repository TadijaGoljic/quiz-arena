import uuid

from fastapi import HTTPException, status
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.models import User
from app.modules.identity.schemas import UserRegisterRequest, TokenResponse, UserResponse, UserLoginRequest
from app.modules.identity.security import hash_password, create_access_token, verify_password


async def register_user(db: AsyncSession, payload: UserRegisterRequest) -> TokenResponse:
    normalized_email = payload.email.lower()
    statement = select(User).where(
        or_(User.email == normalized_email, User.username == payload.username)
    )
    existing_user = (await db.execute(statement)).scalar_one_or_none()

    if existing_user is not None:
        if existing_user.email == normalized_email:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail='This email is already taken.',
            )
        if existing_user.username == payload.username:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail='This username is already taken.',
            )

    user = User(
        email=normalized_email,
        username=payload.username,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    token = create_access_token(user.id)
    return TokenResponse(
        access_token=token,
        user=UserResponse.model_validate(user)
    )


async def authenticate_user(db: AsyncSession, payload: UserLoginRequest) -> TokenResponse:
    normalized_email = payload.email.lower()
    statement = select(User).where(
        User.email == normalized_email
    )
    result = await db.execute(statement)
    user = result.scalar_one_or_none()

    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Bad credentials.',
            headers={'WWW-Authenticate': 'Bearer'},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Inactive user.',
        )

    token = create_access_token(user.id)
    return TokenResponse(
        access_token=token,
        user=UserResponse.model_validate(user)
    )


async def get_user_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    statement = select(User).where(User.id == user_id)
    user = await db.execute(statement)
    return user.scalar_one_or_none()
