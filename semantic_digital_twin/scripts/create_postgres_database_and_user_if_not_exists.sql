-- create_postgres_database_and_user_if_not_exists.sql (PostgreSQL, idempotent, psql-compatible)
--
-- Must run as a PostgreSQL superuser. Feed the script through standard input rather
-- than with -f: the postgres system user cannot read files in a private home directory.
--
-- Usage, from the repository root:
--   sudo -u postgres psql \
--     -v db_name="semantic_digital_twin" \
--     -v user_name="semantic_digital_twin" \
--     -v user_password="a_strong_password_here" \
--     < semantic_digital_twin/scripts/create_postgres_database_and_user_if_not_exists.sql
--
-- All three -v variables are required.

-- 0) Stop with the name of a variable that was not given
\if :{?db_name}
\else
  \set ON_ERROR_STOP on
  DO $$ BEGIN RAISE EXCEPTION 'missing variable db_name: pass it with -v db_name=<value>'; END $$;
\endif
\if :{?user_name}
\else
  \set ON_ERROR_STOP on
  DO $$ BEGIN RAISE EXCEPTION 'missing variable user_name: pass it with -v user_name=<value>'; END $$;
\endif
\if :{?user_password}
\else
  \set ON_ERROR_STOP on
  DO $$ BEGIN RAISE EXCEPTION 'missing variable user_password: pass it with -v user_password=<value>'; END $$;
\endif

-- 1) Create database if it does not exist (PostgreSQL has no CREATE DATABASE IF NOT EXISTS)
SELECT 'CREATE DATABASE ' || quote_ident(:'db_name')
WHERE NOT EXISTS (
  SELECT FROM pg_database WHERE datname = :'db_name'
)\gexec

-- 2) Create role (user) if it does not exist
SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'user_name', :'user_password')
WHERE NOT EXISTS (
  SELECT FROM pg_roles WHERE rolname = :'user_name'
)\gexec

-- 3) Make that role the owner of the database
ALTER DATABASE :"db_name" OWNER TO :"user_name";

-- 4) Connect to the target database as current superuser (not the new user),
--    so we can set permissions and default privileges inside that database
\c :"db_name"

-- 5) Grant privileges on the public schema to the application role
GRANT ALL ON SCHEMA public TO :"user_name";

-- 6) Ensure future objects get privileges automatically
--    Use FOR ROLE to set defaults owned by the application role
ALTER DEFAULT PRIVILEGES FOR ROLE :"user_name" IN SCHEMA public GRANT ALL ON TABLES TO :"user_name";
ALTER DEFAULT PRIVILEGES FOR ROLE :"user_name" IN SCHEMA public GRANT ALL ON SEQUENCES TO :"user_name";
ALTER DEFAULT PRIVILEGES FOR ROLE :"user_name" IN SCHEMA public GRANT ALL ON FUNCTIONS TO :"user_name";