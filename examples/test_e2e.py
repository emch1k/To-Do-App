"""Запускайте только на отдельном тестовом экземпляре сервиса."""
import os
import unittest
from uuid import uuid4

import httpx


class EndToEnd(unittest.TestCase):
    def test_from_signup_to_deleted_task(self):
        with self.open_client() as client:
            credentials = {"login": uuid4().hex, "password": uuid4().hex}
            profile = dict(credentials, first_name="Тест", last_name="Тестов")
            result = client.post("/auth/register", json=profile)
            self.assertEqual(result.status_code, 201)
            token = client.post("/auth/login", json=credentials).json()
            client.headers["Authorization"] = "Bearer " + token["access_token"]
            category = client.post("/categories", json={"name": "Дом"}).json()
            data = {"title": "Купить молоко", "category_id": category["id"]}
            task = client.post("/tasks", json=data).json()
            url = f"/tasks/{task['id']}"
            result = client.patch(url + "/status", json={"done": True})
            result.raise_for_status()
            rows = client.get("/tasks?done=true").json()
            self.assertEqual([row["id"] for row in rows], [task["id"]])
            self.assertIsNotNone(rows[0]["completed_at"])
            self.assertEqual(client.delete(url).status_code, 204)
            self.assertEqual(client.get(url).status_code, 404)
            client.delete(f"/categories/{category['id']}").raise_for_status()

    def open_client(self):
        if url := os.getenv("E2E_URL"):
            return httpx.Client(base_url=url)

        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        from fastapi.testclient import TestClient
        from sqlalchemy import create_engine, event

        from app.db import database
        from app.main import app

        folder = self.enterContext(TemporaryDirectory())
        engine = create_engine(f"sqlite:///{Path(folder) / 'e2e.db'}")
        event.listen(engine, "connect", database.enable_constraints)
        self.addCleanup(engine.dispose)
        self.enterContext(patch.object(database, "engine", engine))
        return TestClient(app)
