from typing import Annotated, Literal

from fastapi import APIRouter, Path, Query

from app.api.auth import UserId
from app.db.database import run
from app.models.tables import Category, Task
from app.schemas.tasks import (
    CategoryIn, CategoryOut, Status, TaskIn, TaskOut, TaskPatch,
)
from app.services import forecast, tasks

router = APIRouter()
ItemId = Annotated[int, Path(gt=0, le=2**63 - 1)]


@router.get("/categories", response_model=list[CategoryOut])
async def list_categories(user_id: UserId):
    return await run(tasks.categories, user_id)


@router.post("/categories", status_code=201, response_model=CategoryOut)
async def create_category(data: CategoryIn, user_id: UserId):
    return await run(tasks.save_category, user_id, data.name)


@router.patch("/categories/{category_id}", response_model=CategoryOut)
async def rename_category(
    category_id: ItemId, data: CategoryIn, user_id: UserId,
):
    return await run(tasks.save_category, user_id, data.name, category_id)


@router.delete("/categories/{category_id}", status_code=204)
async def delete_category(category_id: ItemId, user_id: UserId):
    await run(tasks.remove, Category, user_id, category_id)


@router.get("/tasks", response_model=list[TaskOut])
async def list_tasks(
    user_id: UserId,
    done: bool | None = None,
    category_id: int | None = Query(None, gt=0, le=2**63 - 1),
    sort: Literal["priority", "due_at", "created_at"] = "created_at",
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0, le=2**63 - 1),
):
    return await run(
        tasks.list_tasks, user_id, done, category_id, sort, limit, offset
    )


@router.post("/tasks", status_code=201, response_model=TaskOut)
async def create_task(data: TaskIn, user_id: UserId):
    return await run(tasks.save_task, user_id, data)


@router.get("/tasks/{task_id}", response_model=TaskOut)
async def get_task(task_id: ItemId, user_id: UserId):
    return await run(tasks.owned, Task, user_id, task_id)


@router.patch("/tasks/{task_id}", response_model=TaskOut)
async def edit_task(task_id: ItemId, data: TaskPatch, user_id: UserId):
    return await run(tasks.save_task, user_id, data, task_id)


@router.patch("/tasks/{task_id}/status", response_model=TaskOut)
async def change_status(task_id: ItemId, data: Status, user_id: UserId):
    return await run(tasks.set_status, user_id, task_id, data.done)


@router.delete("/tasks/{task_id}", status_code=204)
async def delete_task(task_id: ItemId, user_id: UserId):
    await run(tasks.remove, Task, user_id, task_id)


@router.get("/forecast")
async def forecast_duration(
    user_id: UserId,
    category_id: int | None = Query(None, gt=0, le=2**63 - 1),
):
    return await run(forecast.estimate, user_id, category_id)
