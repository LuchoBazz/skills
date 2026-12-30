# Indexes and execution plans

## Design from the query

Start with the real query, its frequency, and its filters. Then choose the smallest index that serves it.

| Situation | Index |
|---|---|
| Several conditions | Composite: equality columns first, then the range or sort column |
| Queries always filter one small subset | Partial: `WHERE status = 'pending'` |
| The query reads one or two more columns | Covering: `INCLUDE (total)`, so the table is not visited |
| Filter on an expression | Expression index on exactly that expression: `lower(email)` |
| `JSONB` containment, arrays, full-text search, trigram search (`pg_trgm`) | GIN |
| Ranges, exclusion constraints, geometry, nearest neighbor | GiST |

- An index on `(a, b)` also serves queries on `a` alone, so do not add a separate index on `(a)`. PostgreSQL 18+ can sometimes use it for `b` alone ("skip scan"), but only when `a` has few distinct values. Do not design around that.
- A partial index is used only if the query's filter implies the index's `WHERE`. A bound parameter (`status = $1`) may not match it.
- Low selectivity rarely deserves an index: a boolean that is true in half of the rows is better as a partial index, or not at all.
- Each index slows down writes and uses memory. GIN is the most expensive to update.

```sql
-- Query: the latest orders of one customer
SELECT id, status, created_at FROM orders WHERE customer_id = $1 ORDER BY created_at DESC LIMIT 20;

CREATE INDEX idx_orders_customer_id_created_at ON orders (customer_id, created_at DESC);
```

For pagination, prefer a keyset (`WHERE (created_at, id) < ($1, $2)`) to a large `OFFSET`, which reads and discards every skipped row.

## Reading a plan

```sql
EXPLAIN (ANALYZE, BUFFERS) SELECT id FROM orders WHERE customer_id = 42;
```

`ANALYZE` **executes** the statement. Wrap writes in `BEGIN … ROLLBACK`, and do not run heavy queries on production.

Look for:

1. **Estimated vs. actual rows.** A difference of 10 times or more means bad statistics. Run `ANALYZE`, or create extended statistics for correlated columns.
2. **`Rows Removed by Filter`.** A high number means the index does not cover the filter.
3. **`Sort Method: external merge`.** The sort went to disk. An index in that order removes it.
4. **High `loops`** on the inner side of a nested loop. The time shown is per loop, so multiply.

**A `Seq Scan` is a problem only when** the table is large, the query returns a small fraction of it, and the query runs often. On small tables, or when most rows match, it is the fastest plan. Test with production-like volume: on a small development database the planner always prefers it.

If an index exists but is not used, check for a function or cast on the column, a type mismatch, a leading wildcard (`LIKE '%x'`), or old statistics.

## N+1 queries

The sign is one query for a list, then one more per row. Find it by counting queries per request in tests, or by a very high `calls` value with a low mean time in `pg_stat_statements`.

Fix it with a join, one `WHERE id = ANY($1)`, or a batch loader. In ORMs, declare the relation in the query and avoid lazy loading inside loops and serializers.

## Creating and dropping on a live PostgreSQL table

**Always use `CONCURRENTLY`.** A plain `CREATE INDEX` blocks writes until it finishes, and a plain `DROP INDEX` takes an `ACCESS EXCLUSIVE` lock.

```sql
CREATE INDEX CONCURRENTLY idx_orders_status_partial ON orders (created_at) WHERE status = 'pending';
DROP INDEX CONCURRENTLY idx_orders_status_partial;
```

- **It cannot run inside a transaction block.** Several statements sent in one string also count as one, so put it alone in its migration. Each framework file explains how.
- It waits for open transactions that use the table. One forgotten transaction can block it for hours.
- Disable `statement_timeout` for this step, since builds are slow. A `lock_timeout` also applies to its waits, and if it expires the build leaves an `INVALID` index.
- It is not supported on a partitioned parent table. Build the index on each partition, then create the parent index.
- On a new or empty table, a plain `CREATE INDEX` is fine.

### `INVALID` indexes

A failed or cancelled build leaves an `INVALID` index. Queries ignore it, but writes still maintain it. Check after each build, and monitor it:

```sql
SELECT indexrelid::regclass AS index_name, indrelid::regclass AS table_name
FROM pg_index
WHERE NOT indisvalid;
```

A build in progress also appears here, so check `pg_stat_progress_create_index` first. To clean up, use `DROP INDEX CONCURRENTLY` and create it again, or `REINDEX INDEX CONCURRENTLY`. For a unique index, remove the duplicates that caused the failure first.

## Removing unused indexes

```sql
SELECT s.relname AS table_name, s.indexrelname AS index_name, s.idx_scan,
       pg_size_pretty(pg_relation_size(s.indexrelid)) AS size
FROM pg_stat_user_indexes s
JOIN pg_index i ON i.indexrelid = s.indexrelid
WHERE s.idx_scan = 0 AND NOT i.indisunique
ORDER BY pg_relation_size(s.indexrelid) DESC;
```

Before dropping one, confirm that the statistics cover a full business cycle (month-end reports), check every replica because each keeps its own counters, and make sure it does not support a foreign key. PostgreSQL 16+ also has `last_idx_scan`.
