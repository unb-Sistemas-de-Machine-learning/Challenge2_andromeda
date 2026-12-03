from fastapi import FastAPI

# Instância principal da aplicação
app = FastAPI(
    title="FinApp API",
    description="API para categorização e análise de extratos bancários.",
    version="0.1.0",
)


# Endpoint para verificar a saúde da aplicação
@app.get("/health")
def health_check():
    return {"status": "ok"}