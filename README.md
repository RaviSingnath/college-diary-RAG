# College Diary assistant

A public assistant that answers prospects' questions about College Diary, using only the documents in `corpus/`. It retrieves the relevant sections, then asks an LLM to answer from them with citations, and says so when the docs do not cover the question.

## Set up

Needs Python 3.11 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate
make install
make test
```

## Commands

| Command | What it does |
| --- | --- |
| `make test` | Runs all tests. |
| `make validate` | Checks every doc in `corpus/` against the front matter rules. |
| `make check-config` | Checks that the settings in `.env` are complete and valid. |

## Folders

| Folder | Purpose |
| --- | --- |
| `corpus/` | The public docs, in markdown with front matter. The only folder that gets indexed. |
| `sources/` | Original files such as PDFs. Reference only, never indexed. |
| `app/` | The application code: ingestion, retrieval, answering, API. |
| `migrations/` | Database setup scripts, applied in order. |
| `evals/` | Question sets and scoring that decide whether a change is safe. |
| `tests/` | Unit, integration, API and security tests. |
| `docs/` | Project notes, including `decisions.md`. |

Settings come from environment variables. Copy `.env.example` to `.env` and fill it in. Never commit `.env`.

Database setup is in `docs/database-setup.md`.
