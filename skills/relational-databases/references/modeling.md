# Relational modeling

Contents: [Normalization](#normalization-and-keys) · [Integrity](#referential-integrity) · [Money](#money) · [Dates and times](#dates-and-times) · [Enums](#enums-lookup-tables-or-check) · [Soft delete](#soft-delete) · [History](#history-and-audit) · [Multi-tenancy](#multi-tenancy) · [Partitioning](#partitioning)

## Normalization and keys

- Start in third normal form: each fact lives in one place and depends on the key of its table.
- Denormalize only for a measured read problem, and write down how the copy stays correct.
- A price copied into `order_items` is not duplication. It records what was agreed at that moment.
- Give natural keys (email, SKU, ISO code) a `UNIQUE` constraint, not the primary key role. They change.
- Join tables have their own key plus `UNIQUE` on the pair of foreign keys, so a link cannot be repeated.
- Avoid entity-attribute-value tables, comma-separated lists, and polymorphic `(type, id)` references. None of them can have a foreign key. For polymorphism, use one nullable foreign key per target and `CHECK (num_nonnulls(post_id, photo_id) = 1)` in PostgreSQL.

## Referential integrity

Choose `ON DELETE` on purpose:

| Action | Use when | Example |
|---|---|---|
| `RESTRICT` (safe default) | The child has value of its own | `orders` → `users` |
| `CASCADE` | The child is meaningless alone and the number of rows is small | `order_items` → `orders` |
| `SET NULL` | The link is optional | `tickets.assignee_id` |

- `CASCADE` over a large tree locks and deletes many rows in one transaction. Delete in batches instead.
- PostgreSQL and SQLite do not index foreign key columns for you. Without an index, every parent delete scans the child table.
- A nullable column in a `CHECK` passes when the value is `NULL`. Add `NOT NULL` if absence is not allowed.

## Money

Always store the currency next to the amount, and never add amounts in different currencies.

| Choice | Use when |
|---|---|
| Integer minor units (`amount_minor BIGINT`) | Amounts match what a payment provider charges, with no fractions of a cent |
| `NUMERIC(19,4)` | You need sub-cent precision: unit prices, taxes, interest, exchange results |

- Pick one per domain. Converting between them on each request causes rounding errors.
- Minor units depend on the currency: JPY has 0 decimals, KWD has 3. Do not assume 100.
- In SQLite, always use integer minor units. `NUMERIC` there is an affinity, and fractions are stored as floating point.

```sql
amount        NUMERIC(19,4) NOT NULL,
currency_code CHAR(3)       NOT NULL,
CONSTRAINT ck_payments_amount_positive CHECK (amount > 0)
```

## Dates and times

| Database | Column type | Notes |
|---|---|---|
| PostgreSQL | `TIMESTAMPTZ` | Converts the input to UTC. The original offset is **not** kept |
| PostgreSQL, date only | `DATE` | Calendar dates such as birthdays; no time, no time zone |
| MySQL / MariaDB | `DATETIME(6)`, always written in UTC by the application | `TIMESTAMP` ends in 2038 in MySQL and in MariaDB before 11.5 (2106 from 11.5 on 64-bit platforms) |
| SQLite | `TEXT` (ISO 8601 in UTC) or `INTEGER` (Unix epoch) | Choose one per database and document it, including the epoch unit |

**Always use `TIMESTAMPTZ` in PostgreSQL, never `TIMESTAMP WITHOUT TIME ZONE`, for application data.** The type without a time zone silently ignores any offset in the input: `10:00+05:00` is stored as `10:00`. Its value is then interpreted in the session time zone whenever it is compared with or cast to `TIMESTAMPTZ`, so results change when that setting changes.

- Need the user's original zone? Store its IANA name (`America/Bogota`) in a separate column. An offset is not enough, because it changes with daylight saving time.
- For future local events ("9:00 in Madrid next June"), store the local time and the zone name, and derive the UTC instant. Governments change time zone rules.
- Use half-open ranges: `created_at >= :start AND created_at < :end`. `BETWEEN` counts midnight twice.
- `created_at` has a database default. `updated_at` needs the ORM or a trigger; a default does not update it.

## Enums, lookup tables, or CHECK

| Option | Use when | Cost |
|---|---|---|
| `TEXT` + `CHECK (status IN (...))` | Small set that changes together with the code. **Default** | Changing it means replacing the constraint |
| Lookup table + foreign key | Values have attributes, are edited without a deploy, or are shared by several tables | One more join |
| Native `ENUM` | Set that is practically fixed | In PostgreSQL you can add values but not remove or reorder them, and a new value cannot be used in the transaction that added it |

## Soft delete

Use `deleted_at` only when there is a real need: users can restore the record, or other rows must keep referring to it. For traceability alone, use a history table.

Pitfalls:

- **Uniqueness:** a plain `UNIQUE (email)` blocks a new sign-up with a deleted user's email. Use a partial unique index instead:

  ```sql
  CREATE UNIQUE INDEX idx_users_email_partial ON users (email) WHERE deleted_at IS NULL;
  ```

- **Leaks:** every query must filter `deleted_at IS NULL`. Use a view or a default ORM scope, and check raw SQL.
- **Foreign keys:** `ON DELETE` never runs, so children of a deleted parent stay active.
- **Privacy:** soft delete does not satisfy an erasure request. Plan a real purge.

## History and audit

**Default: an append-only table**, written by the application in the same transaction as the change. It knows the actor and the reason, which a trigger does not.

```sql
CREATE TABLE order_changes (
  id         UUID        NOT NULL DEFAULT uuidv7(),
  order_id   BIGINT      NOT NULL,
  action     TEXT        NOT NULL,
  changed_by BIGINT,
  changed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  old_values JSONB,
  new_values JSONB,
  CONSTRAINT pk_order_changes PRIMARY KEY (id),
  CONSTRAINT ck_order_changes_action CHECK (action IN ('insert', 'update', 'delete'))
);
CREATE INDEX idx_order_changes_order_id_changed_at ON order_changes (order_id, changed_at);
```

- There is deliberately no foreign key to `orders`: the history must survive a delete.
- Enforce append-only with privileges: the application role gets `INSERT` and `SELECT` only.
- Do not copy secrets or personal data that you must later erase.

**Alternative: triggers.** Use them when several applications or people write to the table directly and no change may be missed. Pass the actor with `SET LOCAL app.user_id = '...'` and read it with `current_setting('app.user_id', true)`. The cost is hidden logic and slower bulk writes.

## Multi-tenancy

Default to a shared schema with `tenant_id NOT NULL` on every tenant table, as the first column of composite indexes and unique constraints. PostgreSQL row-level security is a good second barrier: set the tenant with `SET LOCAL` inside the transaction, and use `FORCE ROW LEVEL SECURITY`, because table owners bypass policies by default.

## Partitioning

Consider it only for very large tables with a natural range, mainly to drop old data cheaply. In PostgreSQL, the primary key and every unique constraint must include the partition key, for example `PRIMARY KEY (id, created_at)`. Partitioning does not fix a missing index.
