from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.database.connection import make_engine, make_session_factory
from app.modules.extratos.router import router

STATIC = Path(__file__).parent / "static"


def create_app(settings=None, engine=None):
    settings = settings or Settings()
    owns_engine = engine is None
    engine = engine if engine is not None else make_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(app):
        yield
        if owns_engine:
            engine.dispose()

    application = FastAPI(title="Andrômeda - Importação de extratos", lifespan=lifespan)
    application.state.settings = settings
    application.state.session_factory = make_session_factory(engine)
    application.include_router(router)
    application.mount("/static", StaticFiles(directory=STATIC), name="static")

    @application.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, error: SQLAlchemyError):
        return JSONResponse(
            status_code=503,
            content={
                "detail": "Banco indisponível ou não inicializado. Verifique a configuração MySQL."
            },
        )

    @application.exception_handler(RequestValidationError)
    async def validation_error(request: Request, error: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content={
                "detail": [
                    {"campo": ".".join(map(str, item["loc"])), "mensagem": item["msg"]}
                    for item in error.errors()
                ]
            },
        )

    @application.get("/", include_in_schema=False)
    def index():
        return RedirectResponse("/static/index.html")

    @application.get("/api/status", tags=["status"])
    def database_status():
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
                tables = set(inspect(connection).get_table_names())
            ready = {"importacoes_extrato", "transacoes"}.issubset(tables)
        except SQLAlchemyError:
            ready = False
        return {"banco_disponivel": ready}

    @application.get("/health", tags=["status"])
    def health():
        return {"status": "ok", "service": "andromeda-extratos"}

    return application


app = create_app()
