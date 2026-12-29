import uuid

import jwt
from fastapi import APIRouter, status, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.database import get_db
from app.modules.identity.models import User
from app.modules.identity.schemas import UserRegisterRequest, TokenResponse, UserLoginRequest, UserResponse, \
    RefreshTokenRequest
from app.modules.identity.security import decode_access_token
from app.modules.identity.service import register_user, authenticate_user, get_user_by_id, refresh_tokens, \
    revoke_refresh_token

router = APIRouter(prefix='/auth', tags=['Authentication'])
bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
        db: AsyncSession = Depends(get_db)
) -> User:
    if credentials is None or credentials.scheme.lower() != 'bearer':
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Missing bearer token.',
            headers={'WWW-Authenticate': 'Bearer'},
        )

    try:
        user_id: uuid.UUID = decode_access_token(credentials.credentials)
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Invalid bearer token.',
            headers={'WWW-Authenticate': 'Bearer'},
        )

    user = await get_user_by_id(db, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Inactive or invalid user.',
            headers={'WWW-Authenticate': 'Bearer'},
        )

    return user


@router.post(
    path='/register',
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED
)
async def register(payload: UserRegisterRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    return await register_user(db, payload)


@router.post(
    path='/login',
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK
)
async def login(payload: UserLoginRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    return await authenticate_user(db, payload)


@router.get(
    path='/me',
    response_model=UserResponse,
)
async def read_current_user(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.post('/refresh', response_model=TokenResponse)
async def refresh(payload: RefreshTokenRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    return await refresh_tokens(db, payload.refresh_token)


@router.post('/logout', status_code=status.HTTP_204_NO_CONTENT)
async def logout(payload: RefreshTokenRequest, db: AsyncSession = Depends(get_db)) -> None:
    await revoke_refresh_token(db, payload.refresh_token)
