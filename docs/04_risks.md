# Risk Register
| Risk | Impact | Mitigation | Status |
|---|---|---|---|
| Cross-tenant leak | High | RLS, tenant filters, tests | Mitigated |
| Prompt injection | High | Pattern guard, data tags, approval | Partial: patterns can be bypassed |
| PII sent to LLM | High | Masking in outreach and RAG | Partial: emails and phones only |
| OAuth tokens unencrypted in MongoDB | High | Encrypt or use a secrets manager | Open |
| Connectors are mocks | Medium | Test against real sandboxes | Open |
| LLM rate limits | Medium | Retry, resume, paid tier | Partial |
| Demo passwords in seed script | High | Do not seed in production | Open |

