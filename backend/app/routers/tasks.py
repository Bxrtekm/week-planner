from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Task
from app.schemas import merge_patch
from app.schemas.tasks import TaskCreate, TaskRead, TaskUpdate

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
    task = Task(**payload.model_dump())
    db.add(task)
    db.commit()
    return task


@router.patch("/{task_id}", response_model=TaskRead)
def update_task(task_id: int, payload: TaskUpdate, db: Session = Depends(get_db)):
    task = _get_or_404(db, task_id)
    merged = merge_patch(TaskCreate, TaskRead.model_validate(task), payload)
    for field, value in merged.model_dump().items():
        setattr(task, field, value)
    db.commit()
    return task


@router.delete("/{task_id}", status_code=204)
def delete_task(task_id: int, db: Session = Depends(get_db)):
    db.delete(_get_or_404(db, task_id))
    db.commit()
    return Response(status_code=204)
