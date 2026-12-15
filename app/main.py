import asyncio
import os
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI

from app.api import auth, tasks
from app.db.database import migrate
from app.services.reminders import watch


@asynccontextmanager
async def lifespan(app):
    await asyncio.to_thread(migrate)
    url = os.getenv("REDIS_URL")
    if not url:
        yield
        return

    worker = asyncio.create_task(watch(url))
    try:
        yield
    finally:
        worker.cancel()
        with suppress(asyncio.CancelledError):
            await worker


app = FastAPI(title="To-Do App", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(tasks.router)


@app.get("/health")
async def health():
    return {"status": "ok"}
