import hashlib
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

password_hash = PasswordHash.recommended()


def hash_password(plain_password: str) -> str:
    return password_hash.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_hash.verify(plain_password, hashed_password)


def create_access_token(subject: uuid.UUID) -> str:
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {
        'sub': str(subject),
        'exp': expires_at,
        'iat': now,
    }
    return jwt.encode(
        payload=payload,
        key=settings.jwt_access_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> uuid.UUID:
    payload = jwt.decode(
        jwt=token,
        key=settings.jwt_access_secret_key,
        algorithms=[settings.jwt_algorithm],
    )
    raw_sub = payload.get('sub')
    if not raw_sub:
        raise jwt.InvalidTokenError('Missing subject claim')
    return uuid.UUID(raw_sub)


def create_refresh_token(subject: uuid.UUID) -> str:
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=settings.refresh_token_expire_days)
    payload = {
        'sub': str(subject),
        'type': 'refresh',
        'jti': str(uuid.uuid4()),
        'exp': expires_at,
        'iat': now,
    }
    return jwt.encode(
        payload=payload,
        key=settings.jwt_refresh_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def decode_refresh_token_payload(token: str) -> dict[str, Any]:
    payload = jwt.decode(
        jwt=token,
        key=settings.jwt_refresh_secret_key,
        algorithms=[settings.jwt_algorithm],
    )

    if payload.get('type') != 'refresh':
        raise jwt.InvalidTokenError('Invalid token type')

    raw_sub = payload.get('sub')
    if not raw_sub:
        raise jwt.InvalidTokenError('Missing subject claim')

    return payload


def decode_refresh_token(token: str) -> uuid.UUID:
    payload = decode_refresh_token_payload(token)
    return uuid.UUID(payload.get('sub'))


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode('utf-8')).hexdigest()
