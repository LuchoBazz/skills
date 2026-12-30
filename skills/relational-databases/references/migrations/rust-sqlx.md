# Rust migrations (SQLx)

PostgreSQL and SQLite. Diesel and SeaORM are out of scope. Read [safe-migrations.md](safe-migrations.md) first. Checked against SQLx 0.9.1.

## Workflow

Migrations are plain SQL files, and the SQL is the source of truth for the types.

```bash
sqlx database create
sqlx migrate add -r create_orders   # creates <timestamp>_create_orders.up.sql and .down.sql
sqlx migrate run
sqlx migrate info                   # applied, pending, and checksum mismatches
sqlx migrate revert                 # runs the last .down.sql
cargo sqlx prepare --workspace      # refreshes .sqlx/ after changing a query or the schema
```

- **Use reversible migrations (`-r`)** from the first one. Later `migrate add` calls then infer the type.
- The CLI reads `DATABASE_URL` from the environment or `.env`. Commit `.env.example`, never `.env`.
- Keep the CLI and the crate on the same minor version.
- Production: run `sqlx migrate run` as a deploy step on a direct connection, or embed the files with `sqlx::migrate!()`. SQLx takes a lock on PostgreSQL, so parallel starts are safe, but a slow migration still delays the start.
- `migrate!()` embeds files at compile time. Generate a `build.rs` with `sqlx migrate build-script`, or Cargo may miss a new file.

## Transactions

Each migration runs in a transaction by default. For statements that cannot, make this the **first line** of the file, with nothing before it:

```sql
-- no-transaction
CREATE INDEX CONCURRENTLY idx_orders_customer_id ON orders (customer_id);
```

- **One statement per file.** The file is sent as one string, and PostgreSQL treats several statements in one string as a single transaction, so `CONCURRENTLY` and `VACUUM` fail even with the comment.
- For that reason you cannot put `SET lock_timeout` in the same file. Set it for the connection, for example with `?options[lock_timeout]=3s` in the URL, or for the migration role.
- The `.down.sql` file needs its own comment (`-- no-transaction`, then `DROP INDEX CONCURRENTLY …`).
- If it fails, SQLx does not record it, but the database may keep an `INVALID` index. Drop it before you retry.
- On SQLite, the comment works from SQLx 0.9. You need it for a table rebuild, because `PRAGMA foreign_keys = OFF` has no effect inside a transaction. Then write `BEGIN` and `COMMIT` yourself, as shown in [sqlite.md](../engines/sqlite.md#rebuilding-a-table).

## Checksums and drift

`_sqlx_migrations` stores a checksum for every applied file. On each run, SQLx reports:

- `previously applied but has been modified`: someone edited an applied file. Restore it and add a new migration. Do not update the checksum by hand.
- `previously applied but is missing`: the database is ahead of this branch, or a file was deleted. `ignore_missing` hides this, so use it only when several apps share one database.

Line endings change the checksum. Add `*.sql text eol=lf` to `.gitattributes`.

SQLx detects changed files, not manual changes to the database. To detect those, compare `pg_dump --schema-only` of production with a freshly migrated database.

## Compile-time queries

- Use `query!`, `query_as!`, and `query_scalar!`. They check SQL and types against a real database, or against the saved `.sqlx/` data.
- Commit `.sqlx/`. In CI and Docker, set `SQLX_OFFLINE=true`, because a present `DATABASE_URL` takes priority.
- The macros do not check whether a bound parameter may be null.
- If nullability is inferred wrong, override it in the alias: `SELECT total AS "total!"` (not null) or `"total?"` (nullable).
- Use `QueryBuilder` with `push_bind` for dynamic SQL, never `format!`.
- Test the queries against the same engine as production. The macros for PostgreSQL and SQLite infer different types.

CI:

```bash
sqlx database create
sqlx migrate run
cargo sqlx prepare --workspace --check -- --all-targets --all-features
SQLX_OFFLINE=true cargo test --workspace
```

## Connections

- SQLite: SQLx enables `foreign_keys` and a 5 s `busy_timeout` by default, but not WAL. Set `.journal_mode(SqliteJournalMode::Wal)`.
- PostgreSQL: enable the `uuid` feature, plus `chrono` or `time`, and `rust_decimal` or `bigdecimal` for `NUMERIC`.
- A `Transaction` rolls back when it is dropped. Call `commit()` explicitly, and do not hold it across calls to other services.