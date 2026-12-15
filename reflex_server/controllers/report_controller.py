from fastapi import APIRouter, Depends

from reflex_common.dtos import ReportDto

from ..dependencies import get_current_user, get_report_service
from ..models import User
from ..services import ReportService

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/{session_id}", response_model=ReportDto)
def get_report(session_id: str, user: User = Depends(get_current_user),
               service: ReportService = Depends(get_report_service)):
    return service.get_for_user(user.id, session_id)
