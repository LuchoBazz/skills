# Primary keys

How to implement the scheme chosen in [SKILL.md](../SKILL.md#primary-keys). The rules for choosing between UUIDv7 and hybrid live there.

Contents: [PostgreSQL 18+](#postgresql-18) · [PostgreSQL 14–17](#postgresql-1417) · [MySQL and MariaDB](#mysql-and-mariadb) · [SQLite](#sqlite) · [Add public_id to a live table](#add-public_id-to-a-live-table) · [Change a primary key](#change-a-primary-key-on-a-live-table)

## PostgreSQL 18+

`uuidv7()` is built in. The example has one hybrid table and one UUIDv7 child:

```sql
-- public_id UUIDv4: ID is exposed in the API and the timestamp is sensitive
CREATE TABLE orders (
  id          BIGINT        GENERATED ALWAYS AS IDENTITY,
  public_id   UUID          NOT NULL DEFAULT gen_random_uuid(),
  customer_id BIGINT        NOT NULL,
  status      TEXT          NOT NULL DEFAULT 'pending',
  created_at  TIMESTAMPTZ   NOT NULL DEFAULT now(),
  CONSTRAINT pk_orders PRIMARY KEY (id),
  CONSTRAINT uq_orders_public_id UNIQUE (public_id),
  CONSTRAINT fk_orders_customer_id FOREIGN KEY (customer_id) REFERENCES customers (id) ON DELETE RESTRICT,
  CONSTRAINT ck_orders_status CHECK (status IN ('pending', 'paid', 'cancelled'))
);

CREATE TABLE order_items (
  id         UUID          NOT NULL DEFAULT uuidv7(),
  order_id   BIGINT        NOT NULL,
  quantity   INTEGER       NOT NULL,
  unit_price NUMERIC(19,4) NOT NULL,
  currency_code CHAR(3)    NOT NULL,
  CONSTRAINT pk_order_items PRIMARY KEY (id),
  CONSTRAINT fk_order_items_order_id FOREIGN KEY (order_id) REFERENCES orders (id) ON DELETE CASCADE,
  CONSTRAINT ck_order_items_quantity_positive CHECK (quantity > 0)
);
CREATE INDEX idx_orders_customer_id ON orders (customer_id);
CREATE INDEX idx_order_items_order_id ON order_items (order_id);
```

- Use `GENERATED ALWAYS AS IDENTITY`, never `serial` or `bigserial`. `ALWAYS` rejects accidental manual IDs, and the sequence belongs to the column.
- The API looks up `WHERE public_id = $1` once, then joins on `id`.

## PostgreSQL 14–17

There is no built-in function, so create this one in the first migration. It needs no extension: `gen_random_uuid()` has been in the core since version 13.

```sql
CREATE FUNCTION public.generate_uuidv7(ts TIMESTAMPTZ DEFAULT clock_timestamp())
RETURNS UUID
LANGUAGE plpgsql
VOLATILE
PARALLEL SAFE
AS $$
DECLARE
  micros     BIGINT := floor(extract(epoch FROM ts) * 1000000)::BIGINT;
  millis     BIGINT := micros / 1000;
  -- Sub-millisecond part scaled to 12 bits, so IDs also sort within one millisecond.
  sub_millis INTEGER := ((micros % 1000) * 4096 / 1000)::INTEGER;
  -- A random UUIDv4 already has the correct variant bits.
  bytes      BYTEA := uuid_send(gen_random_uuid());
BEGIN
  bytes := overlay(bytes PLACING substring(int8send(millis) FROM 3) FROM 1 FOR 6);
  bytes := set_byte(bytes, 6, 112 | (sub_millis >> 8));  -- 112 = 0x70, version 7
  bytes := set_byte(bytes, 7, sub_millis & 255);
  RETURN encode(bytes, 'hex')::UUID;
END;
$$;
```

Use it as `id UUID NOT NULL DEFAULT generate_uuidv7()`.

- The name differs from the native `uuidv7()` on purpose, so nobody confuses the two after an upgrade.
- The optional argument creates an ID for a past moment, which is useful in backfills: `generate_uuidv7(created_at)`.
- Order is not guaranteed between IDs created in the same microsecond or on servers with different clocks. Do not use an ID as a strict sequence.
- After upgrading to 18, run `ALTER TABLE … ALTER COLUMN id SET DEFAULT uuidv7()` on each table, then drop the function. Existing IDs stay valid.

## MySQL and MariaDB

Generate the UUID in the application and store it as `BINARY(16)`.

**Warning:** MySQL's `UUID()` returns **version 1**, not 4 or 7. It exposes the time and does not sort by it.

```sql
-- MySQL, UUIDv7 table: the application supplies id
CREATE TABLE audit_logs (
  id         BINARY(16)   NOT NULL,
  message    VARCHAR(500) NOT NULL,
  created_at DATETIME(6)  NOT NULL,
  CONSTRAINT pk_audit_logs PRIMARY KEY (id)
);

-- MySQL, hybrid table: the application supplies public_id (UUIDv4)
-- public_id UUIDv4: ID is exposed in the API and the timestamp is sensitive
CREATE TABLE payments (
  id         BIGINT      NOT NULL AUTO_INCREMENT,
  public_id  BINARY(16)  NOT NULL,
  created_at DATETIME(6) NOT NULL,
  CONSTRAINT pk_payments PRIMARY KEY (id),
  CONSTRAINT uq_payments_public_id UNIQUE (public_id)
);
```

- Store UUIDv7 bytes in their natural order. In MySQL, call `UUID_TO_BIN(x)` without the swap flag: that flag reorders the time fields of version 1 and would break the version 7 order.
- MariaDB 11.7+ has `UUID_v4()` and `UUID_v7()`, and a native `UUID` type since 10.7. This guide still generates IDs in the application, so the same code works on both engines. Mention the native option if the project uses only MariaDB 11.7+.

## SQLite

Documented exception: no UUIDs. `INTEGER PRIMARY KEY` is an alias of the internal `rowid`, so it needs no second index.

```sql
CREATE TABLE notes (
  id         INTEGER PRIMARY KEY,
  body       TEXT NOT NULL,
  created_at TEXT NOT NULL
) STRICT;
```

- Write exactly `INTEGER`. `INT PRIMARY KEY` or `BIGINT PRIMARY KEY` does not create the alias.
- IDs of deleted rows can be reused. Add `AUTOINCREMENT` only if that is a problem.
- **If these IDs would be publicly exposed, warn the user that they are enumerable:** anyone can count records and try the next ID. Authorization must be checked on every request.

## Add public_id to a live table

Expand-and-contract for PostgreSQL. Do not add the column with its default in one step: a volatile default such as `gen_random_uuid()` **rewrites the whole table** under an `ACCESS EXCLUSIVE` lock.

```sql
-- 1. Nullable column, no default: only a catalog change
ALTER TABLE orders ADD COLUMN public_id UUID;

-- 2. Default for new rows only: existing rows are not touched
ALTER TABLE orders ALTER COLUMN public_id SET DEFAULT gen_random_uuid();
```

```sql
-- 3. Backfill in batches from a script; commit each batch and advance :last_id
UPDATE orders
SET public_id = gen_random_uuid()
WHERE id > :last_id AND id <= :last_id + 5000 AND public_id IS NULL;
```

```sql
-- 4. Outside a transaction block
CREATE UNIQUE INDEX CONCURRENTLY uq_orders_public_id ON orders (public_id);

-- 5. Attach the index as a constraint: brief lock, no scan
ALTER TABLE orders ADD CONSTRAINT uq_orders_public_id UNIQUE USING INDEX uq_orders_public_id;

-- 6. Enforce NOT NULL without a long scan under an exclusive lock
ALTER TABLE orders ADD CONSTRAINT ck_orders_public_id_not_null CHECK (public_id IS NOT NULL) NOT VALID;
ALTER TABLE orders VALIDATE CONSTRAINT ck_orders_public_id_not_null;
ALTER TABLE orders ALTER COLUMN public_id SET NOT NULL;
ALTER TABLE orders DROP CONSTRAINT ck_orders_public_id_not_null;
```

7. Return `public_id` from the API next to the old ID, move clients, then stop returning and accepting the old one.

Run step 6 as separate transactions, so the validation scan does not hold the lock taken by `ADD CONSTRAINT`. PostgreSQL 18+ can replace the `CHECK` with `ADD CONSTRAINT … NOT NULL public_id NOT VALID`, followed by `VALIDATE CONSTRAINT`.

## Change a primary key on a live table

This affects every child table, so confirm that it is worth it. Often adding `public_id` is enough. The example moves `events` from `BIGINT` to UUIDv7, with one child table, `event_attachments`:

```sql
-- Expand: parent (nullable, then default for new rows)
ALTER TABLE events ADD COLUMN new_id UUID;
ALTER TABLE events ALTER COLUMN new_id SET DEFAULT uuidv7();
-- Expand: child
ALTER TABLE event_attachments ADD COLUMN new_event_id UUID;
```

Deploy code that writes both `event_id` and `new_event_id`. Then backfill in batches: the parent first, then the child from the parent.

```sql
UPDATE events SET new_id = uuidv7() WHERE new_id IS NULL AND id > :last_id AND id <= :last_id + 5000;

UPDATE event_attachments a SET new_event_id = e.new_id
FROM events e
WHERE e.id = a.event_id AND a.new_event_id IS NULL AND a.id > :last_id AND a.id <= :last_id + 5000;
```

To keep the original time order, use `generate_uuidv7(created_at)` on 14–17, or `uuidv7(created_at - clock_timestamp())` on 18+.

```sql
-- Indexes, outside a transaction block
CREATE UNIQUE INDEX CONCURRENTLY uq_events_new_id ON events (new_id);
CREATE INDEX CONCURRENTLY idx_event_attachments_new_event_id ON event_attachments (new_event_id);

-- Constraints: add without a scan, then validate
ALTER TABLE events ADD CONSTRAINT ck_events_new_id_not_null CHECK (new_id IS NOT NULL) NOT VALID;
ALTER TABLE events VALIDATE CONSTRAINT ck_events_new_id_not_null;
ALTER TABLE event_attachments ADD CONSTRAINT ck_event_attachments_new_event_id_not_null CHECK (new_event_id IS NOT NULL) NOT VALID;
ALTER TABLE event_attachments VALIDATE CONSTRAINT ck_event_attachments_new_event_id_not_null;
ALTER TABLE event_attachments ADD CONSTRAINT fk_event_attachments_new_event_id
  FOREIGN KEY (new_event_id) REFERENCES events (new_id) ON DELETE CASCADE NOT VALID;
ALTER TABLE event_attachments VALIDATE CONSTRAINT fk_event_attachments_new_event_id;
```

Deploy code that reads through the new columns and no longer needs the old ones. Then swap the key in one short transaction:

```sql
BEGIN;
SET LOCAL lock_timeout = '3s';
ALTER TABLE event_attachments DROP CONSTRAINT fk_event_attachments_event_id;
ALTER TABLE event_attachments ALTER COLUMN event_id DROP NOT NULL;
ALTER TABLE event_attachments ALTER COLUMN new_event_id SET NOT NULL;
ALTER TABLE events DROP CONSTRAINT pk_events;
ALTER TABLE events ALTER COLUMN id DROP IDENTITY IF EXISTS;
ALTER TABLE events ALTER COLUMN id DROP NOT NULL;
ALTER TABLE events ALTER COLUMN new_id SET NOT NULL;
ALTER TABLE events ADD CONSTRAINT pk_events PRIMARY KEY USING INDEX uq_events_new_id;
COMMIT;
```

`USING INDEX` reuses the index built earlier and renames it to `pk_events`, so nothing is built or scanned under the lock.

**Contract, in a later release:** drop the old columns and the temporary `CHECK` constraints. Renaming `new_id` to `id` breaks running code, so do it only with a deploy that supports both names, or keep a descriptive name from the start.

The swap is the point of no return: rows created after it have no old ID. Everything before it can be undone by dropping the new columns.
