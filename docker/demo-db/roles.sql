-- Roles for the KDAPT industry demo database (kdapt_demo). Idempotent.
-- Run as the database owner (demo_owner), e.g. on a remote server:
--   psql -U demo_owner -d kdapt_demo -v reader_password='...' -f roles.sql
-- In Docker, init/01-roles.sh runs it on first start. It lives outside
-- init/ because the entrypoint would also run any .sql file there directly,
-- without the password variable.

SELECT format('CREATE ROLE demo_reader LOGIN PASSWORD %L', :'reader_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'demo_reader')
\gexec

ALTER ROLE demo_reader PASSWORD :'reader_password';
GRANT CONNECT ON DATABASE kdapt_demo TO demo_reader;

-- The owner may act as demo_reader, so it can hand kdapt_plan (the supply
-- planner's output schema) to demo_reader: Control Tower planning runs
-- connect with wren-ui's data-source login and recreate those tables.
GRANT demo_reader TO demo_owner;

-- Every schema/table the owner creates later is readable by demo_reader.
ALTER DEFAULT PRIVILEGES FOR ROLE demo_owner GRANT USAGE ON SCHEMAS TO demo_reader;
-- REFERENCES as well as SELECT: information_schema.table_constraints only
-- shows constraints on tables where the user has a non-SELECT privilege, and
-- wren-ui discovers relationships from those foreign keys.
ALTER DEFAULT PRIVILEGES FOR ROLE demo_owner GRANT SELECT, REFERENCES ON TABLES TO demo_reader;

-- Same for tables that already exist (e.g. when re-run on a server).
DO $$
DECLARE s text;
BEGIN
  FOR s IN SELECT nspname FROM pg_namespace
           WHERE nspowner = 'demo_owner'::regrole AND nspname NOT LIKE 'pg_%' AND nspname <> 'public'
  LOOP
    EXECUTE format('GRANT USAGE ON SCHEMA %I TO demo_reader', s);
    EXECUTE format('GRANT SELECT, REFERENCES ON ALL TABLES IN SCHEMA %I TO demo_reader', s);
  END LOOP;
END $$;
ALTER DEFAULT PRIVILEGES FOR ROLE demo_owner GRANT SELECT ON SEQUENCES TO demo_reader;
