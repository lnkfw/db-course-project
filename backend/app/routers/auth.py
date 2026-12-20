import secrets
from ..services.images import check_images
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from starlette.concurrency import run_in_threadpool

from ..schemas.user import ProfileResponse, ProfileUpdate, TokenResponse, UserLogin, UserRegister, UserResponse
from ..storage import credentials, profiles, user_ids, users

router = APIRouter(tags=["Аккаунт"])
passwords = PasswordHash.recommended()
bearer = HTTPBearer(auto_error=False)
# Ключ меняется при каждом запуске вместе с временным хранилищем.
key = secrets.token_bytes(32)


def token(user_id: int) -> TokenResponse:
    expires = datetime.now(timezone.utc) + timedelta(hours=8)
    value = jwt.encode({"sub": str(user_id), "exp": expires}, key, algorithm="HS256")
    return TokenResponse(access_token=value)


async def current_user(auth: HTTPAuthorizationCredentials | None = Depends(bearer)) -> int:
    if auth:
        try:
            payload = jwt.decode(auth.credentials, key, algorithms=["HS256"],
                                 options={"require": ["sub", "exp"]})
            user = users.get(int(payload["sub"]))
            if user and user.is_active:
                return user.user_id
        except (jwt.InvalidTokenError, ValueError):
            pass
    raise HTTPException(401, "Войдите в аккаунт", headers={"WWW-Authenticate": "Bearer"})


@router.post("/auth/register", status_code=201)
async def register(data: UserRegister) -> TokenResponse:
    name = data.display_name.strip()
    email = data.email.casefold()
    hashed = await run_in_threadpool(passwords.hash, data.password.get_secret_value())
    if email in credentials:
        raise HTTPException(409, "Эта почта уже зарегистрирована")
    uid = next(user_ids)
    users[uid] = UserResponse(user_id=uid, email=data.email, is_active=True,
                              created_at=datetime.now(timezone.utc))
    profiles[uid] = ProfileResponse(user_id=uid, display_name=name, updated_at=datetime.now(timezone.utc))
    credentials[email] = (uid, hashed)
    return token(uid)


@router.post("/auth/login")
async def login(data: UserLogin) -> TokenResponse:
    entry = credentials.get(data.email.casefold())
    if not entry or not await run_in_threadpool(passwords.verify, data.password.get_secret_value(), entry[1]):
        raise HTTPException(401, "Неверная почта или пароль")
    uid = entry[0]
    if not users[uid].is_active:
        raise HTTPException(403, "Аккаунт неактивен")
    return token(uid)


@router.get("/users/me")
async def me(uid: int = Depends(current_user)) -> ProfileResponse:
    return profiles[uid]


@router.patch("/users/me")
async def update_profile(data: ProfileUpdate, uid: int = Depends(current_user)) -> ProfileResponse:
    changes = data.model_dump(exclude_unset=True)
    if not changes or changes.get("display_name", "") is None:
        raise HTTPException(422, "Укажите данные профиля. Имя нельзя удалить.")
    for key in ("phone", "city"):
        if changes.get(key) == "":
            changes[key] = None
    if changes.get("avatar_url") is not None:
        check_images([changes["avatar_url"]], uid)
    phone = changes.get("phone")
    if phone and any(p.phone == phone and p.user_id != uid for p in profiles.values()):
        raise HTTPException(409, "Этот номер телефона уже используется")
    changes["updated_at"] = datetime.now(timezone.utc)
    profiles[uid] = ProfileResponse(**{**profiles[uid].model_dump(), **changes})
    return profiles[uid]
