import secrets
from time import time

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.core.security import digest, matches, password_hash
from app.models.tables import Token, User


def register(db, data):
    user = User(
        login=data.login.lower(),
        first_name=data.first_name,
        last_name=data.last_name,
        password_hash=password_hash(data.password),
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        raise HTTPException(409, "Логин занят") from None
    return {"id": user.id, "login": user.login}


def issue_tokens(db, user_id):
    tokens = {"token_type": "bearer"}
    for kind, lifetime in [("access", 900), ("refresh", 604800)]:
        value = secrets.token_urlsafe(32)
        db.add(Token(
            digest=digest(value),
            user_id=user_id,
            refresh=kind == "refresh",
            expires_at=int(time()) + lifetime,
        ))
        tokens[f"{kind}_token"] = value
    return tokens


def login(db, data):
    user = db.scalar(select(User).where(User.login == data.login.lower()))
    if not user or not matches(data.password, user.password_hash):
        raise HTTPException(401, "Неверный логин или пароль")
    return issue_tokens(db, user.id)


def authenticate(db, value):
    token = db.get(Token, digest(value))
    if not token or token.refresh or token.expires_at <= time():
        raise HTTPException(401, "Войдите заново")
    return token.user_id


def refresh(db, data):
    # DELETE RETURNING не даст двум запросам обменять один токен.
    user_id = db.scalar(delete(Token).where(
        Token.digest == digest(data.refresh_token),
        Token.refresh.is_(True), Token.expires_at > time(),
    ).returning(Token.user_id))
    if user_id is None:
        raise HTTPException(401, "Недействительный refresh-токен")
    return issue_tokens(db, user_id)


def change_password(db, user_id, data):
    user = db.get(User, user_id)
    if not matches(data.old_password, user.password_hash):
        raise HTTPException(403, "Неверный пароль")
    if data.old_password == data.new_password:
        raise HTTPException(422, "Выберите другой пароль")
    user.password_hash = password_hash(data.new_password)
    db.execute(delete(Token).where(Token.user_id == user_id))
