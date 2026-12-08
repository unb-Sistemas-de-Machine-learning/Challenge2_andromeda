from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.database.connection import get_db
from app.database.models import Usuario
from app.modules.users import repository

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Usuario:
    erro = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Não autenticado.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise erro

    sub = decode_access_token(credentials.credentials)
    if sub is None or not sub.isdigit():
        raise erro

    usuario = repository.buscar_por_id(db, int(sub))
    if usuario is None or not usuario.ativo:
        raise erro
    return usuario
