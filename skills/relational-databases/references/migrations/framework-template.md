# Framework template

Use this to add a framework, such as Alembic, Django, Rails, or Sequel. If a project uses one with no guide yet, apply [safe-migrations.md](safe-migrations.md), answer the questions below from the framework's official documentation, and tell the user which answers you could not confirm.

Create `references/migrations/<language>-<framework>.md`, write **only the differences** from the shared rules, and add a row to the table in [SKILL.md](../../SKILL.md#references).

## Checklist

1. **Scope and version:** which framework and version you checked, and what is out of scope.
2. **Commands:** create, generate, apply, revert, show status.
3. **Transactions:** is there one per migration or one for all? How does a single migration opt out, for `CONCURRENTLY`?
4. **Timeouts:** how to set `lock_timeout` and `statement_timeout` for one migration.
5. **Autogeneration:** what it misses or gets wrong (renames, `CHECK`, partial indexes, server defaults).
6. **Auto-sync:** does it exist, and how is it disabled in production?
7. **Names:** the default pattern for constraints and indexes, how to override it, and how it handles names over 63 bytes.
8. **Primary keys:** how to declare a UUIDv7 default, and a hybrid table with an identity `BIGINT` and `public_id`. Which UUID version does its built-in option generate?
9. **Backfills:** where data changes live, separate from schema changes.
10. **Concurrency:** what happens if two instances run migrations together.
11. **Drift:** which command compares models and database, for CI.
12. **Reversibility:** how to write a `down`, and how to mark a migration as irreversible.
13. **One complete example:** add an index on a live table.

## Skeleton

```markdown
# <Language> migrations (<Framework>)

Read [safe-migrations.md](safe-migrations.md) first. Checked against <Framework> <version>.

## Workflow
## Transactions and CONCURRENTLY
## Naming
## Primary keys
## CI verification
```