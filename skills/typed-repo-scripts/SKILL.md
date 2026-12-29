---
name: typed-repo-scripts
description: >-
  Use when creating, adding, or extending a script that lives in a repository: anything under a `scripts/` folder, a `.mts` file, or a uv `pyproject.toml` under `scripts/`. Typical requests are ETL, data import or export, analysis, report, backfill, migration, cleanup, cron or automation scripts, "add a script that…", "write a quick script to…", or "automate X". Also use when a repo has no scripts yet and one is needed, and when an existing script needs a new sibling, even if the user never says "TypeScript", "Python", or "types".
metadata:
  author: Luis Miguel Báez (LuchoBazz)
  version: "1.0"
---

# Typed Repo Scripts

Repository scripts outlive the task that created them: they become cron jobs, get copied, get run by someone else at 3am. So every repo gets exactly **one** script stack, and every script in it is **fully typed** and passes a strict type check.

Two stacks are allowed:

| Stack | Shape | Reference |
|---|---|---|
| **TypeScript `.mts`** | One `scripts/` package with `package.json` and `tsconfig.json`; scripts in purpose folders; shared code in `utils/` | `references/mts.md` |
| **Python (uv)** | One `scripts/` uv project with a single `pyproject.toml` and `uv.lock`; scripts in purpose folders, run with `python -m`; shared code in `utils/` | `references/python.md` |

Nothing else counts as a script stack: no plain `.js`, no `.ts` run by ad-hoc tools, no bash for logic, no standalone `requirements.txt` scripts.

## Step 1: Detect the stack

Before writing anything, look at what exists, using read-only commands:

```bash
ls scripts/ 2>/dev/null
find . -name "*.mts" -not -path "*/node_modules/*" | head
ls scripts/pyproject.toml scripts/uv.lock 2>/dev/null
find scripts tools bin -name "*.py" -not -path "*/.venv/*" 2>/dev/null | head
```

## Step 2: Decide (one stack per repo)

Pick the first row that matches what Step 1 found:

| What exists | What you do |
|---|---|
| `.mts` scripts only | Write `.mts`. Read `references/mts.md`. |
| Python (`scripts/pyproject.toml` / `.py` scripts) only | Write Python. Read `references/python.md`. |
| Both stacks | Use the stack of the folder the new script belongs to. If no folder clearly fits, ask the user. |
| Neither (no scripts, or only `.js`, `.sh` or other non-stack files) | **Stop and ask the user** which stack to use (see below). Don't write code first. |

**When the repo has no scripts, ask; don't choose for the user.** Even when the codebase "looks like" a JavaScript or Python project, the script stack is a long-lived repo-wide decision, and it belongs to the user. Use AskUserQuestion with exactly these two options, and include a one-line trade-off for each:

- **TypeScript (`.mts`)**: runs natively on Node ≥ 22.18 with no build step. Fits repos that are already Node/TS, or scripts that are mostly I/O and API calls.
- **Python (uv)**: fits data-heavy work (CSV, pandas, numeric), or teams that live in Python. Needs uv.

