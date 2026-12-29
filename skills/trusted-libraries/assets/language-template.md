---
language: <Language name>
registry: <key in ECOSYSTEMS in scripts/utils/registry.py, or none>
verified: <YYYY-MM-DD>
---

# <Language name>

Contents: [Project facts](#project-facts) · [Standard library first](#standard-library-first) · [Catalog](#catalog) · [Contested choices](#contested-choices) · [Commands](#commands) · [Known traps](#known-traps)

## Project facts

- **Package manager**: which lockfile belongs to which tool.
- **Runtime version**: where the project declares it, in order of priority.
- Anything else that changes which library fits.

## Standard library first

| Need | Built-in | Since | Use the package when |
| --- | --- | --- | --- |
| <need> | `<module or function>` | <version> | <what the built-in does not do>: `<package>` |

## Catalog

| Need | Use | Notes |
| --- | --- | --- |
| <need> | `<package>` | <the one thing to know when using it> |
| <need> | `<package-a>` / `<package-b>` | Contested: [<Topic>](#<topic>) |

## Contested choices

Ask the user, unless SKILL.md says the answer is settled.

### <Topic>

| Option | Choose it when | Cost |
| --- | --- | --- |
| `<package-a>` | <condition the project can be checked against> | <what you give up> |
| `<package-b>` | <condition> | <what you give up> |

## Commands

| Action | Command |
| --- | --- |
| Add | `<command>` |
| Add as dev dependency | `<command>` |
| Reproducible install | `<command>` |
| List outdated | `<command>` |
| Audit | `<command>` |

Add one column per package manager if the language has several in common use.

**Resolve a version by hand** if the script cannot run: <how to see versions with their dates>.

**Make the 7-day wait permanent.** <The package manager's setting, or "not supported". Say if it can change packages that are already locked.> Offer the setting; do not add it unasked.

## Known traps

- <Unmaintained packages, breaking majors, compatibility limits, and packages not to add.>
