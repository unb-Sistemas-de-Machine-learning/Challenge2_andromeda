from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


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


# Endpoint de verificação
@app.get("/health")
def health_check():
    return {"status": "ok"}