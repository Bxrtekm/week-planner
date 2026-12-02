from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Task
from app.schemas.tasks import TaskCreate, TaskRead, TaskUpdate
from app.services import plan_changes

router = APIRouter(prefix="/tasks", tags=["tasks"])


def _get_or_404(db: Session, task_id: int) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Nie znaleziono zadania")
    return task


@router.get("", response_model=list[TaskRead])
def list_tasks(
    status: Literal["todo", "done"] | None = None, db: Session = Depends(get_db)
):
    query = select(Task).order_by(Task.id)
    if status is not None:
        query = query.where(Task.status == status)
    return db.scalars(query).all()


@router.post("", response_model=TaskRead, status_code=201)
def create_task(payload: TaskCreate, db: Session = Depends(get_db)):
    task = plan_changes.create_task(db, payload)
    db.commit()
    return task


@router.patch("/{task_id}", response_model=TaskRead)
def update_task(task_id: int, payload: TaskUpdate, db: Session = Depends(get_db)):
    task = _get_or_404(db, task_id)
    plan_changes.update_task(db, task, payload)
    db.commit()
    return task


@router.delete("/{task_id}", status_code=204)
def delete_task(task_id: int, db: Session = Depends(get_db)):
    plan_changes.delete_task(db, _get_or_404(db, task_id))
    db.commit()
    return Response(status_code=204)
