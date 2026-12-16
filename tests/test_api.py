import tempfile
import unittest
from pathlib import Path

import httpx
from sqlalchemy import create_engine, event

from app.db import database
from app.main import app


class ApiTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        old = database.engine
        self.addCleanup(setattr, database, "engine", old)
        path = Path(folder.name) / "test.db"
        database.engine = create_engine(f"sqlite:///{path}")
        event.listen(database.engine, "connect", database.enable_constraints)
        self.addCleanup(database.engine.dispose)
        database.migrate()
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        )
        self.addAsyncCleanup(self.client.aclose)
        self.tokens = await self.signup("nikita")

    async def signup(self, login):
        data = {"login": login, "password": "example123"}
        response = await self.client.post(
            "/auth/register",
            json=dict(data, first_name="Иван", last_name="Ем")
        )
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("password_hash", response.json())
        tokens = (await self.client.post("/auth/login", json=data)).json()
        access = tokens["access_token"]
        self.client.headers["Authorization"] = f"Bearer {access}"
        return tokens

    async def test_password_and_refresh(self):
        post = self.client.post
        data = {"refresh_token": self.tokens["refresh_token"]}
        new = await post("/auth/refresh", json=data)
        self.assertEqual(new.status_code, 200)
        rejected = await post("/auth/refresh", json=data)
        self.assertEqual(rejected.status_code, 401)
        change = {"old_password": "example123", "new_password": "newpass123"}
        result = await self.client.patch("/auth/password", json=change)
        self.assertEqual(result.status_code, 204)
        data["refresh_token"] = new.json()["refresh_token"]
        rejected = await post("/auth/refresh", json=data)
        self.assertEqual(rejected.status_code, 401)
        for password, code in [("example123", 401), ("newpass123", 200)]:
            data = {"login": "nikita", "password": password}
            response = await post("/auth/login", json=data)
            self.assertEqual(response.status_code, code)

    async def test_registration(self):
        data = dict(login="NIKITA", first_name="А", last_name="Б")
        for password, code in [("short", 422), ("longpass", 409)]:
            data["password"] = password
            result = await self.client.post("/auth/register", json=data)
            self.assertEqual(result.status_code, code)
        self.assertEqual((await self.client.get("/health")).status_code, 200)

    async def request(self, method, url, code=200, **body):
        response = await self.client.request(method, url, json=body or None)
        self.assertEqual(response.status_code, code, response.text)
        if response.content:
            return response.json()

    async def test_categories(self):
        call = self.request
        await call("POST", "/categories", 422, name=" ")
        await call("POST", "/categories", 201, name="Дом")
        await call("POST", "/categories", 409, name=" Дом ")
        await call("PATCH", "/categories/1", name="Работа")
        self.assertEqual(await call("GET", "/categories"),
                         [{"id": 1, "name": "Работа"}])
        await call("POST", "/tasks", 201, title="Письмо", category_id=1)
        await call("DELETE", "/categories/1", 204)
        self.assertIsNone((await call("GET", "/tasks/1"))["category_id"])

    async def test_task_lifecycle(self):
        call = self.request
        task = await call("POST", "/tasks", 201, title="Прочитать статью")
        self.assertFalse(task["done"])
        url = f"/tasks/{task['id']}"
        title = "O'Reilly — SQL"
        await call("PATCH", url, title=title, description="Глава 2")
        self.assertEqual((await call("GET", url))["title"], title)
        for done in [True, True, False]:
            await call("PATCH", url + "/status", done=done)
            task = await call("GET", url)
            self.assertEqual(task["completed_at"] is not None, done)
        await call("DELETE", url, 204)
        await call("GET", url, 404)

    async def test_deadline_in_utc(self):
        call = self.request
        deadline = "2700-01-01T00:00:00Z"
        task = await call("POST", "/tasks", 201, title="А", due_at=deadline)
        self.assertEqual(task["due_at"], deadline)
        url = f"/tasks/{task['id']}"
        self.assertEqual((await call("GET", url))["due_at"], deadline)
        await call("PATCH", url, due_at="2700-01-02T01:00:00+03:00")
        rows = await call("GET", "/tasks")
        self.assertEqual(rows[0]["due_at"], "2700-01-01T22:00:00Z")
        cleared = await call("PATCH", url, due_at=None)
        self.assertIsNone(cleared["due_at"])

    async def test_filters_and_order(self):
        call = self.request
        await call("POST", "/categories", 201, name="Учёба")
        await call("POST", "/tasks", 201, title="А", priority=1, category_id=1)
        await call("POST", "/tasks", 201, title="Б", priority=5,
                   due_at="2030-01-02T10:00:00+03:00")
        await call("POST", "/tasks", 201, title="В", category_id=1,
                   due_at="2030-01-01T10:00:00Z")
        await call("PATCH", "/tasks/1/status", done=True)
        for query, ids in [
            ("sort=priority", [2, 3, 1]), ("sort=due_at", [3, 2, 1]),
            ("done=false&category_id=1", [3]), ("done=true", [1]),
            ("sort=priority&limit=1&offset=1", [3]), ("offset=10", []),
        ]:
            rows = await call("GET", "/tasks?" + query)
            self.assertEqual([row["id"] for row in rows], ids)

    async def test_access(self):
        call = self.request
        await call("POST", "/categories", 201, name="Личное")
        await call("POST", "/tasks", 201, title="Купить чай")
        await self.signup("other")
        self.assertEqual(await call("GET", "/tasks"), [])
        self.assertEqual(await call("GET", "/categories"), [])
        await call("GET", "/tasks/1", 404)
        await call("PATCH", "/tasks/1", 404, priority=5)
        await call("PATCH", "/tasks/1/status", 404, done=True)
        await call("DELETE", "/tasks/1", 404)
        await call("POST", "/tasks", 404, title="Тест", category_id=1)
        await call("DELETE", "/categories/1", 404)
        self.client.headers.clear()
        await call("GET", "/tasks", 401)
        token = self.tokens["refresh_token"]
        self.client.headers["Authorization"] = "Bearer " + token
        await call("GET", "/tasks", 401)

    async def test_validation(self):
        call = self.request
        for query in ["limit=0", "limit=101", "offset=-1", "sort=unknown"]:
            await call("GET", "/tasks?" + query, 422)
        for data in [
            {"title": " "}, {"title": "A" * 201}, {"priority": 6},
            {"priority": True}, {"user_id": 1}, {"due_at": "2027-01-01"},
        ]:
            await call("POST", "/tasks", 422, **({"title": "A"} | data))
        await call("POST", "/tasks", 201, title="A" * 200)
        await call("PATCH", "/tasks/1", 422, title=None)
        await call("PATCH", "/tasks/1/status", 422, done="yes")
        await call("GET", "/tasks/0", 422)

    async def test_forecast(self):
        from unittest.mock import patch

        call = self.request
        forecast = await call("GET", "/forecast")
        self.assertIsNone(forecast["estimated_seconds"])
        await call("POST", "/categories", 201, name="Проект")
        with patch("app.services.tasks.time") as clock:
            for i, seconds in enumerate([10, 30, 5000], start=1):
                clock.return_value = 1700000000
                await call("POST", "/tasks", 201, title=str(i), category_id=1)
                clock.return_value += seconds
                await call("PATCH", f"/tasks/{i}/status", done=True)
        self.assertEqual(await call("GET", "/forecast?category_id=1"),
                         {"sample_size": 3, "estimated_seconds": 30})
        await self.signup("another")
        self.assertEqual((await call("GET", "/forecast"))["sample_size"], 0)

    async def test_reminder_window(self):
        from unittest.mock import AsyncMock

        from app.services.reminders import notify

        redis = AsyncMock()
        redis.set.side_effect = [True, False]
        call = self.request
        await call("POST", "/tasks", 201, title="Проверка",
                   due_at="2030-01-01T00:00:00Z")
        deadline = 1893456000
        await notify(redis, deadline - 901)
        redis.set.assert_not_awaited()
        await notify(redis, deadline - 900)
        redis.set.assert_awaited_once_with(
            f"reminder:1:1:{deadline}", "1", nx=True, ex=901
        )
        await notify(redis, deadline - 885)
        await call("PATCH", "/tasks/1/status", done=True)
        await notify(redis, deadline)
        self.assertEqual(redis.set.await_count, 2)
        redis.publish.assert_awaited_once()

    async def test_invalid_password_change_and_expired_access(self):
        from unittest.mock import patch

        call = self.request
        await call("PATCH", "/auth/password", 403,
                   old_password="notright", new_password="different")
        await call("PATCH", "/auth/password", 422,
                   old_password="example123", new_password="example123")
        with patch("app.services.accounts.time", return_value=10**11):
            await call("GET", "/tasks", 401)
            await call("POST", "/auth/refresh", 401,
                       refresh_token=self.tokens["refresh_token"])
