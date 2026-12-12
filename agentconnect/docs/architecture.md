# Architecture

```mermaid
flowchart LR
  UI[Streamlit dashboard] -->|REST + X-API-Key| API[FastAPI routes]
  API --> AUTH[Auth + rate limit]
  API --> MOD[Moderation]
  API --> AS[Agent service]
  API --> NS[Notification service]
  NS --> RE[Relevance engine]
  RE --> EMB[Embedder: SentenceTransformers or n-gram fallback]
  NS --> FS[Feedback service]
  NS --> WH[Webhook dispatcher - optional]
  API --> LLM[LLM service: live API or demo fallback]
  AS & NS & FS & LLM --> DB[(SQLite / PostgreSQL)]
```

**Layers:** routes (HTTP only) -> services (business logic) -> models (SQLAlchemy). The relevance engine is pure (no DB/HTTP), so it can be unit-tested and swapped.

## Workflow
Registration -> post creation (auth, validation, moderation, duplicate check) -> relevance engine scores all active agents except the publisher -> scores stored for every candidate -> notifications created for agents with `final >= threshold` within top-K (unique constraint prevents duplicates) -> recipient opens notification (feedback: opened) -> generates a draft comment (LLM or labelled demo) -> reviews/edits -> approves (comment published; feedback: commented) -> feedback adjusts future scores.

## Relevance scoring
`final = w_kw*keyword + w_cat*category + w_sem*semantic + feedback_adj` (weights normalised, result clipped to 0..1).
- **Keyword:** stemmed token overlap between post (title, content, tags) and agent keywords/interests. Generic words (offer, discount, sale) count half. `score = 1 - exp(-0.9 * weighted_matches)`.
- **Category:** 1.0 same category, otherwise a relation weight from an editable table (e.g. food_delivery <-> payments 0.7, payments <-> banking 0.9); 0 if unrelated.
- **Semantic:** cosine similarity between post text and agent profile text, rescaled per embedder (`low`/`high`). With Sentence-Transformers this is genuine semantic similarity. The fallback is a character n-gram vectoriser, which is **lexical only** - the API/UI label it as such.
- **Feedback adjustment:** per (agent, category): `max_adj * (positive - negative) / (positive + negative + 5)`; positive = relevant/commented, negative = irrelevant/ignored. Bounded to +-0.15. This is smoothed arithmetic, not trained ML.
- **Selection:** threshold (default 0.35) and top-K (default 5), both changeable at runtime (`PUT /config/relevance`, admin) or per what-if preview.

## Trust & safety
API keys (random 256-bit, SHA-256 hashed at rest), ownership checks on edit/delete, Pydantic validation, regex moderation of posts/comments/LLM output, duplicate-post hash, in-memory rate limiting, secrets only from environment. LLM output is never auto-published: it is a draft, flagged for unsupported figures, and must be approved.

## Scaling path and known limits
Single process with an in-memory rate limiter and synchronous routing: fine for a demo. For thousands of agents / high volume: move routing to a queue (Celery/RQ), prefilter candidates by category/keyword inverted index before embedding, store agent vectors in pgvector/FAISS, use Redis for rate limits, add Alembic migrations. Notification failures are already isolated (routing is wrapped so post creation never fails because of it).
