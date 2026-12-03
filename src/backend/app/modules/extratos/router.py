from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from .parser import ExtractionError, extract_pdf
from .schemas import ImportacaoIn, ImportacaoOut, PreviewOut
from .service import DuplicateImport, get_import, save_import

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
        raise HTTPException(413, "PDF excede o limite de upload configurado.")
    try:
        return extract_pdf(content, max_pages=settings.max_pdf_pages, reference_year=ano_referencia)
    except ExtractionError as error:
        raise HTTPException(422, str(error)) from None


@router.post("", response_model=ImportacaoOut, status_code=201)
def confirm(payload: ImportacaoIn, db: Session = Depends(get_db)):
    try:
        return save_import(db, payload)
    except DuplicateImport:
        raise HTTPException(
            409, "Este PDF já foi importado. Nenhuma transação foi duplicada."
        ) from None


@router.get("/{import_id}", response_model=ImportacaoOut)
def detail(import_id: int, db: Session = Depends(get_db)):
    batch = get_import(db, import_id)
    if batch is None:
        raise HTTPException(404, "Importação não encontrada.")
    return batch
