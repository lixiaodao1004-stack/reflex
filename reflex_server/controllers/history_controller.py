from fastapi import APIRouter, Depends, Query

from reflex_common.dtos import ComparisonDto, ProgressDto, TaskOverviewDto
from reflex_common.enums import Difficulty, Modality, TaskType

from ..dependencies import (get_comparison_service, get_current_user,
                            get_history_service)
from ..models import User
from ..services import ComparisonService, HistoryService

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("/progress", response_model=ProgressDto)
def progress(task_type: TaskType, difficulty: Difficulty | None = None, modality: Modality | None = None,
             limit: int = Query(200, ge=1, le=1000),
             user: User = Depends(get_current_user),
             service: HistoryService = Depends(get_history_service)):
    return service.progress(user.id, task_type, difficulty and difficulty.value,
                            modality and modality.value, limit)


@router.get("/compare", response_model=ComparisonDto)
def compare(a: str, b: str, user: User = Depends(get_current_user),
            service: ComparisonService = Depends(get_comparison_service)):
    return service.compare(user.id, a, b)


@router.get("/overview", response_model=list[TaskOverviewDto])
def overview(user: User = Depends(get_current_user),
             service: HistoryService = Depends(get_history_service)):
    return service.overview(user.id)
