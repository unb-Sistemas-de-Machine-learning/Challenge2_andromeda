"""Raw-to-Silver transaction boundary, usable from Airflow and integration tests."""

import hashlib
import json
from collections import Counter
from uuid import UUID

from sqlalchemy import text

from .contracts import (
    CONTRACT_VERSION,
    MAX_ROWS,
    MAX_UPLOAD_BYTES,
    GoldInput,
    advisory_key,
    normalized_name,
    transaction_hash,
)
from .parsers.parser import ExtractionError
from .parsers.structured import extract_file

READY = {"silver_ready", "classified", "done"}


def split_method_description(row):
    """Separate operation method from the remaining description.

    Parsers with an explicit method take precedence. Generic parsers
    split the original description at the first ' - ' delimiter.
    """
    description = " ".join(row.destinatario.split()).strip()
    method = " ".join((row.method or "").split()).strip() or None

    if method is None:
        candidate_method, separator, remainder = description.partition(" - ")
        if separator and candidate_method.strip() and remainder.strip():
            method = candidate_method.strip()
            description = remainder.strip()

    if not description:
        raise ValueError("Descrição vazia.")

    return method, description, normalized_name(description)


class RejectedFile(Exception):
    def __init__(self, code):
        self.code = code


def outcome(record):
    return {
        "import_id": str(record["import_id"]),
        "status": record["status"],
        "contract_version": CONTRACT_VERSION,
        "rows_total": record["rows_total"],
        "rows_inserted": record["rows_inserted"],
        "rows_duplicate": record["rows_duplicate"],
        "rows_invalid": record["rows_invalid"],
    }


def pending_imports(engine, limit=100):
    with engine.connect() as conn:
        return [
            str(value)
            for value in conn.execute(
                text(
                    "SELECT import_id FROM ops.imports WHERE status='received' ORDER BY created_at LIMIT :limit"
                ),
                {"limit": limit},
            ).scalars()
        ]


def _reject(conn, storage, record, code):
    key = f"{record['user_id']}/{record['import_id']}/attempt-{record['attempt']}.json"
    # The original stays in Bronze. Quarantine contains only a bounded diagnostic,
    # never file content, descriptions, credentials or a raw exception traceback.
    report = {
        "import_id": str(record["import_id"]),
        "bronze_key": record["bronze_key"],
        "error_code": code,
        "policy": "whole_file",
        "contract_version": CONTRACT_VERSION,
    }
    storage.put_object(
        Bucket="quarantine",
        Key=key,
        Body=json.dumps(report).encode(),
        ContentType="application/json",
    )
    conn.execute(
        text("""UPDATE ops.imports SET status='rejected', error_code=:code,
        quarantine_key=:key, rows_inserted=0, rows_duplicate=0, rows_invalid=NULL,
        updated_at=NOW() WHERE import_id=:id"""),
        {"id": record["import_id"], "code": code, "key": key},
    )
    return outcome(
        {
            **record,
            "status": "rejected",
            "rows_inserted": 0,
            "rows_duplicate": 0,
            "rows_invalid": None,
        }
    )


