# Python scripts (uv workspace)

Reference for the Python stack. Read it after SKILL.md has settled the stack as Python.

## Contents
- [Layout](#layout)
- [Workspace mechanics](#workspace-mechanics)
- [Type checking](#type-checking)
- [Typing rules](#typing-rules)
- [Stdlib APIs to reach for](#stdlib-apis-to-reach-for)
- [Canonical example](#canonical-example)
- [Bootstrap (repo has no scripts yet)](#bootstrap-repo-has-no-scripts-yet)
- [Gotchas](#gotchas)

## Layout

```
scripts/
├── pyproject.toml          # workspace root: members, dev tools, mypy config
├── uv.lock                 # ONE lockfile for the whole workspace
├── analisis/
│   ├── pyproject.toml      # member: its own dependencies
│   └── ventas.py
├── etl/
│   ├── pyproject.toml
│   └── importar.py
└── common/                 # shared library member
    ├── pyproject.toml
    └── src/common/
        ├── __init__.py
        ├── py.typed        # tells type checkers the package ships types
        └── db.py
```

- Each folder under `scripts/` is a **workspace member** grouping scripts by purpose. Put a new script in an existing member when one fits. Create a new member only for a genuinely new area.
- `common` is the only importable library. Script members are plain folders of runnable files, not packages.
- Follow the naming the repo already uses, including its human language: if the members are `analisis/` and `etl/importar.py`, a new script is `etl/rellenar_emails.py`, not `etl/backfill_emails.py`. File names are `snake_case.py`.

## Workspace mechanics

Root `pyproject.toml`:

```toml
[project]
name = "scripts"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = []

[tool.uv.workspace]
members = ["analisis", "etl", "common"]

[dependency-groups]
dev = ["mypy>=1.13"]

[tool.mypy]
strict = true
python_version = "3.12"
explicit_package_bases = true   # same-named files in different members don't collide
mypy_path = "common/src"
```

Member that uses `common`:

```toml
[project]
name = "etl"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = ["common"]

[tool.uv.sources]
common = { workspace = true }
```

Shared library member (`common/pyproject.toml`) needs a build backend so it is installed into the environment and becomes importable:

```toml
[project]
name = "common"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = []

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

Commands. Always run them from `scripts/`, and always go through `uv`:

| Task | Command |
|---|---|
| Install / sync everything | `uv sync --all-packages` |
| Add a runtime dependency to one member | `uv add --package etl httpx` |
| Add a dev tool for the whole workspace | `uv add --dev <tool>` (root) |
| Run a script | `uv run --package etl python etl/importar.py --help` |
| Type-check | `uv run --all-packages mypy .` |
| New member | create `<name>/pyproject.toml`, append `"<name>"` to `members`, then `uv sync --all-packages` |

- Never hand-edit `uv.lock`, and never create a second lockfile or a `requirements.txt` inside a member. One lock is what keeps every script on the same versions.
- Never use bare `pip install` or `python script.py` outside `uv run`. You would get a different interpreter and different packages than the lockfile pins.

## Type checking

- **Default checker: `mypy --strict`**, configured once in the root `pyproject.toml` (above).
- If the repo already configures pyright (`[tool.pyright]` / `pyrightconfig.json`) or ty (`[tool.ty]`), use that checker in its strictest configured mode, and don't add mypy next to it.
- "Done" means `uv run --all-packages mypy .` (or the repo's checker) reports **zero errors for the whole workspace**, not just the new file.
- If the repo's mypy config is not strict, still make the new file pass `mypy --strict <file>`, and tell the user the config is lax.

## Typing rules

Target Python ≥ 3.12 syntax:

- **Annotate every parameter and every return**, including `-> None` and `-> int` on `main`. Annotate module-level constants with `Final`.
- **Use built-in generics and unions**: `list[str]`, `dict[str, int]`, `X | None`. Not `List`, `Optional` or `Union`. Don't add `from __future__ import annotations` on 3.12+.
- **Use abstract types for parameters and concrete types for returns**: accept `Sequence[T]`, `Mapping[K, V]` or `Iterable[T]` from `collections.abc`, and return `list[T]` or `dict[K, V]`.
- **Model data, don't pass dicts around:**
  - `@dataclass(frozen=True, slots=True)` for records the script creates.
  - `TypedDict` for dict-shaped external data (JSON rows) you read and pass along.
  - `Literal["csv", "json"]` for closed sets of values, and `enum.StrEnum` when you also need iteration.
  - `type CustomerId = str` (PEP 695 alias) or `NewType` to stop ID mix-ups.
  - `Protocol` when a function needs "anything with `.write()`", instead of a concrete class.
- **`Any` is banned**: no `Any`, no `# type: ignore`, no `cast()` to silence an error. External input (`json.loads`, env vars, API responses) comes in as `object`. Narrow it with `isinstance` checks or a `TypeGuard` / `TypeIs` function before you use it. If a third-party library has no stubs, install `types-<lib>`. If none exist, isolate the untyped call in one small typed wrapper in `common`, and add a targeted `[[tool.mypy.overrides]]` `ignore_missing_imports` for that module only.
- **Type `argparse` results**: `argparse.Namespace` is untyped. Copy the parsed values into a frozen dataclass right after `parse_args()`, so the rest of the script is typed.
- **Make matches over a `Literal` or enum exhaustive**: end with `case _: assert_never(x)` (from `typing`).

## Stdlib APIs to reach for

| Need | Use |
|---|---|
| CLI args | `argparse` (`type=Path`, `choices=`, `required=True`) |
| Logging and progress | `logging` configured to stderr, with `--verbose` to raise the level. Use `print` only for the script's actual output |
| Paths | `pathlib.Path`. Paths relative to the script use `Path(__file__).resolve().parent` |
| CSV | `csv.DictWriter` / `csv.DictReader` (`newline=""` on open) |
| JSON | `json` + narrowing (see Typing rules) |
| HTTP | `urllib.request` for a call or two. If the member already depends on `httpx` or `requests`, use that |
| Dates | `datetime` with `tz=UTC`. Never naive datetimes for boundaries |
| Exit | `raise SystemExit(main())`, where `main() -> int` |

## Canonical example

`scripts/etl/rellenar_emails.py`. Typed args, reuse of `common`, dry run by default, logs on stderr, explicit exit code.

```python
"""Rellena emails faltantes de clientes con un placeholder.

Uso: uv run --package etl python etl/rellenar_emails.py [--apply] [--verbose]
"""

import argparse
import logging
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from common.db import Customer, fetch_customers, update_customer_email

PLACEHOLDER_DOMAIN: Final = "placeholder.acme.com"
log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Options:
    apply: bool
    verbose: bool


def parse_options(argv: Sequence[str]) -> Options:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="write changes (default: dry run)")
    parser.add_argument("--verbose", action="store_true")
    ns = parser.parse_args(argv)
    return Options(apply=bool(ns.apply), verbose=bool(ns.verbose))


def placeholder_email(name: str) -> str:
    return f"{name.strip().lower().replace(' ', '.')}@{PLACEHOLDER_DOMAIN}"


def customers_missing_email(customers: Sequence[Customer]) -> list[Customer]:
    return [c for c in customers if not c.email]


def main(argv: Sequence[str] | None = None) -> int:
    opts = parse_options(sys.argv[1:] if argv is None else argv)
    logging.basicConfig(level=logging.DEBUG if opts.verbose else logging.INFO, stream=sys.stderr)

    pending = customers_missing_email(fetch_customers())
    log.info("%d customers without email", len(pending))
    for customer in pending:
        email = placeholder_email(customer.name)
        if opts.apply:
            update_customer_email(customer.id, email)
        print(f"{'updated' if opts.apply else 'would update'} {customer.id} -> {email}")

    if not opts.apply:
        log.info("dry run: pass --apply to write")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

To verify, run `uv run --all-packages mypy .`, then `uv run --package etl python etl/rellenar_emails.py` (a dry run).

## Bootstrap (repo has no scripts yet)

Only after the user has chosen Python:

1. Create `scripts/pyproject.toml` (the workspace root shown above), with `members` listing only what you create now.
2. Create one member for the script's purpose (`scripts/<purpose>/pyproject.toml` plus the script). Create `common/` only when there is actually code to share. YAGNI.
3. Run `uv sync --all-packages` inside `scripts/`. This creates the single `uv.lock` and `.venv`.
4. Make sure `.venv/` is git-ignored.
5. Run `uv run --all-packages mypy .`, then the script's `--help` or dry run.
6. If the repo has a root README, add one line saying where scripts live and how to run them.

## Gotchas

- `error: Duplicate module named "main"`: two members have a file with the same name. `explicit_package_bases = true` in `[tool.mypy]` fixes it.
- `ModuleNotFoundError: No module named 'common'`: either the member is missing `dependencies = ["common"]` plus `[tool.uv.sources]`, `common` has no `[build-system]`, or you ran Python outside `uv run`.
- `Failed to spawn: mypy` with `--package <member>`: dev tools live in the root group. Use `uv run --all-packages mypy .` from `scripts/`.
- Missing stubs warnings (`Library stubs not installed for "requests"`): run `uv add --dev types-requests`. Don't blanket-ignore.
- `print` used for logging breaks piping. Keep stdout for the data the script produces.
