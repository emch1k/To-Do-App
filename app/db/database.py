import asyncio
import os

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session

engine = create_engine(
    os.getenv("DATABASE_URL", "sqlite:///todo.db"),
    connect_args={"check_same_thread": False, "timeout": 10},
)


class Base(DeclarativeBase):
    pass


@event.listens_for(engine, "connect")
def enable_constraints(connection, _):
    connection.execute("PRAGMA foreign_keys=ON")


def migrate():
    command.upgrade(Config("alembic.ini"), "head")


def transaction(action, *args):
    with Session(engine, expire_on_commit=False) as db, db.begin():
        return action(db, *args)


async def run(action, *args):
    # Весь запрос к SQLite выполняется в одном потоке со своей сессией.
    return await asyncio.to_thread(transaction, action, *args)
