# Solution Decision Framework
| Problem | Choice | Why | Rejected |
|---|---|---|---|
| Count and list records | SQL templates | Exact, cheap, testable | RAG cannot count reliably |
| Route a request | Keyword rules | 3 clear routes | LLM router adds cost and delay |
| Predict ticket priority (future) | Random Forest or XGBoost | Structured, labelled history | LLM is costlier per ticket. Needs labels first |
| Find similar policy text | Embeddings with BM25 | Meaning plus exact terms | Keyword search alone misses rephrasing |
| Outreach across accounts | Agents with approval | Several steps, parallel work | Fully automatic sending is too risky |
