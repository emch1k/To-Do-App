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
            "/auth/register", json=dict(data, first_name="Иван", last_name="Ем")
        )
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("password_hash", response.json())
        tokens = (await self.client.post("/auth/login", json=data)).json()
        self.client.headers["Authorization"] = "Bearer " + tokens["access_token"]
        return tokens

    async def test_password_and_refresh(self):
        post = self.client.post
        data = {"refresh_token": self.tokens["refresh_token"]}
        new = await post("/auth/refresh", json=data)
        self.assertEqual(new.status_code, 200)
        self.assertEqual((await post("/auth/refresh", json=data)).status_code, 401)
        change = {"old_password": "example123", "new_password": "newpass123"}
        result = await self.client.patch("/auth/password", json=change)
        self.assertEqual(result.status_code, 204)
        data["refresh_token"] = new.json()["refresh_token"]
        self.assertEqual((await post("/auth/refresh", json=data)).status_code, 401)
        for password, code in [("example123", 401), ("newpass123", 200)]:
            data = {"login": "nikita", "password": password}
            self.assertEqual((await post("/auth/login", json=data)).status_code, code)

    async def test_registration(self):
        data = dict(login="NIKITA", first_name="А", last_name="Б")
        for password, code in [("short", 422), ("longpass", 409)]:
            data["password"] = password
            result = await self.client.post("/auth/register", json=data)
            self.assertEqual(result.status_code, code)
        self.assertEqual((await self.client.get("/health")).status_code, 200)
