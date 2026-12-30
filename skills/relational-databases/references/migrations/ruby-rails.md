# Ruby migrations (Rails)

PostgreSQL and SQLite with Active Record. Other adapters and gems are out of scope. Read [safe-migrations.md](safe-migrations.md) first. Checked against the Rails 8.1 guides and API (`ActiveRecord::Migration[8.1]`). Check the installed version before relying on an option.

## Workflow

Migrations are Ruby files in `db/migrate/`, and `db/schema.rb` is the dumped result.

```bash
bin/rails generate migration AddCancelledAtToOrders cancelled_at:datetime
bin/rails db:migrate
bin/rails db:migrate:status        # up or down for each migration
bin/rails db:rollback STEP=1
bin/rails db:migrate:redo          # down, then up, for the last migration
```

- **The generator writes a skeleton from the name** (`Add…To…`, `Remove…From…`). There is no diff against the models, so a rename is always handwritten. Read the file before running it.
- **`add_reference` and `t.references` create a plain index and a validated foreign key.** On a live table, pass `index: { algorithm: :concurrently }` and `foreign_key: { validate: false }`, then validate in a later migration.
- Commit `db/schema.rb` and read its diff, because it shows what the migration really did.
- **No models in migrations.** Use SQL or a small class defined inside the file. The Rails guide also advises against data migrations in migration files.
- **Before dropping a column**, deploy `self.ignored_columns = ["old_column"]` on the model. Active Record selects every mapped column otherwise.
- `rename_column` is reversible in `change`, but it is one step. Use expand and contract.
- **Auto-sync:** Rails has none for models. `db:schema:load` and `db:prepare` are for new or disposable databases. In production, run `bin/rails db:migrate` as a deploy step.

| Change | Rails |
|---|---|
| Add a foreign key | `add_foreign_key … on_delete: :restrict, validate: false`, then `validate_foreign_key` in another migration |
| Add a `CHECK` | `add_check_constraint … validate: false`, then `validate_check_constraint` in another migration |
| Set `NOT NULL` | `add_check_constraint` with `validate: false` and `validate_check_constraint`, then `change_column_null`, then `remove_check_constraint` |
| Add a unique constraint | `add_index … unique: true, algorithm: :concurrently`, then `add_unique_constraint … using_index:` |
| Change a type | Expand and contract. `change_column` is irreversible and usually rewrites the table |

## Transactions and CONCURRENTLY

Each migration runs in one transaction on PostgreSQL and SQLite. `disable_ddl_transaction!` turns it off for the whole class, and `algorithm: :concurrently` needs that.

- **One operation per migration** when the transaction is off: a failure leaves it half applied.
- **Write `up` and `down`** for a concurrent index. Do not rely on `change`.
- **Do not use `if_not_exists: true` with `algorithm: :concurrently`.** It skips an existing `INVALID` index. Check `indisvalid` afterwards ([indexes.md](../indexes.md#invalid-indexes)).
- **Timeouts:** inside the transaction, use `execute "SET LOCAL lock_timeout = '3s'"` and `SET LOCAL statement_timeout`. `SET LOCAL` does nothing without a transaction, and Rails has no per-migration option. For non-transactional migrations, set the timeouts on the migration role. `variables:` in `database.yml` also works (`SET SESSION`); use it only in the configuration the deploy job uses.
- **Concurrency:** on PostgreSQL, Rails takes an advisory lock for the whole run. A second runner fails with `ConcurrentMigrationError` and does not wait. Run migrations on a direct connection and leave `advisory_locks` on.
- **SQLite:** `change_column`, `remove_column`, `add_foreign_key`, and `add_check_constraint` rebuild the table. See [sqlite.md](../engines/sqlite.md#rebuilding-a-table).

```ruby
class AddIndexOrdersCustomerId < ActiveRecord::Migration[8.1]
  disable_ddl_transaction!

  def up
    add_index :orders, :customer_id, name: "idx_orders_customer_id", algorithm: :concurrently
  end

  def down
    remove_index :orders, name: "idx_orders_customer_id", algorithm: :concurrently
  end
end
```

## Reversibility

- `change` reverses `create_table`, `add_column`, `add_index`, `add_reference`, `add_foreign_key`, `add_check_constraint`, `change_column_null`, and the `rename_*` methods.
- `remove_column`, `remove_index`, and `remove_foreign_key` need the original type or options to be reversible.
- Use `reversible do |dir|` or separate `up` and `down` for anything else. For an irreversible step, raise `ActiveRecord::IrreversibleMigration` in `down` and keep the step alone.

## Backfills

Run them from a rake task or a job, not from `up`. `in_batches(of: 5000)` and `find_each` batch by primary key, not by `OFFSET`. Combine `update_all` with a filter such as `where(public_id: nil)` so a repeat is safe.

## Naming

Rails names indexes `index_<table>_on_<columns>`, foreign keys `fk_rails_<hash>`, and checks `chk_rails_<hash>`. These are deterministic. Keep them everywhere, or pass `name:` with the patterns from [SKILL.md](../../SKILL.md#naming) everywhere. Do not mix.

An index name that is too long raises `ArgumentError`. Rails does not check the length of custom foreign key or check names, so PostgreSQL truncates them: apply the abbreviation rule and the CI query in [postgresql.md](../engines/postgresql.md#identifier-truncation).

## Primary keys

`id: :uuid` defaults to `gen_random_uuid()`, which is **version 4**. It is right for `public_id` and wrong for a UUIDv7 key. Rails 8.1 has no identity option, and its default `bigint` key is `bigserial`, so a hybrid table writes the type as SQL:

```ruby
# UUIDv7 table (generate_uuidv7() on PostgreSQL 14-17)
create_table :audit_logs, id: :uuid, default: -> { "uuidv7()" } do |t|
  t.text :message, null: false
end

# public_id UUIDv4: ID is exposed in the API and the timestamp is sensitive
create_table :orders, id: false do |t|
  t.column :id, "bigint GENERATED ALWAYS AS IDENTITY", primary_key: true
  t.uuid :public_id, null: false, default: -> { "gen_random_uuid()" }
  t.references :customer, type: :bigint, null: false, foreign_key: { on_delete: :restrict }
end
add_unique_constraint :orders, :public_id, name: "uq_orders_public_id"
```

- After migrating, check that `db/schema.rb` kept the identity. If it did not, set `config.active_record.schema_format = :sql`.
- On a live table, follow [primary-keys.md](../primary-keys.md#add-public_id-to-a-live-table) with `add_column`, `execute`, and a backfill task.
- On SQLite, use the default key (the engine exception).

## CI verification

```bash
bin/rails db:create db:migrate
git diff --exit-code db/schema.rb
bin/rails db:migrate:redo
```

- Use a database of the same engine and version as production. `git diff` finds a `schema.rb` that was not committed.
- Rails has no command that compares models with the database. Pending migrations fail tests through `ActiveRecord::Migration.check_all_pending!` and `maintain_test_schema`.
- Fail on `will be truncated` in the output and on the query in [postgresql.md](../engines/postgresql.md#identifier-truncation).
