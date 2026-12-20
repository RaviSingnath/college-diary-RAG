-- Checks for migration 0001. Run in the Supabase SQL editor after the migration.
-- Every row should say ok. A row that says FAIL names what is wrong.

select check_name,
       case when passed then 'ok' else 'FAIL' end as result
from (
  select 'pgvector is installed' as check_name,
         exists (select from pg_extension where extname = 'vector') as passed
  union all
  select 'both schemas exist',
         (select count(*) = 2 from pg_namespace where nspname in ('rag_staging', 'rag_prod'))
  union all
  select 'all three roles exist',
         (select count(*) = 3 from pg_roles
           where rolname in ('rag_ingest', 'rag_api_staging', 'rag_api_prod'))
  union all
  select 'ingestion role can use both schemas',
         has_schema_privilege('rag_ingest', 'rag_staging', 'usage')
         and has_schema_privilege('rag_ingest', 'rag_prod', 'usage')
  union all
  select 'ingestion role cannot create objects in either schema',
         not has_schema_privilege('rag_ingest', 'rag_staging', 'create')
         and not has_schema_privilege('rag_ingest', 'rag_prod', 'create')
  union all
  select 'staging API role reaches staging only',
         has_schema_privilege('rag_api_staging', 'rag_staging', 'usage')
         and not has_schema_privilege('rag_api_staging', 'rag_prod', 'usage')
  union all
  select 'prod API role reaches prod only',
         has_schema_privilege('rag_api_prod', 'rag_prod', 'usage')
         and not has_schema_privilege('rag_api_prod', 'rag_staging', 'usage')
  union all
  select 'API roles cannot create objects',
         not has_schema_privilege('rag_api_staging', 'rag_staging', 'create')
         and not has_schema_privilege('rag_api_prod', 'rag_prod', 'create')
  union all
  select 'all roles can use the extensions schema',
         has_schema_privilege('rag_ingest', 'extensions', 'usage')
         and has_schema_privilege('rag_api_staging', 'extensions', 'usage')
         and has_schema_privilege('rag_api_prod', 'extensions', 'usage')
  union all
  select 'Supabase web roles are locked out',
         not has_schema_privilege('anon', 'rag_staging', 'usage')
         and not has_schema_privilege('anon', 'rag_prod', 'usage')
         and not has_schema_privilege('authenticated', 'rag_staging', 'usage')
         and not has_schema_privilege('authenticated', 'rag_prod', 'usage')
  union all
  -- College Diary's own tables live in the public schema. None of the three
  -- assistant roles may read or change any table there.
  select 'assistant roles cannot touch College Diary tables (public schema)',
         not exists (
           select 1
           from pg_class c
           join pg_namespace n on n.oid = c.relnamespace
           cross join (values ('rag_ingest'), ('rag_api_staging'), ('rag_api_prod')) as r (rolname)
           where n.nspname = 'public'
             and c.relkind in ('r', 'p', 'v', 'm', 'f')
             and has_table_privilege(r.rolname, c.oid, 'select,insert,update,delete')
         )
) checks;