from fastapi import APIRouter, Depends, status

from reflex_common.dtos import AuthRequest, RegisterRequest, TokenResponse, UserDto

from ..dependencies import get_auth_service, get_current_user
from ..models import User
from ..services import AuthService
from ..services.mappers import user_dto

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, auth: AuthService = Depends(get_auth_service)):
    return auth.register(body.username, body.password, body.email)


@router.post("/login", response_model=TokenResponse)
def login(body: AuthRequest, auth: AuthService = Depends(get_auth_service)):
    return auth.login(body.username, body.password)


@router.get("/me", response_model=UserDto)
def me(user: User = Depends(get_current_user)):
    return user_dto(user)
