# Decisions

Recorded in Phase 0, step 1 (19 Dec 2026). Prices and model names come from Google's Gemini API pricing page and the Gemini Embedding 2 model page, read on 18 Dec 2026. Confirm exact model IDs with a real call before relying on them.

| Decision | Choice | Notes |
| --- | --- | --- |
| Embedding provider and model | Google Gemini API, `gemini-embedding-2` | Generally available since April 2026. Text input $0.20 per 1M tokens ($0.10 in batch mode). Free tier available. Maximum input 8,192 tokens. |
| Vector size | 1536 | The model's default is 3072, and it supports smaller sizes through `output_dimensionality`. 1536 stays under pgvector's 2,000-dimension limit for indexing a `vector` column. The page does not list the allowed sizes or say whether shortened vectors are normalized, so step 11 checks the returned length and we normalize the vectors ourselves. Changing the size later means rebuilding the index. |
| Answer LLM | Google Gemini API, starting with `gemini-3.5-flash-lite` | $0.30 input and $2.50 output per 1M tokens, free tier available. The model name lives in configuration. Step 27 compares it with `gemini-3.8-flash`, whose listed prices rise on 1 Jan 2027. |
| API hosting | Small always-on container | Provider (Fly.io, Railway or Render) is chosen in step 35. The Next.js site stays on Vercel. |
| Monthly budget | Testing only, no visitors yet. Placeholder ceiling of $5 per month. | Set a real ceiling before any visitor uses the assistant. Use the paid tier by then, because free-tier requests may be used by Google to improve its products (check the current terms). |
| Streaming answers | Off at first | Streaming shows text before the citation check has run. |
| Database connection for ingestion | Direct connection, or the session-mode pooler | Not the transaction-mode pooler. Supabase's direct connection may be IPv6-only, so check the Connect panel for your project. |
