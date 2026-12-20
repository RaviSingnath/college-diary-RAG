-- 0001: pgvector, the two index schemas, and the database roles.
--
-- Run once in the Supabase SQL editor, as the postgres user. It is safe to run again.
-- No passwords are set here, so none can leak into git. See docs/database-setup.md.
--
-- Tables are not created yet. They arrive in step 10, and the rules in section 5
-- give each role the right access to them automatically.

-- 1. pgvector adds the "vector" column type that stores embeddings.
create extension if not exists vector with schema extensions;

-- 2. One schema for test builds, one for the live index.
create schema if not exists rag_staging;
create schema if not exists rag_prod;

-- 3. Three roles. They cannot log in until a password is set.
--    rag_ingest       builds the index (writes to both schemas)
--    rag_api_staging  serves answers from the staging index (read only)
--    rag_api_prod     serves answers from the live index (read only)
do $$
begin
  if not exists (select from pg_roles where rolname = 'rag_ingest') then
    create role rag_ingest nologin;
  end if;
  if not exists (select from pg_roles where rolname = 'rag_api_staging') then
    create role rag_api_staging nologin;
  end if;
  if not exists (select from pg_roles where rolname = 'rag_api_prod') then
    create role rag_api_prod nologin;
  end if;
end
$$;

-- 4. Lock everyone else out of both schemas, including Supabase's web roles.
revoke all on schema rag_staging, rag_prod from public;
do $$
begin
  if exists (select from pg_roles where rolname = 'anon') then
    revoke all on schema rag_staging, rag_prod from anon;
  end if;
  if exists (select from pg_roles where rolname = 'authenticated') then
    revoke all on schema rag_staging, rag_prod from authenticated;
  end if;
end
$$;

-- 5. Give each role only what it needs.
grant usage on schema rag_staging, rag_prod to rag_ingest;
grant usage on schema rag_staging to rag_api_staging;
grant usage on schema rag_prod to rag_api_prod;

-- All three need pgvector's operators, which live in the extensions schema.
grant usage on schema extensions to rag_ingest, rag_api_staging, rag_api_prod;

-- Tables will be created by the postgres user (step 10). These rules decide who may
-- use each new table: the ingestion role reads and writes, the API roles only read.
alter default privileges for role postgres in schema rag_staging
  grant select, insert, update, delete on tables to rag_ingest;
alter default privileges for role postgres in schema rag_prod
  grant select, insert, update, delete on tables to rag_ingest;
alter default privileges for role postgres in schema rag_staging
  grant usage, select on sequences to rag_ingest;
alter default privileges for role postgres in schema rag_prod
  grant usage, select on sequences to rag_ingest;
alter default privileges for role postgres in schema rag_staging
  grant select on tables to rag_api_staging;
alter default privileges for role postgres in schema rag_prod
  grant select on tables to rag_api_prod;

-- 6. Role settings. Each API role looks in its own schema first, then in extensions
--    (for the vector type). A query that runs too long is stopped after 10 seconds.
alter role rag_ingest set search_path = extensions;
alter role rag_api_staging set search_path = rag_staging, extensions;
alter role rag_api_prod set search_path = rag_prod, extensions;
alter role rag_api_staging set statement_timeout = '10s';
alter role rag_api_prod set statement_timeout = '10s';
