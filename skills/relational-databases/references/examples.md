# Bad vs. good

Short pairs for reviews. The reasons are in the linked files. Examples use PostgreSQL.

## SQL

### 1. Creation time and volume exposed through the ID

```sql
-- Bad: /invoices/0197… tells customers when each invoice was created
CREATE TABLE invoices (id UUID PRIMARY KEY DEFAULT uuidv7());
```

```sql
-- Good
-- public_id UUIDv4: ID is exposed in the API and the timestamp is sensitive
CREATE TABLE invoices (
  id        BIGINT GENERATED ALWAYS AS IDENTITY,
  public_id UUID   NOT NULL DEFAULT gen_random_uuid(),
  CONSTRAINT pk_invoices PRIMARY KEY (id),
  CONSTRAINT uq_invoices_public_id UNIQUE (public_id)
);
```

See [primary-keys.md](primary-keys.md).

### 2. Money and time with inexact types

```sql
-- Bad
CREATE TABLE payments (id BIGSERIAL PRIMARY KEY, amount FLOAT, paid_at TIMESTAMP);
```

```sql
-- Good
-- public_id UUIDv4: ID is exposed in the API and the timestamp is sensitive
CREATE TABLE payments (
  id            BIGINT        GENERATED ALWAYS AS IDENTITY,
  public_id     UUID          NOT NULL DEFAULT gen_random_uuid(),
  amount        NUMERIC(19,4) NOT NULL,
  currency_code CHAR(3)       NOT NULL,
  paid_at       TIMESTAMPTZ,
  CONSTRAINT pk_payments PRIMARY KEY (id),
  CONSTRAINT uq_payments_public_id UNIQUE (public_id),
  CONSTRAINT ck_payments_amount_positive CHECK (amount > 0)
);
```

