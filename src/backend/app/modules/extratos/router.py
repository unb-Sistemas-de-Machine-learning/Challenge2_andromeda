from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response, UploadFile
from sqlalchemy.orm import Session

from .parser import ExtractionError
from .schemas import ImportacaoIn, ImportacaoOut, PreviewOut, ResultadoImportacao
from .service import DuplicateImport, get_import, save_extracted, save_import
from .structured import extract_file

router = APIRouter(prefix="/api/extratos", tags=["extratos"])


def get_db(request: Request):
    with request.app.state.session_factory() as db:
        yield db


@router.post("/preview", response_model=PreviewOut)
def preview(
    request: Request,
    arquivo: UploadFile,
    ano_referencia: Annotated[int | None, Form(ge=1900, le=2100)] = None,
):
    settings = request.app.state.settings
    try:
        content = arquivo.file.read(settings.max_upload_bytes + 1)
    finally:
        arquivo.file.close()
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(413, "Arquivo excede o limite de upload configurado.")
    try:
        return extract_file(
            content,
            arquivo.filename,
            max_pages=settings.max_pdf_pages,
            reference_year=ano_referencia,
        )
    except ExtractionError as error:
        raise HTTPException(422, str(error)) from None


@router.post("/importar", response_model=ResultadoImportacao)
def import_file(
    request: Request,
    response: Response,
    arquivo: UploadFile,
    ano_referencia: Annotated[int | None, Form(ge=1900, le=2100)] = None,
    db: Session = Depends(get_db),
):
    extraction = preview(request, arquivo, ano_referencia)
    if not extraction.importacao_automatica:
        return ResultadoImportacao(status="revisao_necessaria", extracao=extraction)
    try:
        batch = save_extracted(db, extraction)
    except DuplicateImport as error:
        return ResultadoImportacao(
            status="ja_importado", extracao=extraction, importacao=get_import(db, error.import_id)
        )
    response.status_code = 201
    return ResultadoImportacao(status="importado", extracao=extraction, importacao=batch)


@router.post("", response_model=ImportacaoOut, status_code=201)
def confirm(payload: ImportacaoIn, db: Session = Depends(get_db)):
    try:
        return save_import(db, payload)
    except DuplicateImport:
        raise HTTPException(
            409, "Este arquivo já foi importado. Nenhuma transação foi duplicada."
        ) from None


@router.get("/{import_id}", response_model=ImportacaoOut)
def detail(import_id: int, db: Session = Depends(get_db)):
    batch = get_import(db, import_id)
    if batch is None:
        raise HTTPException(404, "Importação não encontrada.")
    return batch
