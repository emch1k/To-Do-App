# To-Do App

Асинхронный REST API на FastAPI для управления личными задачами.
Поддерживает категории, фильтрацию, сортировку, напоминания о сроках
и прогноз времени выполнения по истории пользователя.

## Запуск

Требуется Docker с Docker Compose.

```bash
git clone https://github.com/emch1k/To-Do-App.git
cd To-Do-App
docker compose up --build -d
```

Compose запускает API и Redis. При первом запуске Alembic создаёт базу SQLite.
Команда `docker compose down` останавливает сервисы и сохраняет данные.

## Первая задача

В [Swagger UI](http://127.0.0.1:8000/docs) выполните следующие шаги.

1. Зарегистрируйтесь через `POST /auth/register`.
2. Передайте `login` и `password` в `POST /auth/login`.
3. Нажмите **Authorize** и вставьте `access_token` без префикса `Bearer`.
4. Отправьте `{"title":"Купить молоко"}` в `POST /tasks`.

## Тесты

В виртуальном окружении Python 3.13 выполните

```bash
python -m pip install -r requirements-dev.txt
python -m pytest --cov=app
```
