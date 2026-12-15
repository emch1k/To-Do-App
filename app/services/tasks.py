from time import time

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models.tables import Category, Task


def owned(db, model, user_id, item_id):
    item = db.scalar(select(model).where(
        model.id == item_id, model.user_id == user_id
    ))
    if item is None:
        raise HTTPException(404, "Запись не найдена")
    return item


def categories(db, user_id):
    query = select(Category).where(Category.user_id == user_id)
    return list(db.scalars(query.order_by(Category.name)))


def save_category(db, user_id, name, category_id=None):
    if category_id is None:
        category = Category(user_id=user_id)
        db.add(category)
    else:
        category = owned(db, Category, user_id, category_id)
    category.name = name
    try:
        db.flush()
    except IntegrityError:
        raise HTTPException(409, "Категория уже существует") from None
    return category


def remove(db, model, user_id, item_id):
    db.delete(owned(db, model, user_id, item_id))


def save_task(db, user_id, data, task_id=None):
    if task_id is None:
        task = Task(user_id=user_id, created_at=int(time()))
    else:
        task = owned(db, Task, user_id, task_id)
    if data.category_id is not None:
        owned(db, Category, user_id, data.category_id)
    fields = data.model_dump(exclude_unset=task_id is not None)
    if data.due_at is not None:
        fields["due_at"] = int(data.due_at.timestamp())
    for key, value in fields.items():
        setattr(task, key, value)
    db.add(task)
    db.flush()
    return task


def set_status(db, user_id, task_id, done):
    task = owned(db, Task, user_id, task_id)
    if task.done != done:
        task.completed_at = int(time()) if done else None
    return task


def list_tasks(db, user_id, done, category_id, sort, limit, offset):
    query = select(Task).where(Task.user_id == user_id)
    if done is not None:
        query = query.where(Task.completed_at.is_not(None) == done)
    if category_id is not None:
        query = query.where(Task.category_id == category_id)
    order = {
        "priority": Task.priority.desc(),
        "due_at": Task.due_at.asc().nulls_last(),
        "created_at": Task.created_at.desc(),
    }
    # Второй ключ удерживает порядок при одинаковых приоритетах.
    query = query.order_by(order[sort], Task.id).limit(limit).offset(offset)
    return list(db.scalars(query))
