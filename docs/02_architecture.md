# Architecture
```mermaid
flowchart LR
  U[User or UI] -->|JWT| API[FastAPI]
  S[CRM and ticket mocks] --> API
  API --> PG[(PostgreSQL with RLS)]
  API --> M[(MongoDB)]
  API --> Q[(Qdrant)]
  API --> R[(Redis)]
  R --> W[Celery worker]
  W --> PG
  API --> L[Groq LLM]
  API --> H[Human approval]
  H --> PG
```