def process_import(engine, storage, import_id):
    import_id = UUID(str(import_id))
    try:
        with engine.begin() as conn:
            initial = (
                conn.execute(
                    text("SELECT * FROM ops.imports WHERE import_id=:id"), {"id": import_id}
                )
                .mappings()
                .one()
            )
            # All imports for this user's account share a lock, including distinct files.
            conn.execute(
                text("SELECT pg_advisory_xact_lock(:key)"),
                {"key": advisory_key(f"silver:{initial['user_id']}:{initial['account_key']}")},
            )
            record = (
                conn.execute(
                    text("SELECT * FROM ops.imports WHERE import_id=:id FOR UPDATE"),
                    {"id": import_id},
                )
                .mappings()
                .one()
            )
            if record["status"] in READY or record["status"] == "rejected":
                return outcome(record)
            conn.execute(
                text(
                    "UPDATE ops.imports SET status='processing', error_code=NULL, updated_at=NOW() WHERE import_id=:id"
                ),
                {"id": import_id},
            )
            try:
                obj = storage.get_object(Bucket="bronze", Key=record["bronze_key"])
                try:
                    content = obj["Body"].read(MAX_UPLOAD_BYTES + 1)
                finally:
                    obj["Body"].close()
                if len(content) > MAX_UPLOAD_BYTES:
                    raise RejectedFile("FILE_TOO_LARGE")
                if hashlib.sha256(content).hexdigest() != record["file_sha256"]:
                    raise RejectedFile("CHECKSUM_MISMATCH")
                try:
                    extracted = extract_file(
                        content,
                        f"source.{record['source']}",
                        reference_year=record["reference_year"],
                    )
                except ExtractionError:
                    raise RejectedFile("INVALID_OR_UNSUPPORTED_FILE") from None
                if not extracted.importacao_automatica:
                    raise RejectedFile("PDF_REQUIRES_REVIEW")
                if not 1 <= len(extracted.transacoes) <= MAX_ROWS:
                    raise RejectedFile("INVALID_SILVER_FIELDS")
                # Separate method and description, and validate every row
                # before inserting any transaction.
                prepared_rows = []

                for row in extracted.transacoes:
                    try:
                        method, description, description_norm = (
                            split_method_description(row)
                        )

                        GoldInput(
                            transaction_id=UUID(int=0),
                            user_id=record["user_id"],
                            account_key=record["account_key"],
                            data=row.data,
                            nome=description_norm,
                            valor=row.valor,
                            method=method,
                            description=description,
                        )
                    except ValueError:
                        raise RejectedFile("INVALID_SILVER_FIELDS") from None

                    prepared_rows.append(
                        (row, method, description, description_norm)
                    )

                inserted = 0
                occurrences = Counter()
                # A savepoint lets rejection discard ALL rows but keep the diagnostic status.
                with conn.begin_nested():
                    for number, (row, method, description, description_norm) in enumerate(
                        prepared_rows, 1
                    ):
                        fingerprint = transaction_hash(record["account_key"], row)
                        occurrences[fingerprint] += 1
                        occurrence = 1 if row.source_id else occurrences[fingerprint]
                        params = {
                            "uid": record["user_id"],
                            "iid": import_id,
                            "account": record["account_key"],
                            "date": row.data,
                            "method": method,
                            "description": description,
                            "description_norm": description_norm,
                            "amount": row.valor,
                            "hash": fingerprint,
                            "occurrence": occurrence,
                            "source_id": row.source_id,
                        }
                        tid = conn.execute(
                            text("""INSERT INTO silver.transactions
                            (user_id, import_id, account_key, tx_date, method, description,
                             description_norm, amount, tx_hash, occurrence, source_transaction_id)
                            VALUES (:uid,:iid,:account,:date,:method,:description,
                                    :description_norm,:amount,:hash,:occurrence,:source_id)
                            ON CONFLICT (user_id,tx_hash,occurrence)
                            DO NOTHING RETURNING transaction_id"""),
                            params,
                        ).scalar()
                        if tid is not None:
                            inserted += 1
                        else:
                            old = (
                                conn.execute(
                                    text("""SELECT transaction_id,tx_date,method,
                                    description_norm,amount
                                FROM silver.transactions
                                WHERE user_id=:uid AND tx_hash=:hash
                                  AND occurrence=:occurrence"""),
                                    params,
                                )
                                .mappings()
                                .one()
                            )
                            if (
                                old["tx_date"] != row.data
                                or old["amount"] != row.valor
                                or (old["method"] or "").casefold()
                                != (params["method"] or "").casefold()
                                or old["description_norm"].casefold()
                                != params["description_norm"].casefold()
                            ):
                                raise RejectedFile("SOURCE_ID_CONFLICT")
                            tid = old["transaction_id"]
                        conn.execute(
                            text("""INSERT INTO silver.import_transactions(import_id,row_number,transaction_id)
                            VALUES (:iid,:number,:tid) ON CONFLICT (import_id,row_number) DO NOTHING"""),
                            {"iid": import_id, "number": number, "tid": tid},
                        )
                total = len(extracted.transacoes)
                result = (
                    conn.execute(
                        text("""UPDATE ops.imports SET status='silver_ready',error_code=NULL,
                    quarantine_key=NULL,rows_total=:total,rows_inserted=:inserted,rows_duplicate=:duplicates,
                    rows_invalid=0,period_start=:start,period_end=:end,silver_completed_at=NOW(),updated_at=NOW()
                    WHERE import_id=:id RETURNING *"""),
                        {
                            "id": import_id,
                            "total": total,
                            "inserted": inserted,
                            "duplicates": total - inserted,
                            "start": min(r.data for r in extracted.transacoes),
                            "end": max(r.data for r in extracted.transacoes),
                        },
                    )
                    .mappings()
                    .one()
                )
                return outcome(result)
            except RejectedFile as error:
                return _reject(conn, storage, record, error.code)
    except Exception:
        # Transient infra errors roll back the whole transaction, including inserted rows.
        # A later Airflow retry or explicit retry can run the same import safely.
        try:
            with engine.begin() as conn:
                conn.execute(
                    text("""UPDATE ops.imports SET status='failed',error_code='PIPELINE_ERROR',updated_at=NOW()
                    WHERE import_id=:id AND status NOT IN ('silver_ready','classified','done','rejected')"""),
                    {"id": import_id},
                )
        except Exception:
            # Database outages can prevent status recording too. The task still fails
            # and retries, without exposing SQL parameters in an exception traceback.
            pass
        raise RuntimeError(
            "raw_to_silver failed; retry the import after restoring its services."
        ) from None


