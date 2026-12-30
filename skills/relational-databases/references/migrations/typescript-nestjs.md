# TypeScript migrations (NestJS)

Covers TypeORM, MikroORM, Drizzle, and Kysely. Prisma is out of scope.

Read [safe-migrations.md](safe-migrations.md) first. Behavior was checked against the documentation and source of TypeORM 1.1, MikroORM 7.2, Drizzle 0.45 / 1.0 RC, and Kysely 0.29. Check the installed version before relying on an option.

## Shared rules

- **No auto-sync in production.** `synchronize: true`, `schema:update --run`, and `drizzle-kit push` change the schema without a reviewed file and can drop columns. Use them only on a disposable local database.
- **Run migrations as a deploy step**, not in `onModuleInit` or with `migrationsRun: true`. Several replicas would start them together, and a slow migration fails the health check.
- **Deterministic names.** Name constraints and indexes explicitly, or keep the library's default everywhere. Do not mix them.
- **Schema and data in separate files.** Put backfills in a script or a queue job, not in `up()`.
- **Migrations do not import entities or services.** That code changes later, and an old migration must still run.
- **All four run pending migrations inside a transaction by default**, so `CREATE INDEX CONCURRENTLY` needs the opt-out described for each one.
- **In CI:** run the migrations on a real PostgreSQL container, then the check command of your library.

| | TypeORM | MikroORM | Drizzle | Kysely |
|---|---|---|---|---|
| Generate | `migration:generate` | `migration:create` | `drizzle-kit generate` | Handwritten |
| Apply | `migration:run` | `migration:up` | `drizzle-kit migrate` | `migrator.migrateToLatest()` |
| Schema matches code | `migration:generate <path> --check` | `migration:check` | `drizzle-kit generate` produces no new file | Regenerate types and compare |
| Default transaction | One for all | One for all, plus one each | One for all | One for all |

## TypeORM

- **Names:** the default strategy hashes them (`PK_…`, `UQ_…`, `FK_…`, `IDX_…`). They are deterministic but unreadable. For readable names, pass `primaryKeyConstraintName`, `foreignKeyConstraintName`, `@Unique('uq_…', […])`, and `@Index('idx_…', […])`, or a custom `namingStrategy`. Changing the strategy on an existing schema renames everything.
- **Non-transactional migration:** set `migrationsTransactionMode: 'each'` in the data source and `transaction = false` in the migration class. With the default mode (`'all'`), that property raises an error.
- **Keys:** `@PrimaryGeneratedColumn('uuid')` generates **version 4**, not 7. Use the column default instead:

```ts
// UUIDv7 table
@PrimaryColumn('uuid', { default: () => 'uuidv7()' })
id: string;

// Hybrid table
@PrimaryGeneratedColumn('identity', { type: 'bigint', generatedIdentity: 'ALWAYS' })
id: string; // bigint arrives as a string

@Column('uuid', { name: 'public_id', default: () => 'gen_random_uuid()' })
publicId: string;
```

## MikroORM

- **Names:** the default strategy uses `snake_case` and readable names such as `user_email_index`. Keep it.
- **Non-transactional migration:** override `isTransactional()` to return `false` **and** set `migrations.allOrNothing: false`. With only the first, the migration runs on another connection and can hang on locks held by the main transaction.
- Without a transaction, statements may use different pooled connections, so `SET lock_timeout` in one does not affect the next. Set timeouts in the connection options.
- **Commit the snapshot file.** The next diff is computed from it.
- `migrations.safe: true` prevents generated table and column drops.
- **Keys:** `@PrimaryKey({ type: 'uuid', defaultRaw: 'uuidv7()' })`. For hybrid tables, `@PrimaryKey({ type: new BigIntType('string'), generated: 'identity' })`; the native default is `bigint`, which `JSON.stringify` cannot serialize.

## Drizzle

- **Names:** pass them explicitly: `index('idx_orders_customer_id')`, `unique('uq_orders_public_id')`.
- **`CONCURRENTLY`:** migrations always run in a transaction, and there is no option per file. Version 1.0 removed `.concurrently()` from indexes for this reason. Create the index in a separate deploy step with `psql`, check that it is valid, then add a `drizzle-kit generate --custom` migration with a plain `CREATE INDEX IF NOT EXISTS`, so new environments get it too.
- **`drizzle-kit check`** verifies that the migration files are consistent between branches. It does not compare them with the database.
- **Keys:** ``uuid().primaryKey().default(sql`uuidv7()`)``. For hybrid tables, `bigint({ mode: 'bigint' }).primaryKey().generatedAlwaysAsIdentity()`; never `mode: 'number'` for IDs. `uuid().defaultRandom()` is version 4: correct for `public_id`, wrong for a UUIDv7 key.

## Kysely

- **Names:** Kysely does not invent any. Use `addPrimaryKeyConstraint('pk_orders', ['id'])`, `addUniqueConstraint`, `addForeignKeyConstraint`, and `createIndex('idx_…')`.
- Type the parameter as `Kysely<any>`, never with the current `Database` type.
- **Non-transactional migration:** `disableTransactions: true` applies to the whole run, not to one file. Keep these migrations in their own folder with a second `Migrator`, which has its own `migrationTableName` and `migrationLockTableName`.
- **Types** do not come from migrations. Generate them from the migrated database (for example with `kysely-codegen`) and fail CI if the committed file differs.
- **Keys:** ``addColumn('id', 'uuid', (c) => c.notNull().defaultTo(sql`uuidv7()`))``. For hybrid tables, `addColumn('id', 'bigint', (c) => c.generatedAlwaysAsIdentity())`.

On PostgreSQL 14–17, create the UUIDv7 function in an earlier migration ([primary-keys.md](../primary-keys.md#postgresql-1417)).
