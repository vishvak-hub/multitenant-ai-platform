# Discovery and Data Audit (fictional client: Acme Support)

## Problem
Agents search CRM, tickets and policy files separately, then copy updates by hand.

## Current workflow
Search 3 systems, ask a senior colleague, write an email, update the CRM.

## Personas
- Support agent: needs quick answers with sources
- Admin: uploads documents, approves actions
- Manager: needs audit history

## Success metrics (targets)
- Answer with source in under 8 seconds (p95)
- RAGAS faithfulness 0.85 or higher
- Zero cross-tenant results
- No CRM write or email without approval

## Constraints
5 days, mocked SaaS connectors, free LLM tier, one developer.

## Data audit (demo data)
| Source | Schema | Volume | Completeness | Freshness | PII |
|---|---|---|---|---|---|
| CRM mock | id, name, email | 4 rows | 75% (1 missing id) | on sync | name, email |
| Ticket mock | id, subject | 5 rows | 100% | on sync | none |
| Prospects CSV | company, contact, email, note | 3 rows | 100% | static | name, email |
| Policy documents | free text | 20 files | 100% | on upload | none |

## Requirements
Inputs: documents, CRM and ticket records, questions, signed webhooks.
Outputs: cited answers, proposed actions, audit log.
