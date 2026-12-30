# AGENTS.md

## Overview
Personal collection of AI agent skills and subagents, following the [Agent Skills Specification](spec/agent-skills-spec.md). See [README.md](README.md) for the skill list.

## Structure
- `skills/<name>/SKILL.md`: one skill per folder
- `skills/<name>/references/`, `assets/`, `scripts/`, `evals/evals.json`: optional supporting files
- `agents/<name>.md`: subagent definitions (frontmatter: `name`, `description`, `tools`, `model`)
- `template/SKILL.md`: starting point for new skills
- `spec/`: Agent Skills Specification reference
- `EXTERNAL_SKILLS.md`: catalog of third-party skills

## Skill conventions
- Folder name is `kebab-case` and matches the `name` frontmatter field.
- `SKILL.md` frontmatter requires `name` and `description`; `description` states what the skill does and when to trigger it.
- Load detail on demand: keep `SKILL.md` lean, put language/domain detail in `references/`.
- Scripts live in `scripts/` as a typed project (`package.json` + `tsconfig.json`, or `pyproject.toml` + `uv.lock`).

## Commands
- TypeScript scripts (e.g. `skills/cp-slides-maker/scripts`): `npm run typecheck`, `npm test` (built-in `node:test`)
- Python scripts (e.g. `skills/trusted-libraries/scripts`): `uv run mypy .` (strict mode in `pyproject.toml`), `uv run python -m unittest discover -s tests -t .` (stdlib `unittest`, tests in `scripts/tests/`)

## Rules
- Start new skills from `template/SKILL.md`.
- Add every new skill to the README "Available Skills" table, in alphabetical order.
- Do not add AI attribution to skill content or examples.
- Do not edit `spec/` to fit a skill; change the skill instead.
- Keep scripts fully typed; they must pass `tsc --noEmit` or `mypy --strict`.
