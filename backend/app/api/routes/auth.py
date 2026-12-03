import os
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_db, get_current_user
from app.models.ops import User
from app.schemas.auth import (
    RegisterRequest,
    LoginRequest,
    UserResponse,
)
from app.services.auth import (
    register_user,
    authenticate_user,
    EmailAlreadyRegistered,
    InvalidCredentials,
    AccountLocked,
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)

ACCESS_TOKEN_COOKIE = "finapp_access_token"
ACCESS_TOKEN_EXPIRE_SECONDS = 30 * 60

COOKIE_SECURE = (
    os.getenv("COOKIE_SECURE", "false").lower() == "true"
)


# Cadastro
@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: RegisterRequest,
    db: Annotated[Session, Depends(get_db)],
):
    try:
        user = register_user(
            db=db,
            email=str(payload.email),
            password=payload.password,
            consent_training=payload.consent_training,
        )

        return user

    except EmailAlreadyRegistered:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered.",
        )


# Login
@router.post(
    "/login",
    response_model=UserResponse,
)
def login(
    payload: LoginRequest,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
):
    try:
        user, access_token = authenticate_user(
            db=db,
            email=str(payload.email),
            password=payload.password,
        )

        response.set_cookie(
            key=ACCESS_TOKEN_COOKIE,
            value=access_token,
            max_age=ACCESS_TOKEN_EXPIRE_SECONDS,
            httponly=True,
            secure=COOKIE_SECURE,
            samesite="lax",
            path="/",
        )

        return user

    except InvalidCredentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    except AccountLocked:
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Account temporarily locked. Try again later.",
        )


# Logout
@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
)
def logout(response: Response):
    response.delete_cookie(
        key=ACCESS_TOKEN_COOKIE,
        path="/",
    )


# Usuário autenticado
@router.get(
    "/me",
    response_model=UserResponse,
)
def get_me(
    current_user: Annotated[User, Depends(get_current_user)],
):
    return current_user