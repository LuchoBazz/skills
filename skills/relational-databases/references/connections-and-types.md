# Boundaries, connections, and types

## What belongs where

| Database | ORM or query builder | Application |
|---|---|---|
| Referential integrity, uniqueness, value ranges | Mapping rows to objects | Business workflows and decisions |
| Generated IDs and `created_at` defaults | Simple CRUD and composable filters | Calls to other services |
| Atomic updates of several rows | Typed query results | Formatting, localization, parsing user input |
| Filtering, joining, aggregating large sets | Migration history | Authorization (row-level security can be a second barrier) |

- Write SQL directly when the ORM hides what matters: window functions, bulk upserts, `FOR UPDATE SKIP LOCKED`, reports.
- Do not load rows into memory to filter, count, or sum them.
- Avoid business logic in triggers. It is invisible from the code and hard to test. Audit triggers are the accepted exception ([modeling.md](modeling.md#history-and-audit)).

## Connection pools

```text
pool_max = floor((max_connections - reserved) / (max_instances × processes_per_instance × pools_per_process))
```

- `reserved`: superuser slots, migrations, background workers, monitoring, and BI tools.
- `max_instances`: the autoscaling maximum **plus the extra instances of a rolling deploy**, not today's count.

Example: `max_connections = 200`, 40 reserved, 10 instances that briefly double during a deploy, one process and one pool each: `floor(160 / 20) = 8`.

The formula is a ceiling, not a target. More active connections than the server can run at once only add contention, so start with a total of about twice the database's CPU cores, then measure. If the result is below about 5 per instance, add PgBouncer instead of raising `max_connections`.

### Timeouts

Set all of them. Several drivers wait forever by default.

| Timeout | Starting point | Protects against |
|---|---|---|
| Acquire or connect | 2–5 s | Requests piling up behind an exhausted pool |
| `statement_timeout` | 5–30 s for web traffic | Runaway queries |
| `lock_timeout` | 1–5 s | Waiting behind a blocked row or table |
| `idle_in_transaction_session_timeout` | 10–60 s | A forgotten transaction that holds locks |
| Pool idle timeout | 10 s–10 min | Unused connections |

Keep `lock_timeout` below `statement_timeout`, and both below the HTTP request timeout. Otherwise the client leaves while the query keeps running.

`node-pg` has no connection timeout by default (`connectionTimeoutMillis: 0`) and a pool of 10. SQLx also defaults to 10 connections, with a 30 s `acquire_timeout`.

### PgBouncer in transaction mode

Each transaction may use a different server connection, so session state does not survive: `SET` without `LOCAL`, session advisory locks, `LISTEN`, temporary tables, and SQL-level `PREPARE`.

- **Prepared statements:** PgBouncer 1.21+ supports protocol-level prepared statements in transaction mode when `max_prepared_statements` is above 0. The default is 200 since 1.24, and it was 0 (disabled) before. On older versions, disable named prepared statements in the driver.
- **After DDL**, a changed result type can cause `cached plan must not change result type`. Select explicit columns instead of `*`, and run `RECONNECT` in the PgBouncer console if it happens.
- **Run migrations on a direct connection.** They rely on session settings and advisory locks.
- With PgBouncer, apply the formula to its `default_pool_size` and pools. Application pools can then be larger.

## Typed contracts

The types in the code must hold every value the column can hold.

| Language | `BIGINT` | `UUID` |
|---|---|---|
| TypeScript | `string` or `bigint`, never `number`: it exceeds `Number.MAX_SAFE_INTEGER`, and `node-pg` returns it as a string | `string` |
| Rust | `i64` | `uuid::Uuid` |
| Python | `int` | `uuid.UUID` |
| Ruby | `Integer` | `String` |

- Do not enable options that parse `BIGINT` into a JavaScript `number`, such as `parseInt8`.
- `NUMERIC` needs a decimal type: a string plus a decimal library in TypeScript (`node-pg` returns a string), `rust_decimal::Decimal` or `BigDecimal` in Rust, `Decimal` in Python, `BigDecimal` in Ruby.
- Nullable columns map to nullable types. A type that says "never null" over a nullable column is a bug.
- Generate types from the schema where the tool supports it, and fail CI when they are out of date.