See [modeling.md](modeling.md#money).

### 3. Relationship without integrity

```sql
-- Bad: nothing stops an item from pointing to a deleted order
CREATE TABLE order_items (id UUID PRIMARY KEY DEFAULT uuidv7(), order_id BIGINT);
```

```sql
-- Good
CREATE TABLE order_items (
  id       UUID   NOT NULL DEFAULT uuidv7(),
  order_id BIGINT NOT NULL,
  CONSTRAINT pk_order_items PRIMARY KEY (id),
  CONSTRAINT fk_order_items_order_id FOREIGN KEY (order_id) REFERENCES orders (id) ON DELETE CASCADE
);
CREATE INDEX idx_order_items_order_id ON order_items (order_id);
```

See [modeling.md](modeling.md#referential-integrity).

### 4. Unique constraint with soft delete

```sql
-- Bad: a deleted user's email can never be registered again
ALTER TABLE users ADD CONSTRAINT uq_users_email UNIQUE (email);
```

```sql
-- Good
CREATE UNIQUE INDEX CONCURRENTLY idx_users_email_partial ON users (email) WHERE deleted_at IS NULL;
```

See [modeling.md](modeling.md#soft-delete).

### 5. Foreign key on a live table

```sql
-- Bad: blocks writes on both tables during the whole scan
ALTER TABLE tickets ADD CONSTRAINT fk_tickets_assignee_id
  FOREIGN KEY (assignee_id) REFERENCES users (id) ON DELETE SET NULL;
```

```sql
-- Good: two separate transactions
ALTER TABLE tickets ADD CONSTRAINT fk_tickets_assignee_id
  FOREIGN KEY (assignee_id) REFERENCES users (id) ON DELETE SET NULL NOT VALID;
ALTER TABLE tickets VALIDATE CONSTRAINT fk_tickets_assignee_id;
```

See [safe-migrations.md](migrations/safe-migrations.md#safe-recipes-postgresql).

### 6. Index on a live table

```sql
-- Bad: blocks writes until the build finishes
CREATE INDEX idx_orders_created_at ON orders (created_at);
```

```sql
-- Good: outside a transaction, then check that the index is valid
CREATE INDEX CONCURRENTLY idx_orders_created_at ON orders (created_at);
SELECT indisvalid FROM pg_index WHERE indexrelid = 'idx_orders_created_at'::regclass;
```

See [indexes.md](indexes.md#creating-and-dropping-on-a-live-postgresql-table).

### 7. Lost update

```sql
-- Bad: two requests read stock = 1 and both write 0
SELECT stock FROM products WHERE id = $1;
UPDATE products SET stock = $2 WHERE id = $1;
```

```sql
-- Good: one atomic statement; 0 rows means sold out
UPDATE products SET stock = stock - 1 WHERE id = $1 AND stock > 0 RETURNING stock;
```

See [transactions.md](transactions.md#isolation).

### 8. Filter that cannot use the index

```sql
-- Bad: the function hides the column from the index on created_at
SELECT count(*) FROM orders WHERE date(created_at) = '2026-03-01';
```

```sql
-- Good
SELECT count(*) FROM orders
WHERE created_at >= '2026-03-01T00:00:00Z' AND created_at < '2026-03-02T00:00:00Z';
```

See [indexes.md](indexes.md#reading-a-plan).

## NestJS

### 1. Auto-sync in production

```ts
// Bad: changes the schema at startup, without review
TypeOrmModule.forRoot({ type: 'postgres', url, autoLoadEntities: true, synchronize: true });
```

```ts
// Good: reviewed migrations, applied by a deploy step
TypeOrmModule.forRoot({
  type: 'postgres',
  url,
  autoLoadEntities: true,
  synchronize: false,
  migrationsRun: false,
});
```

### 2. Schema, index, and backfill in one migration (TypeORM)

```ts
// Bad: fails, because CONCURRENTLY cannot run in a transaction, and the UPDATE locks every row
export class AddRegion1767000000000 implements MigrationInterface {
  async up(q: QueryRunner): Promise<void> {
    await q.query(`ALTER TABLE orders ADD COLUMN region TEXT`);
    await q.query(`UPDATE orders SET region = 'EU'`);
    await q.query(`CREATE INDEX CONCURRENTLY idx_orders_region ON orders (region)`);
  }
  async down(q: QueryRunner): Promise<void> {
    await q.query(`ALTER TABLE orders DROP COLUMN region`);
  }
}
```

```ts
// Good: one migration adds the column, a batch job fills it, and this one adds the index.
// Requires migrationsTransactionMode: 'each'
export class AddOrdersRegionIndex1767000100000 implements MigrationInterface {
  transaction = false;

  async up(q: QueryRunner): Promise<void> {
    await q.query(`DROP INDEX CONCURRENTLY IF EXISTS idx_orders_region`);
    await q.query(`CREATE INDEX CONCURRENTLY idx_orders_region ON orders (region)`);
  }
  async down(q: QueryRunner): Promise<void> {
    await q.query(`DROP INDEX CONCURRENTLY IF EXISTS idx_orders_region`);
  }
}
```

See [typescript-nestjs.md](migrations/typescript-nestjs.md).

## SQLx

### 1. SQL built from strings

```rust
// Bad: SQL injection, no compile-time check, and the internal ID is exposed
let sql = format!("SELECT id, status FROM orders WHERE id = {}", input);
let row = sqlx::query(sqlx::AssertSqlSafe(sql)).fetch_one(&pool).await?;
```

```rust
// Good: checked at compile time, looked up by the public ID
let order = sqlx::query!(
    "SELECT public_id, status FROM orders WHERE public_id = $1",
    public_id // uuid::Uuid
)
.fetch_optional(&pool)
.await?;
```

### 2. Non-transactional migration

```sql
-- Bad: runs in a transaction, so CONCURRENTLY fails
ALTER TABLE orders ADD COLUMN channel TEXT;
CREATE INDEX CONCURRENTLY idx_orders_channel ON orders (channel);
```

```sql
-- no-transaction
CREATE INDEX CONCURRENTLY idx_orders_channel ON orders (channel);
```

The good version is a file of its own, after the migration that adds the column. See [rust-sqlx.md](migrations/rust-sqlx.md#transactions).
