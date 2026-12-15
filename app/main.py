import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import auth, tasks
from app.db.database import migrate


@asynccontextmanager
async def lifespan(app):
    await asyncio.to_thread(migrate)
    yield


app = FastAPI(title="To-Do App", lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ok"}
app.include_router(auth.router)
app.include_router(tasks.router)
