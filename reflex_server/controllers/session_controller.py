from fastapi import APIRouter, Depends, Query, Response, status

from reflex_common.dtos import (PageDto, SessionDetailDto, SessionDto,
                                UploadResultDto)
from reflex_common.enums import Difficulty, Modality, TaskType

from ..dependencies import get_current_user, get_session_service
from ..models import User
from ..services import SessionService

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.post("", response_model=UploadResultDto, status_code=status.HTTP_201_CREATED,
             responses={200: {"model": UploadResultDto, "description": "Already stored (idempotent retry)"}})
def upload_session(body: SessionDto, response: Response,
                   user: User = Depends(get_current_user),
                   service: SessionService = Depends(get_session_service)):
    """Save one session. 201 Created for a new id, 200 OK if it was already
    stored, so a client can safely retry after a network failure."""
    result = service.upload(user.id, body)
    if not result.created:
        response.status_code = status.HTTP_200_OK
    return result


@router.get("", response_model=PageDto)
def list_sessions(task_type: TaskType | None = None, difficulty: Difficulty | None = None,
                  modality: Modality | None = None, include_cancelled: bool = False,
                  limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0),
                  user: User = Depends(get_current_user),
                  service: SessionService = Depends(get_session_service)):
    return service.list(user.id, task_type=task_type and task_type.value,
                        difficulty=difficulty and difficulty.value, modality=modality and modality.value,
                        include_cancelled=include_cancelled, limit=limit, offset=offset)


@router.get("/{session_id}", response_model=SessionDetailDto)
def get_session(session_id: str, user: User = Depends(get_current_user),
                service: SessionService = Depends(get_session_service)):
    return service.get_detail(user.id, session_id)


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(session_id: str, user: User = Depends(get_current_user),
                   service: SessionService = Depends(get_session_service)):
    service.delete(user.id, session_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