def gold_input_for_import(conn, import_id):
    """Return DISTINCT canonical IDs, including rows deduplicated against earlier imports."""
    rows = conn.execute(
        text("""SELECT DISTINCT
            v.transaction_id, v.user_id, v.account_key, v.data,
            v.nome, v.valor, v.categoria, v.method, v.description
        FROM silver.import_transactions m
        JOIN silver.transactions_for_gold v USING(transaction_id)
        JOIN ops.imports i ON i.import_id=m.import_id
        WHERE m.import_id=:id AND i.silver_completed_at IS NOT NULL ORDER BY v.data,v.transaction_id"""),
        {"id": UUID(str(import_id))},
    ).mappings()
    return [GoldInput(**dict(row)) for row in rows]


def classified_transactions_for_import(conn, import_id):
    """Return canonical import rows with their latest Gold category, if available."""
    rows = conn.execute(
        text(
            """
            SELECT DISTINCT
                s.transaction_id,
                s.tx_date AS data,
                s.description_norm AS nome,
                s.method,
                s.description,
                s.amount AS valor,
                v.category AS categoria,
                CASE WHEN s.amount > 0 THEN 'INCOME' ELSE 'EXPENSE' END AS category_type,
                pc.person_counterparty_id,
                pc.display_name AS person_name,
                (g.prediction_id IS NOT NULL) AS classified
            FROM silver.import_transactions AS m
            JOIN silver.transactions AS s USING (transaction_id)
            JOIN gold.transaction_category_current AS v USING (transaction_id)
            LEFT JOIN LATERAL (
                SELECT prediction_id FROM gold.transaction_category g
                WHERE g.transaction_id = s.transaction_id
                ORDER BY predicted_at DESC, prediction_id DESC LIMIT 1
            ) AS g ON TRUE
            LEFT JOIN ops.transaction_counterparties AS tc
              ON tc.transaction_id = s.transaction_id AND tc.user_id = s.user_id
            LEFT JOIN ops.person_counterparties AS pc
              ON pc.person_counterparty_id = tc.person_counterparty_id
            JOIN ops.imports AS i ON i.import_id = m.import_id
            WHERE m.import_id = :id
              AND i.silver_completed_at IS NOT NULL
            ORDER BY s.tx_date, s.transaction_id
            """
        ),
        {"id": UUID(str(import_id))},
    ).mappings()
    return [dict(row) for row in rows]
