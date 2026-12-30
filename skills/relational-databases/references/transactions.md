# Transactions and consistency

## Isolation

Default to **`READ COMMITTED`**. Each statement sees data committed before it started, so two statements in one transaction can see different data.

| Need | Use |
|---|---|
| Change one row based on its current value | One atomic statement: `UPDATE … SET stock = stock - 1 WHERE id = $1 AND stock > 0` |
| Read, decide in code, then write | `READ COMMITTED` with a lock or a version column |
| Several reads that must agree, such as a report | `REPEATABLE READ` |
| A rule across several rows that no constraint can express | `SERIALIZABLE` |

**Use `REPEATABLE READ` or `SERIALIZABLE` only with a retry loop.** PostgreSQL aborts conflicting transactions with SQLSTATE `40001`. Also retry deadlocks (`40P01`).

- Retry the **whole transaction**, including the reads and the decisions, not only the failed statement.
- Limit attempts (for example 3 to 5), with exponential backoff and jitter.
- Keep side effects such as emails outside the function that is retried.

SQLite has a different model: one writer at a time and snapshot reads in WAL mode. See [sqlite.md](engines/sqlite.md#concurrency).

## Locking

**Optimistic** is the default for user edits, where conflicts are rare:

```sql
UPDATE documents SET body = $1, version = version + 1 WHERE id = $2 AND version = $3;
```

If it updates 0 rows, someone else changed the row. Reload and tell the user (HTTP 409), or merge.

**Pessimistic** is for frequent conflicts or when the work cannot be repeated:

```sql
SELECT id, balance FROM accounts WHERE id = $1 FOR UPDATE;
```

- Use `FOR NO KEY UPDATE` when you do not change key columns. It does not block inserts of child rows.
- Lock only the rows you will change, as late as possible.
- `NOWAIT` fails at once. It suits interactive requests.

**Preventing deadlocks:**

- Lock rows in a fixed order everywhere: `… WHERE id = ANY($1) ORDER BY id FOR UPDATE`.
- Touch tables in the same order in every code path.
- Index the columns of updates and foreign keys, so fewer rows are locked.

## Job queues

```sql
WITH next_jobs AS (
  SELECT id FROM jobs
  WHERE status = 'pending' AND run_at <= now()
  ORDER BY run_at
  LIMIT 10
  FOR UPDATE SKIP LOCKED
)
UPDATE jobs j SET status = 'running', started_at = now()
FROM next_jobs n
WHERE j.id = n.id
RETURNING j.id, j.payload;
```

- `SKIP LOCKED` lets several workers take different rows without waiting. Use it only for queues, because it returns an incomplete view of the data.
- Commit the claim first, then do the work outside the transaction.
- Return jobs to `pending` when `started_at` is too old, since a worker may have died. Jobs can therefore run twice, so make them idempotent.
- **SQLite has no `SKIP LOCKED`.** Use one worker, or claim with `UPDATE … RETURNING` inside `BEGIN IMMEDIATE`.

## Idempotency

Any request or message can arrive twice. Let a unique constraint decide, not a previous `SELECT`:

```sql
INSERT INTO idempotency_keys (idempotency_key, request_hash)
VALUES ($1, $2)
ON CONFLICT (idempotency_key) DO NOTHING
RETURNING id;
```

- If it returns a row, this is the first call: do the work and save the response **in the same transaction**.
- If it returns nothing, return the saved response. If `request_hash` is different, reject the request, because the key was reused for something else.
- Scope the key to the user or tenant, and delete old keys on a schedule.

## Transactional outbox

Writing to the database and publishing to a broker are two systems, so one can fail after the other succeeds. Store the event in the same transaction as the change, and publish it afterwards:

```sql
CREATE TABLE outbox_events (
  id             UUID        NOT NULL DEFAULT uuidv7(),
  aggregate_type TEXT        NOT NULL,
  aggregate_id   TEXT        NOT NULL,
  event_type     TEXT        NOT NULL,
  payload        JSONB       NOT NULL,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  published_at   TIMESTAMPTZ,
  CONSTRAINT pk_outbox_events PRIMARY KEY (id)
);
CREATE INDEX idx_outbox_events_id_partial ON outbox_events (id) WHERE published_at IS NULL;
```

**Default publisher: polling with `SKIP LOCKED`.**

```sql
SELECT id, event_type, aggregate_id, payload
FROM outbox_events
WHERE published_at IS NULL
ORDER BY id
LIMIT 100
FOR UPDATE SKIP LOCKED;
```

Publish the batch, set `published_at`, then commit. This is the one accepted case of a network call inside a transaction, so keep batches small and set a short timeout on the broker client.

- Delivery is **at least once**: a crash after publishing sends the event again. Consumers deduplicate by event `id`.
- Several publishers do not keep global order. If order matters per aggregate, use one publisher or partition by `aggregate_id`.
- Use public IDs in payloads that leave the system.
- Delete published rows in batches. Consider change data capture only when polling is measurably too slow.
