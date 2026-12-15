from statistics import median

from sqlalchemy import select

from app.models.tables import Task


def estimate(db, user_id, category_id):
    history = select(Task.completed_at - Task.created_at).where(
        Task.user_id == user_id, Task.completed_at.is_not(None)
    )
    if category_id is not None:
        history = history.where(Task.category_id == category_id)
    durations = db.scalars(history.order_by(Task.completed_at.desc(), Task.id.desc())
                           .limit(50)).all()
    return {
        "sample_size": len(durations),
        "estimated_seconds": median(durations) if durations else None,
    }
