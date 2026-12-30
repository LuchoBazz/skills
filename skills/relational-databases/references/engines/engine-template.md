# Engine template

Use this to add MySQL, MariaDB, SQL Server, or another engine. Until a full guide exists, apply the shared rules, use the notes below, and check details in the official documentation of the installed version.

Create `references/engines/<engine>.md`, write **only what differs** from the shared rules, and add a row to the table in [SKILL.md](../../SKILL.md#references).

## Checklist

1. **Versions:** the supported baseline, and which features depend on the version.
2. **Primary keys:** UUIDv7 generation and storage type, identity syntax, clustering, and `public_id`. Add a section to [primary-keys.md](../primary-keys.md) and a row to the table in SKILL.md.
3. **Transactional DDL:** can a failed migration roll back, or does each statement commit?
4. **Lock behavior of `ALTER TABLE`:** what is online, what copies the table, and how to request it explicitly.
5. **Online index builds:** the syntax, its limits, and what a failure leaves behind.
6. **Isolation:** the default level, how it differs from PostgreSQL, and which errors to retry.
7. **Queue locking:** is `SKIP LOCKED` or an equivalent available?
8. **Constraints:** are `CHECK` and foreign keys enforced? Are foreign key columns indexed automatically?
9. **Types:** timestamps, exact decimals, booleans, JSON, and text collation (is `=` case-insensitive?).
10. **Partial indexes:** if they do not exist, what is the alternative for soft delete?
11. **Identifiers:** maximum length, case sensitivity, and what happens when a name is too long.
12. **Tools:** plans, slow queries, unused indexes, and blocked sessions.

## Known differences: MySQL and MariaDB

- Primary keys: [primary-keys.md](../primary-keys.md#mysql-and-mariadb). Tables are clustered by primary key, and each secondary index contains it, so key size matters more than in PostgreSQL.
- The default isolation level is `REPEATABLE READ`, not `READ COMMITTED`.
- DDL commits implicitly. A migration with several statements can stop halfway, so write one change per migration.
- For online changes, state the algorithm (`ALTER TABLE … ALGORITHM=INPLACE, LOCK=NONE`), so the statement fails instead of silently copying the table.
- There are no partial indexes. For "unique while active", use a unique index on a generated column that is `NULL` for deleted rows.
- Dates: [modeling.md](../modeling.md#dates-and-times).

## Known differences: SQL Server

- **`uniqueidentifier` has its own sort order:** the last 6 bytes are compared first. A UUIDv7 keeps its timestamp in the *first* 6 bytes, so its values do not sort by time, and a clustered index on them becomes fragmented like with random IDs.
- **`NEWSEQUENTIALID()` is not UUIDv7.** It has no standard timestamp, its order can restart from a lower range after a reboot, and the next value can be guessed. Do not use it where privacy matters.
- Options to evaluate with the user: a clustered `BIGINT IDENTITY` key with a separate UUID, or UUIDv7 stored as `BINARY(16)`, which sorts from the first byte.
