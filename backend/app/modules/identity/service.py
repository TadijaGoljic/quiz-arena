import uuid
from datetime import datetime, timezone

import jwt
from fastapi import HTTPException, status
from sqlalchemy import select, or_, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.identity.models import User, RefreshToken
from app.modules.identity.schemas import UserRegisterRequest, TokenResponse, UserResponse, UserLoginRequest
from app.modules.identity.security import hash_password, create_access_token, verify_password, hash_refresh_token, \
    decode_refresh_token_payload, create_refresh_token


async def register_user(db: AsyncSession, payload: UserRegisterRequest) -> TokenResponse:
    try:
        normalized_email = payload.email.lower()
        statement = select(User).where(
            or_(User.email == normalized_email, User.username == payload.username)
        )
        existing_users = (await db.execute(statement)).scalars().all()

        if existing_users:
            if any(existing_user.email == normalized_email for existing_user in existing_users):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail='This email is already taken.',
                )
            else:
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
        await db.flush()

        access_token = create_access_token(user.id)
        refresh_token = create_refresh_token(user.id)

        await store_refresh_token(db, user.id, refresh_token)

        await db.commit()
        await db.refresh(user)

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            user=UserResponse.model_validate(user)
        )

    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail='Email or username is already taken.',
        )
    except Exception:
        await db.rollback()
        raise


async def authenticate_user(db: AsyncSession, payload: UserLoginRequest) -> TokenResponse:
    try:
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

        access_token = create_access_token(user.id)
        refresh_token = create_refresh_token(user.id)
        await store_refresh_token(db, user.id, refresh_token)

        response = TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            user=UserResponse.model_validate(user)
        )
        await db.commit()
        return response

    except Exception:
        await db.rollback()
        raise


async def get_user_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    statement = select(User).where(User.id == user_id)
    user = await db.execute(statement)
    return user.scalar_one_or_none()


async def store_refresh_token(db: AsyncSession, user_id: uuid.UUID, refresh_token: str) -> None:
    """ The caller is responsible for committing the transaction. """
    token_hash = hash_refresh_token(refresh_token)

    decoded_refresh_token = decode_refresh_token_payload(refresh_token)
    expires_at = datetime.fromtimestamp(decoded_refresh_token['exp'])

    token = RefreshToken(
        user_id=user_id,
        expires_at=expires_at,
        token_hash=token_hash,
    )

    db.add(token)


def invalid_refresh_token() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail='Invalid refresh token.',
        headers={'WWW-Authenticate': 'Bearer'},
    )


async def refresh_tokens(db: AsyncSession, token: str) -> TokenResponse:
    try:
        decode_refresh_token_payload(token)
    except jwt.PyJWTError:
        raise invalid_refresh_token()

    statement = (
        select(RefreshToken)
        .where(RefreshToken.token_hash == hash_refresh_token(token))
        .with_for_update()
    )
    stored = (await db.execute(statement)).scalar_one_or_none()

    if stored is None:
        raise invalid_refresh_token()

    now = datetime.now(timezone.utc)

    if stored.revoked_at is not None:
        await db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.user_id == stored.user_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        await db.commit()
        raise invalid_refresh_token()

    user = await get_user_by_id(db, stored.user_id)
    if user is None or not user.is_active:
        raise invalid_refresh_token()

    stored.revoked_at = now
    new_refresh_token = create_refresh_token(user.id)
    await store_refresh_token(db, user.id, new_refresh_token)

    response = TokenResponse(
        access_token=create_access_token(user.id),
        refresh_token=new_refresh_token,
        user=UserResponse.model_validate(user),
    )
    await db.commit()
    return response


async def revoke_refresh_token(db: AsyncSession, refresh_token: str) -> None:
    await db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.token_hash == hash_refresh_token(refresh_token),
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=datetime.now(timezone.utc))
    )
    await db.commit()
