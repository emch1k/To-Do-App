"""Публикация напоминаний для подписчиков внутри сети Compose."""
import asyncio
import json
import logging
from time import time

from sqlalchemy import select

from app.db.database import run
from app.models.tables import Task

logger = logging.getLogger(__name__)


def upcoming(db, now):
    query = select(Task.id, Task.user_id, Task.due_at).where(
        Task.completed_at.is_(None), Task.due_at.between(now, now + 900)
    )
    return db.execute(query).all()


async def notify(redis, now):
    for task_id, user_id, deadline in await run(upcoming, now):
        # При переносе срока меняется ключ, и напоминание сработает снова.
        key = f"reminder:{user_id}:{task_id}:{deadline}"
        if await redis.set(key, "1", nx=True, ex=deadline - now + 1):
            payload = json.dumps({"task_id": task_id, "due_at": deadline})
            await redis.publish(f"deadlines:{user_id}", payload)


async def watch(url):
    from redis.asyncio import Redis
    from redis.exceptions import RedisError

    async with Redis.from_url(url, socket_timeout=3) as redis:
        while True:
            try:
                await notify(redis, int(time()))
            except RedisError:
                logger.warning("Redis недоступен, повтор через 15 секунд")
            await asyncio.sleep(15)
