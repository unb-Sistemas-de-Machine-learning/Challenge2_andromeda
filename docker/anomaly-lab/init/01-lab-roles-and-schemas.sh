#!/bin/sh

set -eu

psql \
    --username "$POSTGRES_USER" \
    --dbname "$POSTGRES_DB" \
    -v ON_ERROR_STOP=1 <<'SQL'
CREATE ROLE backend_app NOLOGIN;
CREATE ROLE pipeline NOLOGIN;

CREATE SCHEMA ops;
CREATE SCHEMA silver;
CREATE SCHEMA gold;

GRANT USAGE ON SCHEMA ops, silver, gold TO backend_app, pipeline;
SQL
