# PostgreSQL

Baseline: version 14+. Version 14 has been out of community support since November 12, 2026, so recommend an upgrade when you see it.

Contents: [Versions](#version-differences) · [Lock levels](#alter-table-lock-levels) · [Identifier truncation](#identifier-truncation) · [Types](#types) · [JSONB](#jsonb) · [Concurrent operations](#concurrent-operations) · [Tools](#plans-and-statistics)

## Version differences

| Version | Relevant change |
|---|---|
| 15 | `UNIQUE NULLS NOT DISTINCT`; new databases no longer let every user create objects in `public` |
| 16 | `last_idx_scan` in the statistics views |
| 17 | `transaction_timeout` |
| 18 | `uuidv7()`; `NOT NULL … NOT VALID`; skip scan; `EXPLAIN ANALYZE` includes `BUFFERS`; generated columns are `VIRTUAL` by default, so write `STORED` when you need it |
| 19 | `REPACK (CONCURRENTLY)` rebuilds a table without blocking it; `INSERT … ON CONFLICT DO SELECT`; JIT is off by default |

## `ALTER TABLE` lock levels

Unless noted, `ALTER TABLE` takes `ACCESS EXCLUSIVE`, which blocks reads and writes. What matters is **how long** it is held.

| Statement | Lock | Duration |
|---|---|---|
| `ADD COLUMN`, nullable or with a constant default | `ACCESS EXCLUSIVE` | Instant |
| `ADD COLUMN` with an identity, a `STORED` generated value, or a volatile default | `ACCESS EXCLUSIVE` | Rewrites the table |
| `DROP COLUMN`, `RENAME`, `SET DEFAULT` | `ACCESS EXCLUSIVE` | Instant |
| `ALTER COLUMN … TYPE` | `ACCESS EXCLUSIVE` | Usually rewrites. `VARCHAR(n)` to a larger `n` or to `TEXT` does not |
| `SET NOT NULL` | `ACCESS EXCLUSIVE` | Scans the table, unless a valid `CHECK` proves there are no nulls |
| `ADD CONSTRAINT … CHECK` | `ACCESS EXCLUSIVE` | Scans. Instant with `NOT VALID` |
| `ADD CONSTRAINT … FOREIGN KEY` | `SHARE ROW EXCLUSIVE` on **both** tables (blocks writes) | Scans. Instant with `NOT VALID` |
| `ADD CONSTRAINT … USING INDEX` | `ACCESS EXCLUSIVE` | Instant for `UNIQUE`. A primary key scans if a column still allows nulls |
| `VALIDATE CONSTRAINT` | `SHARE UPDATE EXCLUSIVE` | Scans, but reads and writes continue |
| `ATTACH PARTITION` | `SHARE UPDATE EXCLUSIVE` on the parent | Scans the new partition, unless a `CHECK` matches its bounds |

"Instant" still means waiting for the lock first.

## Identifier truncation

Names over 63 bytes are cut with only a `NOTICE`. The abbreviation rule is in [SKILL.md](../../SKILL.md#naming). After applying migrations in CI, fail if this returns rows. It finds names that fill all 63 bytes without following the rule:

```sql
SELECT 'constraint' AS kind, conname::text AS name FROM pg_constraint
WHERE connamespace = 'public'::regnamespace AND octet_length(conname::text) = 63 AND conname::text !~ '_[0-9a-f]{8}$'
UNION ALL
SELECT 'relation', relname::text FROM pg_class
WHERE relnamespace = 'public'::regnamespace AND octet_length(relname::text) = 63 AND relname::text !~ '_[0-9a-f]{8}$';
```

Also fail when the migration output contains `will be truncated`.

## Types

- **`TEXT`** by default. Use `VARCHAR(n)` only when the limit is a real rule; there is no difference in speed.
- **`TIMESTAMPTZ`** takes 8 bytes and shows values in the session time zone. Set that to `UTC` for applications. See [modeling.md](../modeling.md#dates-and-times).
- **`NUMERIC(p,s)`** is exact, but slower than integers. Without a precision it accepts any scale. Avoid the `money` type: its output depends on the server's locale.
- **`BIGINT`** for counters and internal IDs. An `INTEGER` key runs out at about 2.1 billion.
- **`UUID`**, never `TEXT`, for UUIDs: 16 bytes instead of 36.
- `CHAR(n)` only for fixed-length codes such as currencies.

## `JSONB`

Good for data whose structure you do not control or do not query: provider payloads, settings, event bodies.

**Do not use it** when a field is filtered or joined regularly, needs a constraint or a foreign key, or is updated often: each update rewrites the whole value. Promote such a field to a column.

```sql
CREATE INDEX idx_webhook_events_payload_gin ON webhook_events USING gin (payload jsonb_path_ops);
SELECT id FROM webhook_events WHERE payload @> '{"type": "invoice.paid"}';
```

`jsonb_path_ops` is smaller and faster but supports only containment and JSON path operators. For equality on one key, use a B-tree index on `(payload->>'type')`. Use `JSONB`, not `JSON`, unless the exact original text matters.

## Concurrent operations

Rules for `CREATE` and `DROP INDEX CONCURRENTLY` are in [indexes.md](../indexes.md#creating-and-dropping-on-a-live-postgresql-table). PostgreSQL also offers:

- `REINDEX INDEX CONCURRENTLY` for a bloated or invalid index. If it fails, it leaves an extra index ending in `_ccnew` (drop it and retry) or `_ccold` (the rebuild worked; just drop it).
- `REFRESH MATERIALIZED VIEW CONCURRENTLY`, which needs a unique index on the view.
- `DETACH PARTITION … CONCURRENTLY`.

`VACUUM`, `CREATE DATABASE`, and `ALTER SYSTEM` cannot run inside a transaction block either.

## Plans and statistics

| Tool | Use |
|---|---|
| `EXPLAIN (ANALYZE, BUFFERS)` | One query. How to read it: [indexes.md](../indexes.md#reading-a-plan) |
| `pg_stat_statements` | Which queries use the most total time. Start here |
| `auto_explain` | Plans of slow queries in production logs |
| `pg_stat_activity`, `pg_blocking_pids(pid)` | Who is waiting, and for whom |
| `pg_stat_user_tables` | Dead rows, last autovacuum, sequential scans |

```sql
-- Blocked sessions and what blocks them
SELECT pid, pg_blocking_pids(pid) AS blocked_by, now() - query_start AS waiting, left(query, 80) AS query
FROM pg_stat_activity
WHERE cardinality(pg_blocking_pids(pid)) > 0;
```

- Run `ANALYZE <table>` after a large backfill or import. The planner otherwise uses old statistics until autovacuum runs.
- For correlated columns, use `CREATE STATISTICS … (dependencies) ON city, country FROM addresses`.
- On busy tables, lower `autovacuum_vacuum_scale_factor` for that table instead of running `VACUUM FULL`, which locks it completely.
