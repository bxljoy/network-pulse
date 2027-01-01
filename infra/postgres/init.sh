#!/bin/bash
# Runs once, when the PostgreSQL volume is new. It creates two roles and one database.
# Tables and the rights on them come from migrations (np-registry migrate).
set -euo pipefail

# The passwords arrive as psql variables, and :'name' quotes them as SQL text.
psql -v ON_ERROR_STOP=1 --no-psqlrc --username "$POSTGRES_USER" \
  -v owner_password="$POSTGRES_OWNER_PASSWORD" -v api_password="$POSTGRES_API_PASSWORD" <<'SQL'
CREATE ROLE np_owner LOGIN PASSWORD :'owner_password';
CREATE ROLE np_api LOGIN PASSWORD :'api_password';
-- Defaults that guard against mistakes. A role can change them for itself, so they are
-- not what keeps np_api from writing: it simply has no right to write anything.
ALTER ROLE np_api SET default_transaction_read_only = on;
ALTER ROLE np_api SET statement_timeout = '2s';

CREATE DATABASE networkpulse OWNER np_owner;
REVOKE ALL ON DATABASE networkpulse FROM PUBLIC;   -- includes TEMPORARY
GRANT CONNECT ON DATABASE networkpulse TO np_api;
\connect networkpulse
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
SQL
