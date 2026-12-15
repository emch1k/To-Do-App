# To-Do App

Асинхронный REST API на FastAPI для личных задач.

Из корня проекта запустите `docker compose up --build`.
Откройте [Swagger UI](http://127.0.0.1:8000/docs) или
[проверку сервиса](http://127.0.0.1:8000/health).
При старте Alembic создаёт локальную базу SQLite и применяет миграции.
Команда `docker compose down` останавливает сервис и сохраняет том с данными.
