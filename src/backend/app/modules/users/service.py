from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import (
    DUMMY_HASH,
    create_access_token,
    hash_password,
    password_needs_rehash,
    verify_password,
)
from app.database.models import Usuario
from app.modules.users import repository
from app.modules.users.schemas import CadastroIn, LoginIn


class EmailJaCadastrado(Exception):
    pass


class CredenciaisInvalidas(Exception):
    pass


def cadastrar(db: Session, dados: CadastroIn) -> Usuario:
    if repository.buscar_por_email(db, dados.email):
        raise EmailJaCadastrado()
    try:
        return repository.criar(
            db,
            nome=dados.nome,
            email=dados.email,
            senha_hash=hash_password(dados.senha),
        )
    except IntegrityError:
        # Corrida: duas requisições com o mesmo e-mail ao mesmo tempo.
        db.rollback()
        raise EmailJaCadastrado()


def autenticar(db: Session, dados: LoginIn) -> str:
    usuario = repository.buscar_por_email(db, dados.email)

    if usuario is None:
        # Gasta o mesmo tempo de uma verificação real (evita timing attack).
        verify_password(dados.senha, DUMMY_HASH)
        raise CredenciaisInvalidas()

    if not verify_password(dados.senha, usuario.senha_hash) or not usuario.ativo:
        raise CredenciaisInvalidas()

    # Atualiza o hash se os parâmetros do Argon2 foram reforçados.
    if password_needs_rehash(usuario.senha_hash):
        usuario.senha_hash = hash_password(dados.senha)
        db.commit()

    return create_access_token(str(usuario.id))
