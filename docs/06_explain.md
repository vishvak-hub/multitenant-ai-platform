# EXPLAIN ANALYZE
Sequential scans are disabled to show index use, because the demo tables are tiny.
## Chunks by tenant
```
SELECT * FROM chunks WHERE tenant_id = 1 AND document_id = 1
Index Scan using ix_chunks_tenant_doc on chunks  (cost=0.14..8.16 rows=1 width=108) (actual time=0.095..0.098 rows=1 loops=1)
  Index Cond: ((tenant_id = 1) AND (document_id = 1))
Planning Time: 6.449 ms
Execution Time: 0.154 ms
```
## Hourly run limit
```
SELECT count(*) FROM audit_log WHERE user_id = 1 AND event = 'run'
Aggregate  (cost=8.16..8.17 rows=1 width=8) (actual time=0.181..0.183 rows=1 loops=1)
  ->  Index Only Scan using ix_audit_user on audit_log  (cost=0.14..8.15 rows=1 width=0) (actual time=0.157..0.165 rows=6 loops=1)
        Index Cond: ((user_id = 1) AND (event = 'run'::text))
        Heap Fetches: 6
Planning Time: 1.254 ms
Execution Time: 0.346 ms
```
## Pending approvals
```
SELECT * FROM pending_actions WHERE tenant_id = 1 AND status = 'pending'
Index Scan using ix_pending on pending_actions  (cost=0.14..8.15 rows=1 width=108) (actual time=0.077..0.084 rows=9 loops=1)
  Index Cond: ((tenant_id = 1) AND (status = 'pending'::text))
Planning Time: 0.943 ms
Execution Time: 0.131 ms
```
