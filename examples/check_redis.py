"""Проверка напоминания внутри тестового контейнера API."""
import json
import os
from datetime import UTC, datetime, timedelta
from urllib.request import Request, urlopen
from uuid import uuid4

from redis import Redis


def post(path, data, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(
        f"http://127.0.0.1:8000/{path}", json.dumps(data).encode(), headers
    )
    with urlopen(request, timeout=5) as response:
        return json.load(response)


def check_reminder():
    credentials = {"login": uuid4().hex, "password": uuid4().hex}
    profile = dict(credentials, first_name="Тест", last_name="Тестов")
    user_id = post("auth/register", profile)["id"]
    token = post("auth/login", credentials)["access_token"]
    redis = Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)
    with redis, redis.pubsub() as subscriber:
        subscriber.subscribe(f"deadlines:{user_id}")
        ack = subscriber.get_message(timeout=5)
        assert ack and ack["type"] == "subscribe", ack

        due = datetime.now(UTC).replace(microsecond=0) + timedelta(minutes=5)
        data = {"title": "Проверка Redis", "due_at": due.isoformat()}
        task_id = post("tasks", data, token)["id"]
        deadline = int(due.timestamp())
        # Фоновый процесс проверяет сроки каждые 15 секунд.
        event = subscriber.get_message(timeout=35)
        assert event, "Напоминание не получено за 35 секунд"
        assert json.loads(event["data"]) == {
            "task_id": task_id, "due_at": deadline,
        }, event
        ttl = redis.ttl(f"reminder:{user_id}:{task_id}:{deadline}")
        assert 0 < ttl <= 301, ttl


if __name__ == "__main__":
    check_reminder()
