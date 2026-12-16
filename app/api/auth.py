from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.db.database import run
from app.schemas.accounts import (
    ChangePassword, Credentials, Refresh, Registration,
)
from app.services import accounts

router = APIRouter(prefix="/auth", tags=["Авторизация"])
bearer = HTTPBearer(auto_error=False)


async def current_user(
    auth: HTTPAuthorizationCredentials | None = Depends(bearer),
):
    if not auth:
        raise HTTPException(401, "Требуется токен")
    return await run(accounts.authenticate, auth.credentials)


UserId = Annotated[int, Depends(current_user)]


@router.post("/register", status_code=201)
async def register(data: Registration):
    return await run(accounts.register, data)


@router.post("/login")
async def login(data: Credentials):
    return await run(accounts.login, data)


@router.post("/refresh")
async def refresh(data: Refresh):
    return await run(accounts.refresh, data)


@router.patch("/password", status_code=204)
async def change_password(data: ChangePassword, user_id: UserId):
    await run(accounts.change_password, user_id, data)
