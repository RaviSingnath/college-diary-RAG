# Database setup (step 4)

This sets up the database side of the index in your Supabase project: the pgvector extension, two schemas, and three database roles. It takes about ten minutes.

| Schema or role | Purpose |
| --- | --- |
| `rag_staging` | Where test builds of the index go. |
| `rag_prod` | The live index. |
| `rag_ingest` | Builds the index. Writes to both schemas, creates nothing. |
| `rag_api_staging` | Serves answers from `rag_staging`. Read only. |
| `rag_api_prod` | Serves answers from `rag_prod`. Read only, and cannot see `rag_staging`. |

## 1. Run the migration

1. In the Supabase dashboard, open **SQL Editor** and start a new query.
2. Paste the whole of `migrations/0001_schemas_and_roles.sql` and click **Run**.
3. Paste `migrations/0001_verify.sql` and run it. **Every row must say `ok`.** A row that says `FAIL` names what is wrong.

The migration is safe to run again. If the `create extension` line fails, enable pgvector under **Database > Extensions** and run the migration again.

## 2. Set a password for each role

The migration creates the roles without passwords, so nothing secret is stored in git. Generate three passwords on your computer:

```bash
openssl rand -hex 24
```

Run that three times. Hex passwords contain no special characters, so they can go into a connection string unchanged. Save them in your password manager, then run this in the SQL Editor, using your own passwords:

```sql
alter role rag_ingest with login password 'PASTE-FIRST-PASSWORD';
alter role rag_api_staging with login password 'PASTE-SECOND-PASSWORD';
alter role rag_api_prod with login password 'PASTE-THIRD-PASSWORD';
```

Do not save this SQL anywhere, and do not commit it.

## 3. Build the connection strings

In the Supabase dashboard, click **Connect** and copy either string:

- **Direct connection**, if your computer has IPv6. It looks like `postgresql://postgres:...@db.<project-ref>.supabase.co:5432/postgres`.
- **Session pooler**, if the direct connection fails with a "network is unreachable" error. It works over IPv4. Its user name has the project reference added: `rag_ingest.<project-ref>`.

Do not use the transaction pooler (port 6543). It can break long index builds.

In the copied string, replace the user name and password with the role's own. For example, for the ingestion role with a direct connection:

```
postgresql://rag_ingest:PASSWORD@db.<project-ref>.supabase.co:5432/postgres
```

In your terminal, set one variable per role for the checks below. These live only in that terminal window:

```bash
export RAG_INGEST_URL='postgresql://rag_ingest:...'
export RAG_API_STAGING_URL='postgresql://rag_api_staging:...'
export RAG_API_PROD_URL='postgresql://rag_api_prod:...'
```

## 4. Check each role

| Command | Expected result |
| --- | --- |
| `psql "$RAG_INGEST_URL" -c "select current_user;"` | One row: `rag_ingest`. |
| `psql "$RAG_API_PROD_URL" -c "select current_user;"` | One row: `rag_api_prod`. |
| `psql "$RAG_API_STAGING_URL" -c "select current_user;"` | One row: `rag_api_staging`. |
| `psql "$RAG_API_PROD_URL" -c "create table rag_prod.should_fail (x int);"` | `ERROR: permission denied for schema rag_prod` |
| `psql "$RAG_API_PROD_URL" -c "select * from rag_staging.documents;"` | `ERROR: permission denied for schema rag_staging` |
| `psql "$RAG_API_STAGING_URL" -c "select * from rag_prod.documents;"` | `ERROR: permission denied for schema rag_prod` |
| `psql "$RAG_INGEST_URL" -c "create table rag_prod.should_fail (x int);"` | `ERROR: permission denied for schema rag_prod` |

The errors are the passing result. The `documents` table does not exist until step 10, but the permission error comes first, so these checks work today.

## 5. Keep the schemas private

In **Project Settings > API** (named **Data API** in newer dashboards), check that **Exposed schemas** does not list `rag_staging` or `rag_prod`. Only `public` and `graphql_public` should be there. The assistant reaches the database through its own connections, never through Supabase's web API.

## 6. Put the connection into `.env`

Copy `.env.example` to `.env`. For now, set `DATABASE_URL` to the ingestion role's string and keep `RAG_SCHEMA=rag_staging`. Then run:

```bash
make check-config
```

It prints your settings with the secrets hidden, or names what is missing.

## Troubleshooting

| Message | Likely cause |
| --- | --- |
| `password authentication failed` | Wrong password, or on the session pooler the user name is missing `.<project-ref>`. |
| `network is unreachable` or `no route to host` | The direct connection needs IPv6. Use the session pooler string instead. |
| `role "rag_ingest" does not exist` | The migration did not run, or ran in a different project. |
| `permission denied` where an action should work | Run `migrations/0001_verify.sql` and read which row fails. |

## What comes later

The API must write chat logs, feedback and usage counters, which a read-only role cannot do. Those tables get their own schema and role in steps 31 and 32, so the index schemas stay read-only for the API.
