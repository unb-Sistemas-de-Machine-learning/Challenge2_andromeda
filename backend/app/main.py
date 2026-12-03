from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.auth import router as auth_router


# Instância principal da aplicação
app = FastAPI(
    title="FinApp API",
    description="API para categorização e análise de extratos bancários.",
    version="0.1.0",
)


# Configuração de CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Registro das rotas
app.include_router(auth_router)


# Endpoint de verificação
@app.get("/health")
def health_check():
    return {"status": "ok"}