from fastapi import FastAPI

from app.database import models  # noqa: F401  (registra as tabelas)
from app.database.connection import Base, engine
from app.modules.users.router import router as auth_router

# Para desenvolvimento. Em produção, use Alembic para migrações.
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Finanças Inteligentes")
app.include_router(auth_router)
