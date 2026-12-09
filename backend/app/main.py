from app.api.routes.alerts import router as alerts_router
from app.api.routes.auth import router as auth_router
from app.api.routes.catalog import router as catalog_router
from app.api.routes.imports import router as imports_router
from app.api.routes.profiles import router as profiles_router
from app.api.routes.transactions import router as transactions_router
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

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
app.include_router(imports_router)
app.include_router(catalog_router)
app.include_router(profiles_router)
app.include_router(alerts_router)
app.include_router(transactions_router)


@app.exception_handler(SQLAlchemyError)
async def database_error(request, error):
    return JSONResponse(
        status_code=503, content={"detail": "Banco indisponível ou migrações pendentes."}
    )


# Endpoint de verificação
@app.get("/health")
def health_check():
    return {"status": "ok"}
