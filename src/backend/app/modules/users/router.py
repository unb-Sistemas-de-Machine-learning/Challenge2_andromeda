from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import Usuario
from app.modules.users import service
from app.modules.users.dependencies import get_current_user
from app.modules.users.schemas import CadastroIn, LoginIn, TokenOut, UsuarioOut

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/cadastro", response_model=UsuarioOut, status_code=status.HTTP_201_CREATED)
def cadastro(dados: CadastroIn, db: Session = Depends(get_db)):
    try:
        return service.cadastrar(db, dados)
    except service.EmailJaCadastrado:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Não foi possível concluir o cadastro com esses dados.",
        )


@router.post("/login", response_model=TokenOut)
def login(dados: LoginIn, db: Session = Depends(get_db)):
    try:
        token = service.autenticar(db, dados)
    except service.CredenciaisInvalidas:
        # Mesma mensagem para e-mail inexistente, senha errada ou conta inativa.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha inválidos.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenOut(access_token=token)


@router.get("/me", response_model=UsuarioOut)
def me(usuario: Usuario = Depends(get_current_user)):
    return usuario
