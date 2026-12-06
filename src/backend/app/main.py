from fastapi import FastAPI

from app.database import models  # noqa: F401 (registra as tabelas para Alembic)
from app.modules.users.router import router as auth_router
from app.modules.profiles.router import router as profiles_router


app = FastAPI(title="Finanças Inteligentes")
app.include_router(auth_router)
app.include_router(profiles_router)
