# Backend

The backend and its SQLAlchemy models live in this directory. The PostgreSQL
database uses three schemas: `ops` for users, profiles, accounts and imports;
`silver` for normalized transactions and import lineage; and `gold` for
alerts, model monitoring and analytics. Transaction-category tables are
intentionally deferred.

Configure `DATABASE_URL` and `SECRET_KEY` in `.env`, then run from this
directory:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The first migration moves an existing `public.usuarios` table to
`ops.users` without changing user IDs, preserving existing authentication
tokens and records. Back up the database before applying migrations.

The profile API exposes `GET /profiles/questionnaire`,
`POST /profiles/assessments`, `GET /profiles/me`, and
`GET /profiles/assessments`. Assessment endpoints require the bearer token
returned by `/auth/login`.