Wait for the answer, then bootstrap **only** that stack (see the reference's "Bootstrap" section). If you cannot ask interactively, write the question down as your final output and stop.

**The repo's stack wins over the task's "natural" language.** A data-analysis script in an `.mts` repo is written in `.mts`, and an API-calling script in a Python repo is written in Python. A second toolchain means two dependency sets, two type checkers and two ways to run things, which is more cost than any one script saves. If the user *explicitly* asks for the other language, point out the conflict in one sentence and ask whether they really want a second stack before you proceed.

## Step 3: Read the reference for the chosen stack

Read only `references/mts.md` or only `references/python.md`. They hold the layout, config, typing rules, stdlib APIs, a canonical example and the bootstrap steps.

## Step 4: Reuse before writing

Open the shared module (`utils/`) and the neighboring scripts before you write a helper:

- **DB client, config loader, logger, HTTP wrapper:** if one exists, import it.
- **Conventions:** copy the neighbors' file naming, arg naming and output style, so the new script looks like it belongs.
- **Folder:** put the script in the existing purpose folder that fits. Create a new one only when nothing fits.
- **Shared helpers:** move a helper into the shared module only when a second script actually needs it.

## Typing is mandatory

This is the core rule of this skill. A script is **not done** until all of the following hold:

1. **Every function signature is annotated:** every parameter and every return type, including `void` / `None`.
2. **There are no escape hatches anywhere.**
   - TypeScript: no `any`, `as any`, `@ts-ignore`, `@ts-expect-error` or non-null `!` used to silence errors.
   - Python: no `Any`, `# type: ignore` or `cast()` used to silence errors.
3. **External input is typed at the boundary.** JSON, env vars, CLI args and API responses enter as `unknown` / `object` and are narrowed or parsed into a declared type (interface, dataclass, TypedDict) before use.
4. **Domain data has a named type.** Don't pass raw dicts or object literals between functions.
5. **The strict type check passes with zero errors** over the whole `scripts/` folder, not only the new file:
   - `.mts`: `npx tsc --noEmit` (from `scripts/`)
   - Python: `uv run mypy .` (from `scripts/`), or the repo's configured checker

| Rationalization | Reality |
|---|---|
| "It's just a quick one-off script." | One-off scripts get re-run and copied. Types cost minutes; a wrong backfill costs days. |
| "The JSON/API shape is unknown or dynamic." | Then you need the runtime check most. Narrow `unknown` / `object` into a type at the boundary. |
| "`any` / `# type: ignore` just for this line." | That line is where the bug will be. Narrow it, or wrap the untyped library once in the shared module. |
| "Inference covers it." | Inference is fine for locals. Signatures are the contract, so annotate them. |
| "The type checker isn't set up in this repo." | Set it up (see the reference), or at minimum run it on your file and report that the config is missing. |
| "It runs, so it's fine." | Node's type stripping and Python's runtime both ignore types. Only the checker proves them. |

## Script rules (both stacks)

Each rule exists because scripts are run by other people, later, on real data:

- **Entry point:** put the logic in a `main()` that returns an exit code, and call it from the module's entry guard. Importing the file must have no side effects, so helpers can be reused and tested.
- **Arguments:** parse them with the stdlib (`node:util` `parseArgs` / `argparse`). Never hardcode paths, IDs, dates or bucket names; take them as arguments with sensible defaults, so the same script works next month.
- **Config and secrets:** read env vars once, validate them, and build a typed config object. A missing variable fails fast with a clear message. Secrets only ever come from the environment, never from source code.
- **Output streams:** the script's data goes to stdout or to a file named by `--out`. Logs and progress go to stderr. That keeps `script > out.csv` and pipes working.
- **Exit codes:** 0 on success, non-zero on any failure. Catch at the top level, print one clear error line, and set the code. Cron and CI depend on it.
- **Destructive or external actions are opt-in:** anything that writes, deletes, sends, or calls a paid or external API defaults to a dry run, or takes `--dry-run`. The default run must be safe to try.
- **Idempotent:** a second run must not duplicate work. Skip what's already done, or upsert.
- **Large data:** stream or batch it instead of loading everything into memory. Log progress every N items.
- **Dates:** compute boundaries in UTC and make the period an argument (`--month 2026-11`), defaulting to the common case.
- **Dependencies:** use the stdlib first. Add a dependency only when the stdlib really can't do it (for example a cloud SDK), and add it through the package manager.
- **Scope:** write the script plus its wiring (a `package.json` script entry for `.mts`; for Python the folder's `__init__.py` if the folder is new) and nothing else. Add a test only for non-trivial pure logic (parsing, date math, money), as one small test file. Don't add frameworks.

## Verify before claiming done

Run these, and put the real output in your report:

1. The type check from the list above. It must report zero errors.
2. The script's `--help`, or its default dry run, to prove it starts and parses arguments.
3. A real run, but only if it is safe: read-only work, or a local fake.

Your final message says:
- which stack you used and why (detected, or chosen by the user)
- the files you created or changed
- the exact command to run the script
- the verification output

## Common mistakes

- Writing `.js` or untyped Python because "the repo is JavaScript/Python". The stack must be one of the two, typed, and chosen by the user when none exists.
- Switching to Python for a "data" task inside an `.mts` repo, or the reverse.
- Creating a second `package.json`, `tsconfig.json`, `pyproject.toml`, `uv.lock` or `requirements.txt` inside a subfolder.
- Running a Python script by path (`python etl/x.py`) instead of `uv run python -m etl.x`, then "fixing" the import error with `sys.path` hacks.
- Top-level script logic with no `main()`, so importing the file runs it.
- Running only the script, not the type checker, then reporting "typed".
- Duplicating a DB or config helper that already exists in `utils/`.
