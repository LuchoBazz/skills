# Python scripts (single uv project)

Reference for the Python stack. Read it after SKILL.md has settled the stack as Python.

## Contents
- [Layout](#layout)
- [Project config](#project-config)
- [Running scripts](#running-scripts)
- [Commands](#commands)
- [Type checking](#type-checking)
- [Typing rules](#typing-rules)
- [Stdlib APIs to reach for](#stdlib-apis-to-reach-for)
- [Canonical example](#canonical-example)
- [Bootstrap (repo has no scripts yet)](#bootstrap-repo-has-no-scripts-yet)
- [Gotchas](#gotchas)

## Layout

```
scripts/
├── pyproject.toml      # the ONLY pyproject: deps, dev tools, mypy config
├── uv.lock             # the ONLY lockfile
├── analysis/
│   ├── __init__.py     # empty; makes the folder a regular package
│   ├── sales.py
│   └── customers.py
├── etl/
│   ├── __init__.py
│   └── import_data.py
└── utils/
    ├── __init__.py
    └── db.py           # shared code: DB client, config, logging
```

- **One project for the whole `scripts/` folder.** That means one `pyproject.toml` and one `uv.lock`, with no `pyproject.toml`, `requirements.txt` or lockfile inside subfolders. A single lock keeps every script on the same dependency versions.
- **Group scripts by purpose** (`analysis/`, `etl/`, `ops/`, …). Use an existing folder when one fits, and create a new folder only when none does.
- **Every folder gets an empty `__init__.py`.** That makes each folder a regular package, so `utils` is importable and two files with the same name in different folders (`analysis/report.py`, `etl/report.py`) stay distinct modules for mypy.
- **Shared helpers go in `utils/`.** Before writing a DB, HTTP, config or logging helper, check `utils/` first.
- **File names are `snake_case.py`,** they follow the naming style of the neighboring scripts, and they are never a Python keyword. `import.py` and `class.py` break imports; use `import_data.py`.

## Project config

`scripts/pyproject.toml`:

```toml
[project]
name = "<repo>-scripts"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = []            # runtime deps, added with `uv add`

[tool.uv]
package = false              # scripts are run, never installed or published

[dependency-groups]
dev = ["mypy>=1.13"]

[tool.mypy]
strict = true
python_version = "3.12"
```

- `package = false` makes this a virtual project: uv manages the environment and the lock without needing a build backend or a `src/` layout.
- If the repo's config is weaker than this (no `strict`, no mypy), don't silently rewrite it. Make the new script pass `mypy --strict` anyway, and tell the user what's missing.

## Running scripts

**Always run scripts as modules, from `scripts/`:**

```bash
cd scripts
uv run python -m etl.import_data --file customers.json
```

- `python -m etl.import_data` puts `scripts/` on `sys.path`, so `from utils.db import fetch_customers` resolves.
- `python etl/import_data.py` puts `etl/` on the path instead, and fails with `ModuleNotFoundError: No module named 'utils'`.
- `uv run` guarantees the interpreter and packages pinned by `uv.lock`. A bare `python` or `pip` does not.

Write the run command into the script's module docstring, so whoever opens the file knows how to run it.

## Commands

Run all of these from `scripts/`:

| Task | Command |
|---|---|
| Install / sync | `uv sync` |
| Add a runtime dependency | `uv add httpx` |
| Add a dev tool | `uv add --dev <tool>` |
| Run a script | `uv run python -m <folder>.<script> --help` |
| Type-check | `uv run mypy .` |
| New purpose folder | `mkdir <folder> && touch <folder>/__init__.py` |

- Never hand-edit `uv.lock`. Use `uv add` / `uv remove`.
- Never `pip install` into the environment. It drifts from the lock, and the next `uv sync` removes it.

## Type checking

- **The default checker is `mypy --strict`**, configured once in `scripts/pyproject.toml` (above).
- If the repo already configures pyright (`[tool.pyright]` / `pyrightconfig.json`) or ty (`[tool.ty]`), use that checker in its strictest configured mode, and don't add mypy next to it.
- "Done" means `uv run mypy .` (or the repo's checker) reports **zero errors for the whole `scripts/` folder**, not only the new file.

## Typing rules

Target Python ≥ 3.12 syntax:

- **Annotate every parameter and every return**, including `-> None`, and `-> int` on `main`. Annotate module-level constants with `Final`.
- **Use built-in generics and unions**: `list[str]`, `dict[str, int]`, `X | None`. Not `List`, `Optional` or `Union`. Don't add `from __future__ import annotations` on 3.12+.
- **Use abstract types for parameters and concrete types for returns**: accept `Sequence[T]`, `Mapping[K, V]` or `Iterable[T]` from `collections.abc`, and return `list[T]` or `dict[K, V]`.
- **Model data, don't pass dicts around:**
  - `@dataclass(frozen=True, slots=True)` for records the script creates.
  - `TypedDict` for dict-shaped external data (JSON rows) you read and pass along.
  - `Literal["csv", "json"]` for closed sets of values, and `enum.StrEnum` when you also need iteration.
  - `type CustomerId = str` (PEP 695 alias) or `NewType` to stop ID mix-ups.
  - `Protocol` when a function needs "anything with `.write()`", instead of a concrete class.
- **`Any` is banned:** no `Any`, no `# type: ignore`, and no `cast()` to silence an error.
  - External input (`json.loads`, env vars, API responses) comes in as `object`. Narrow it with `isinstance` checks or a `TypeGuard` / `TypeIs` function before you use it.
  - If a third-party library has no stubs, install `types-<lib>`.
  - If no stubs exist, isolate the untyped calls in one small typed wrapper in `utils/`, and add a targeted `[[tool.mypy.overrides]]` with `ignore_missing_imports` for that module only.
- **Type `argparse` results.** `argparse.Namespace` is untyped, so copy the parsed values into a frozen dataclass right after `parse_args()`. That keeps the rest of the script typed.
- **Make matches over a `Literal` or enum exhaustive**: end them with `case _: assert_never(x)` (from `typing`).

## Stdlib APIs to reach for

| Need | Use |
|---|---|
| CLI args | `argparse` (`type=Path`, `choices=`, `required=True`) |
| Logging and progress | `logging` configured to stderr, with `--verbose` to raise the level. Use `print` only for the script's actual output |
| Paths | `pathlib.Path`. For paths relative to the script, use `Path(__file__).resolve().parent` |
| CSV | `csv.DictWriter` / `csv.DictReader` (`newline=""` on open) |
| JSON | `json` + narrowing (see Typing rules) |
| HTTP | `urllib.request` for a call or two. If the project already depends on `httpx` or `requests`, use that |
| Dates | `datetime` with `tz=UTC`. Never use naive datetimes for boundaries |
| Exit | `raise SystemExit(main())`, where `main() -> int` |

## Canonical example

`scripts/etl/backfill_emails.py` shows typed args, reuse of `utils`, a dry run by default, logs on stderr and an explicit exit code.

```python
"""Backfill missing customer emails with a placeholder address.

Run from scripts/: uv run python -m etl.backfill_emails [--apply] [--verbose]
"""

import argparse
import logging
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from utils.db import Customer, fetch_customers, update_customer_email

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

To verify, run `uv run mypy .`, then `uv run python -m etl.backfill_emails` (a dry run).

## Bootstrap (repo has no scripts yet)

Only after the user has chosen Python:

1. Create `scripts/pyproject.toml` exactly as shown above.
2. Create one purpose folder with an empty `__init__.py`, and put the script in it (`scripts/<purpose>/<name>.py`). Create `utils/` only when there is actually code to share. YAGNI.
3. Run `uv sync --python 3.12` inside `scripts/`. This creates the single `uv.lock` and `.venv`.
4. Make sure `.venv/`, `__pycache__/` and `.mypy_cache/` are git-ignored.
5. Run `uv run mypy .`, then `uv run python -m <purpose>.<name> --help` or the dry run.
6. If the repo has a root README, add one line saying where scripts live and how to run them.

## Gotchas

- **`ModuleNotFoundError: No module named 'utils'`**: you ran the file by path. Use `uv run python -m <folder>.<script>` from `scripts/`.
- **`error: Duplicate module named "report"`** (mypy): a folder is missing its `__init__.py`.
- **`SyntaxError` on `from etl.import import …`**: the file name is a Python keyword. Rename it (`import_data.py`).
- **`Library stubs not installed for "requests"`**: run `uv add --dev types-requests`. Don't blanket-ignore the warning.
- **Logs mixed into the output**: `print` used for logging breaks piping. Keep stdout for the data the script produces.
