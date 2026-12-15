from fastapi import APIRouter, Depends

from reflex_common import __version__
from reflex_common.dtos import TaskTypeDto

from ..dependencies import get_task_service
from ..services import TaskService

router = APIRouter(prefix="/api", tags=["tasks"])


@router.get("/tasks", response_model=list[TaskTypeDto])
def list_tasks(service: TaskService = Depends(get_task_service)):
    """Task types and their difficulty levels (public)."""
    return service.list()


@router.get("/health")
def health():
    return {"status": "ok", "version": __version__}
