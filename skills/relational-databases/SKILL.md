---
name: relational-databases
description: >-
  Guides schema design, migrations, indexing, caching, transactions, and code review for relational databases (PostgreSQL, SQLite, MySQL/MariaDB) in TypeScript/NestJS, Rust/SQLx, Python, and Ruby projects. Use whenever the user designs or reviews a schema, writes DDL or a migration, chooses a primary key (UUIDv7, BIGINT, public_id), adds an index, investigates a slow query, Seq Scan, or N+1, deals with locking, deadlocks, a transaction, or an isolation level, adds caching, an outbox, or a connection pool, or stores money, phone numbers, dates, or enums. Also use for schema review of any PR that touches SQL, TypeORM, MikroORM, Drizzle, Kysely, SQLx, or Active Record, even if the user only says "add a column" or "create a table".
---

# Relational databases

Design schemas that stay correct under concurrency, and change them without downtime. The database outlives every application version that talks to it, so integrity belongs in the schema and every change must be safe while old code is still running.

## Workflow

1. **Detect the engine and version** (see below). Many rules depend on it.
2. **Read only the references the task needs** (see the table below).
3. **Follow the existing project.** Match its migration tool, naming, and types. Do not rewrite an existing schema to fit this guide unless asked.
4. **Write the change**, applying the core rules.
5. **Check it** against the checklists at the end of this file.
6. **Report** your decisions: the primary key report after any DDL, plus anything you assumed or could not verify.

### Detect the engine

Look in this order: ORM or `sqlx` configuration, the scheme of `DATABASE_URL` (`postgres://`, `mysql://`, `sqlite:`), the Docker Compose or CI image tag, then existing migrations. The image tag usually gives the version.

Never print credentials. Read only the scheme of a connection string, for example with `sed -nE 's/^DATABASE_URL=["'\'']?([a-z0-9+]+):.*/\1/p' .env`.

Ask the user only if the engine, or a version that changes the output, is still unclear. PostgreSQL 17 vs. 18 matters because it decides how UUIDv7 is generated.

## References

| Read | When |
|---|---|
| [connections-and-types.md](references/connections-and-types.md) | Deciding database vs. application responsibility, sizing a pool, setting timeouts, using PgBouncer, mapping IDs or decimals to language types |
| [modeling.md](references/modeling.md) | Creating or reviewing tables: keys, constraints, money, dates and times, enums, soft delete, history, multi-tenancy, partitioning |
| [phone-numbers.md](references/phone-numbers.md) | Any column, input, or integration that holds a phone number |
| [primary-keys.md](references/primary-keys.md) | Writing DDL with a primary key, adding `public_id`, or changing an existing key |
| [indexes.md](references/indexes.md) | Adding or dropping an index, slow queries, reading a plan, N+1 |
| [transactions.md](references/transactions.md) | Isolation, locks, deadlocks, idempotency, job queues, outbox |
| [caching.md](references/caching.md) | Putting Redis or another cache in front of the database |
| [examples.md](references/examples.md) | Bad vs. good pairs, useful for review comments |
| [migrations/safe-migrations.md](references/migrations/safe-migrations.md) | Any migration on a table that already has data |
| [migrations/typescript-nestjs.md](references/migrations/typescript-nestjs.md) | TypeORM, MikroORM, Drizzle, or Kysely |
| [migrations/rust-sqlx.md](references/migrations/rust-sqlx.md) | SQLx on PostgreSQL or SQLite |
| [migrations/ruby-rails.md](references/migrations/ruby-rails.md) | Rails with Active Record on PostgreSQL or SQLite |
| [migrations/framework-template.md](references/migrations/framework-template.md) | A framework with no guide yet (Alembic, Django, Sequel) |
| [engines/postgresql.md](references/engines/postgresql.md) | PostgreSQL: lock levels, types, `JSONB`, statistics tools, version differences |
| [engines/sqlite.md](references/engines/sqlite.md) | SQLite: pragmas, affinity, `ALTER TABLE` limits, single writer |
| [engines/engine-template.md](references/engines/engine-template.md) | MySQL, MariaDB, SQL Server, or another engine |

A migration task normally needs three files: the safe-migration rules, one framework file, and one engine file.

## Core rules

1. **The schema enforces integrity.** Every relationship has a `FOREIGN KEY` with an explicit `ON DELETE`. Every invariant the database can express uses `NOT NULL`, `UNIQUE`, or `CHECK`. Application validation improves error messages; it does not replace constraints, because concurrent requests can both pass it.
2. **Use exact types.** Never use floating point for money. Never store a moment in time without a defined time zone. Never store a phone number as a number or as raw user input.
3. **Every schema change must work with the previous application version.** Expand, migrate, then contract in a later release.
4. **Never run an autogenerated migration without reading its SQL.** Generators do not know the table size, and they often turn a rename into drop plus add.
5. **Every index answers a named query.** If you cannot point to the query, do not add the index.
6. **Keep transactions short.** Do not make network calls while one is open.
7. **The database is the source of truth.** A cache can be emptied at any time without losing data.

## Primary keys

**Scope.** Apply these rules to new DDL. When you review an existing schema or PR, report deviations as non-blocking warnings, never as blockers: changing a live key is expensive and rarely urgent.

**Default: UUIDv7** as the only key, with a database-generated `DEFAULT`. It is globally unique and time-ordered, so inserts stay at the end of the index.

**Exception: the hybrid strategy.** UUIDv7 stores its creation time in the first 48 bits. Anyone who sees the ID learns when the record was created and can estimate business volume. Hybrid tables hide that:

