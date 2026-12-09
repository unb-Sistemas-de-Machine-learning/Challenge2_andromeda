"""User-scoped canonical transactions and explicit person associations."""

import unicodedata

from sqlalchemy import text


def list_transactions(db, user_id, offset, limit):
    # Query canonical rows, not import memberships: overlapping statements must
    # never multiply a payment. Gold is optional; unclassified income is visible.
    rows = (
        db.execute(
            text("""
            SELECT t.transaction_id, t.tx_date AS data, t.description AS nome,
                   t.method, t.description, t.amount AS valor, t.account_key,
                   g.category AS categoria,
                   p.person_counterparty_id AS pessoa_id, p.display_name AS pessoa_nome
            FROM silver.transactions t
            LEFT JOIN gold.transaction_category_current g
                ON g.transaction_id = t.transaction_id AND g.user_id = t.user_id
            LEFT JOIN ops.transaction_counterparties c
                ON c.transaction_id = t.transaction_id AND c.user_id = t.user_id
            LEFT JOIN ops.person_counterparties p
                ON p.person_counterparty_id = c.person_counterparty_id
                AND p.user_id = t.user_id
            WHERE t.user_id = :uid AND EXISTS (
                SELECT 1 FROM silver.import_transactions m
                JOIN ops.imports i ON i.import_id = m.import_id
                WHERE m.transaction_id = t.transaction_id AND i.user_id = :uid
                    AND i.silver_completed_at IS NOT NULL
            )
            ORDER BY t.tx_date DESC, t.transaction_id
            LIMIT :limit OFFSET :offset
        """),
            {"uid": user_id, "limit": limit + 1, "offset": offset},
        )
        .mappings()
        .all()
    )
    return {
        "items": [dict(row) for row in rows[:limit]],
        "next_offset": offset + limit if len(rows) > limit else None,
    }


def owns_transaction(db, user_id, transaction_id):
    return (
        db.execute(
            text("""SELECT transaction_id FROM silver.transactions
                WHERE transaction_id = :tid AND user_id = :uid"""),
            {"tid": transaction_id, "uid": user_id},
        ).scalar_one_or_none()
        is not None
    )


def normalize_name(name):
    # Preserve accents and punctuation: do not merge different names by guessing.
    return " ".join(unicodedata.normalize("NFC", name).split())


def assign_person(db, user_id, transaction_id, name):
    display_name = normalize_name(name)
    person = (
        db.execute(
            text("""
            INSERT INTO ops.person_counterparties (user_id, display_name, normalized_name)
            VALUES (:uid, :name, :normalized)
            ON CONFLICT (user_id, normalized_name) DO UPDATE
                SET updated_at = now()
            RETURNING person_counterparty_id AS pessoa_id, display_name AS pessoa_nome
        """),
            {"uid": user_id, "name": display_name, "normalized": display_name.casefold()},
        )
        .mappings()
        .one()
    )
    db.execute(
        text("""
            INSERT INTO ops.transaction_counterparties
                (transaction_id, user_id, person_counterparty_id)
            VALUES (:tid, :uid, :pid)
            ON CONFLICT (transaction_id) DO UPDATE
                SET person_counterparty_id = EXCLUDED.person_counterparty_id,
                    updated_at = now()
                WHERE ops.transaction_counterparties.user_id = EXCLUDED.user_id
        """),
        {"tid": transaction_id, "uid": user_id, "pid": person["pessoa_id"]},
    )
    db.commit()
    return dict(person)


def unlink_person(db, user_id, transaction_id):
    db.execute(
        text("""DELETE FROM ops.transaction_counterparties
                WHERE transaction_id = :tid AND user_id = :uid"""),
        {"tid": transaction_id, "uid": user_id},
    )
    db.commit()
