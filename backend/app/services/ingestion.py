"""Authenticated Bronze ingest. No parsing or Silver/Gold writes from the API."""

import hashlib
import os
from pathlib import Path
from uuid import uuid4

import httpx
from app.models.ops import ImportRecord
from botocore.exceptions import ClientError
from fastapi import HTTPException
from finapp_common.contracts import MAX_UPLOAD_BYTES, advisory_key, normalized_account
from sqlalchemy import select, text


def receive_file(db, storage, user_id, filename, content, account_key, reference_year):
    if not content:
        raise HTTPException(422, "Arquivo vazio.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Arquivo excede 10 MiB.")
    source = Path(filename or "").suffix.lower().lstrip(".")
    if content.startswith(b"%PDF-"):
        source = "pdf"
    if source not in {"pdf", "ofx", "csv"}:
        raise HTTPException(422, "Envie PDF, OFX ou CSV.")
    try:
        account_key = normalized_account(account_key)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    digest = hashlib.sha256(content).hexdigest()
    db.execute(
        text("SELECT pg_advisory_xact_lock(:key)"),
        {"key": advisory_key(f"bronze:{user_id}:{digest}")},
    )
    existing = db.scalar(
        select(ImportRecord).where(
            ImportRecord.user_id == user_id, ImportRecord.file_sha256 == digest
        )
    )
    if existing:
        if existing.account_key != account_key or existing.reference_year != reference_year:
            raise HTTPException(
                409,
                "Arquivo já recebido com outra conta/ano. Consulte a importação existente; o retry permite corrigir o ano de arquivos rejeitados.",
            )
        db.commit()
        return existing, False
    key = f"{user_id}/{digest}.{source}"
    # If a prior request stopped after S3 upload but before DB commit, reuse its original.
    try:
        storage.head_object(Bucket="bronze", Key=key)
    except ClientError as error:
        if error.response["Error"]["Code"] not in {"404", "NoSuchKey", "NotFound"}:
            raise
        storage.put_object(
            Bucket="bronze",
            Key=key,
            Body=content,
            ContentType={"pdf": "application/pdf", "csv": "text/csv", "ofx": "application/x-ofx"}[
                source
            ],
            Metadata={"sha256": digest},
        )
    record = ImportRecord(
        import_id=uuid4(),
        user_id=user_id,
        source=source,
        file_sha256=digest,
        bronze_key=key,
        status="received",
        account_key=account_key,
        reference_year=reference_year,
        attempt=0,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record, True


def dispatch_to_airflow(import_id, attempt):
    """A deterministic run ID makes timeout retries and repeated uploads idempotent."""
    try:
        base = os.environ["AIRFLOW_API_URL"].rstrip("/")
        with httpx.Client(
            timeout=10,
            auth=(os.environ["AIRFLOW_API_USERNAME"], os.environ["AIRFLOW_API_PASSWORD"]),
        ) as client:
            response = client.post(
                f"{base}/dags/raw_to_silver/dagRuns",
                json={
                    "dag_run_id": f"raw__{import_id}__{attempt}",
                    "conf": {"import_id": str(import_id)},
                },
            )
        return response.status_code in {200, 201, 409}
    except (KeyError, httpx.HTTPError):
        return False