- `id`: internal `BIGINT` identity primary key. Foreign keys reference this column.
- `public_id`: random UUIDv4, `NOT NULL`, with the constraint `uq_<table>_public_id`. The constraint already creates an index, so do not add another. This is the only ID that leaves the system through APIs or URLs.

**Choose per table, first match wins:**

| # | Condition | Scheme |
|---|---|---|
| 1 | The engine is SQLite | `INTEGER PRIMARY KEY` (engine exception) |
| 2 | The user explicitly asks for hybrid | Hybrid |
| 3 | The entity is sensitive **and** exposed, or you are unsure about either | Hybrid |
| 4 | Everything else: logs, audit tables, join tables, internal catalogs | UUIDv7 |

- **Sensitive:** it represents people or economic activity, such as users, customers, orders, transactions, payments, invoices, subscriptions, or tickets. Infer this yourself; do not ask the user to classify entities.
- **Exposed:** its ID could plausibly appear in a URL, an API response, or a shared link.
- **Child tables do not inherit sensitivity.** `order_items` counts only if its own ID is exposed.
- **One scheme per table.** Never combine a UUIDv7 key with a `public_id`.
- **Not for performance.** If `BIGINT` would only be faster, mention it in a note and keep UUIDv7.

**How the ID is generated:**

| Engine | UUIDv7 | Hybrid `public_id` |
|---|---|---|
| PostgreSQL 18+ | `DEFAULT uuidv7()` | `DEFAULT gen_random_uuid()` |
| PostgreSQL 14–17 | `DEFAULT generate_uuidv7()`, a function you create | `DEFAULT gen_random_uuid()` |
| MySQL / MariaDB | Application, stored as `BINARY(16)` | Application (UUIDv4), stored as `BINARY(16)` |
| SQLite | Not used | Not used; warn that exposed IDs are enumerable |

DDL for each engine, the PostgreSQL function, and the procedures for live tables are in [primary-keys.md](references/primary-keys.md). SQL examples in the references use `uuidv7()`; on PostgreSQL 14–17, write `generate_uuidv7()` instead.

**Make the choice visible.** Put a comment on every hybrid table:

```sql
-- public_id UUIDv4: ID is exposed in the API and the timestamp is sensitive
```

After generating DDL, end with this report so the user can correct a wrong inference:

```text
Primary keys
- Hybrid (BIGINT + public_id): users, orders (sensitive, appear in URLs)
- UUIDv7: order_items, audit_logs (internal IDs)
- Engine exception: none
```

## Naming

- Lowercase `snake_case`. Plural tables (`orders`). Descriptive columns, never `data1` or `val`.
- Foreign keys: `<singular_entity>_id` (`customer_id`). Add a role when there are several: `billing_address_id`.
- Booleans read as a statement: `is_active`, `has_paid`. Timestamps end in `_at`, calendar dates in `_on` or `_date`.

| Object | Pattern | Example |
|---|---|---|
| Primary key | `pk_<table>` | `pk_orders` |
| Foreign key | `fk_<table>_<column>` | `fk_orders_customer_id` |
| Unique constraint | `uq_<table>_<columns>` | `uq_users_email` |
| Check | `ck_<table>_<rule>` | `ck_orders_total_positive` |
| Index | `idx_<table>_<columns>[_partial\|_gin\|_gist]` | `idx_users_email`, `idx_orders_status_partial`, `idx_documents_body_gin` |

These patterns apply to handwritten SQL. When a framework generates names, keep its convention; mixing two conventions in one schema causes spurious diffs.

**Long names.** PostgreSQL silently truncates identifiers at 63 bytes, so two long names can collide. If a name is longer than 63 bytes, use its first 54 bytes, then `_`, then the first 8 hex characters of the MD5 of the full name:

```sql
SELECT left(name, 54) || '_' || left(md5(name), 8)
FROM (VALUES ('fk_subscription_invoice_line_item_adjustments_original_invoice_line_item_id')) AS t (name);
```

The same input always gives the same name. Check name length in CI; the query is in [postgresql.md](references/engines/postgresql.md#identifier-truncation).

## Reviewing a schema or PR

Report findings in two groups, each with the file, the problem, its consequence, and a concrete fix:

- **Blocking:** possible data loss or corruption, a missing constraint that allows invalid data, a lock or table rewrite that can stop a live table, a change that breaks the running version, or an irreversible step mixed with others.
- **Warning:** primary key scheme, naming, an unused index, or style.

If you do not know the table size or traffic, say so and assume the table is large and live.

## Checklists

### Pull request

- [ ] Each new table has a primary key scheme from this guide, and the report lists it.
- [ ] Each foreign key has an explicit `ON DELETE` and a supporting index where queries or parent deletes need one.
- [ ] Money, timestamps, and phone numbers follow their type rules.
- [ ] Each new index names the query it serves.
- [ ] Queries in loops were checked for N+1.
- [ ] Multi-step writes run in one transaction and are safe to retry.
- [ ] No internal `BIGINT` ID appears in an API response, URL, or log sent to third parties.
- [ ] Cached data has an invalidation path and a TTL.

### Before running a migration

- [ ] The generated SQL was read, not only the ORM diff.
- [ ] The lock level and any table rewrite are known for each statement.
- [ ] `lock_timeout` and `statement_timeout` are set.
- [ ] The previous application version works with the new schema.
- [ ] Schema change, backfill, and destructive step are in separate migrations.
- [ ] The rollback was tested, or the step is documented as irreversible.
- [ ] It ran on a copy with production-like volume.
- [ ] Non-transactional steps have a check for `INVALID` indexes afterwards.
