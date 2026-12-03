from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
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
        return FileResponse(STATIC / "index.html")

    @application.get("/health", tags=["status"])
    def health():
        return {"status": "ok"}

    return application


app = create_app()
