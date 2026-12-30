# SQLite

An embedded library, not a server. It fits CLIs, desktop and mobile apps, edge deployments, and single-server services with moderate writes. It does not fit several servers writing to one database, or files on a network drive.

Primary keys: see [primary-keys.md](../primary-keys.md#sqlite).

## Connection setup

Run on **every** connection, before any transaction:

```sql
PRAGMA foreign_keys = ON;
PRAGMA busy_timeout = 5000;
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
```

- **`foreign_keys` is off by default and applies per connection.** Without it, foreign keys are accepted and ignored. It has no effect inside a transaction. Check with `PRAGMA foreign_keys;`, because some drivers enable it for you and others do not.
- **`journal_mode = WAL`** is stored in the file. Readers do not block the writer, and the writer does not block readers. All processes must be on the same machine. Copy `-wal` together with the database file, or use `VACUUM INTO` for backups.
- **`synchronous = NORMAL`** is safe from corruption in WAL mode, but the last commits can be lost in a power failure. Use `FULL` if they must not be.

## Type affinity

By default, a type is only a preference: `INTEGER` accepts `'abc'`, and `VARCHAR(10)` accepts any length. Use **`STRICT`** tables (3.37+), which reject wrong types and allow only `INT`, `INTEGER`, `REAL`, `TEXT`, `BLOB`, and `ANY`.

- Booleans: `INTEGER` with `CHECK (is_active IN (0, 1))`.
- Lengths: `CHECK (length(code) <= 10)`.
- Dates and money: see [modeling.md](../modeling.md#dates-and-times).

## Concurrency

- **There is one writer at a time for the whole database.** There are no row locks, no `FOR UPDATE`, and no `SKIP LOCKED`.
- Transactions are serializable. In WAL mode, each reader sees a snapshot from the start of its transaction.
- **Start transactions that will write with `BEGIN IMMEDIATE`.** A normal `BEGIN` that reads first and writes later can fail with `SQLITE_BUSY_SNAPSHOT`. `busy_timeout` does not help in that case; you must roll back and restart.
- **Keep write transactions very short.** One slow transaction stops all other writers.
- Group many inserts in one transaction, since each commit has a fixed disk cost.
- In a server, use one connection for writes and a small pool for reads.

## `ALTER TABLE` limits

| Change | Support |
|---|---|
| Rename a table or column | Yes |
| `ADD COLUMN` | Yes, but not `PRIMARY KEY`, `UNIQUE`, or `STORED`. `NOT NULL` needs a non-null default, and the default must be constant |
| `DROP COLUMN` | 3.35+, if it is not a key, indexed, or used by a constraint, trigger, or view |
| `ALTER COLUMN … SET / DROP NOT NULL`, `ADD CONSTRAINT … CHECK`, `DROP CONSTRAINT` | 3.53+ (April 2026) |
| Change a type, add or remove a foreign key, `UNIQUE`, or primary key | No. Rebuild the table |

Check the version **inside your driver or runtime** with `SELECT sqlite_version();`. It is often older than the command-line tool. DDL is transactional, so a failed migration rolls back completely. A rebuild holds the write lock from start to end, so plan it for large tables.

### Rebuilding a table

The order matters: turn foreign keys off **before** `BEGIN`, or dropping the old table can delete child rows.

```sql
PRAGMA foreign_keys = OFF;
BEGIN IMMEDIATE;
CREATE TABLE new_tasks (
  id         INTEGER PRIMARY KEY,
  project_id INTEGER NOT NULL,
  title      TEXT    NOT NULL,
  CONSTRAINT fk_tasks_project_id FOREIGN KEY (project_id) REFERENCES projects (id) ON DELETE CASCADE
) STRICT;
INSERT INTO new_tasks (id, project_id, title) SELECT id, project_id, title FROM tasks;
DROP TABLE tasks;
ALTER TABLE new_tasks RENAME TO tasks;
CREATE INDEX idx_tasks_project_id ON tasks (project_id);
PRAGMA foreign_key_check;
COMMIT;
PRAGMA foreign_keys = ON;
```

`foreign_key_check` returns rows for violations but raises no error, so the script must check the result and roll back. Recreate every index, trigger, and view of the old table.

## `WITHOUT ROWID`

It stores rows inside the primary key index. Use it for small rows with a text or composite key, such as key-value settings. Do not use it with a single `INTEGER PRIMARY KEY`, which is already optimal.

## Usage notes

- **Tests:** do not use SQLite to test an application that runs on PostgreSQL. Types, locks, and SQL differ. For SQLite applications, use a temporary file rather than `:memory:` when the test needs several connections, because each in-memory connection is a separate database.
- **CLI and desktop apps:** migrate when the app starts, inside a transaction, and make a copy of the file first. Track the version in the migration table or in `PRAGMA user_version`. The app must refuse to open a newer schema.
- Run `PRAGMA optimize` when closing long-lived connections, to keep statistics fresh.
