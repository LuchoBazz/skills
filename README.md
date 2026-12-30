<h1 align="center">
  <code>LuchoBazz/Skills</code>
</h1>

<p align="center">
My personal repository of AI agent skills and system prompts used to optimize daily coding routines, speed up development, and enhance code quality.
</p>

---

## What is a Skill?

A **skill** is a structured instruction file (`.md`) that teaches an AI agent how to perform a specific, repeatable task with precision and consistency. Each skill defines rules, patterns, and examples the agent must follow when invoked.

Skills follow the [Agent Skills Specification](https://agentskills.io/specification).

---

## Repository Structure

```
skills/
├── skills/                        # All skill definitions
│   └── ts-data-driven-tests/      # Skill: TypeScript data-driven test conventions
│       └── SKILL.md
├── agents/                        # Subagent definitions
│   └── code-simplifier.md
├── spec/
│   └── agent-skills-spec.md       # Reference to the Agent Skills Specification
├── template/
│   └── SKILL.md                   # Template for creating new skills
└── README.md
```

---

## Available Skills

| Skill | Description |
|-------|-------------|
| [coding-conventions](skills/coding-conventions/SKILL.md) | Applies my personal coding conventions for the language being worked on (TypeScript and Rust so far). Detects the language and loads only its reference file; adding a language takes one new file and one routing row. |
| [cp-slides-maker](skills/cp-slides-maker/SKILL.md) | Builds interactive lecture slide decks for the cp-slides repository (Docusaurus + React/TSX + Tailwind) in the house style: shared deck chassis, light/dark theme, C++ code highlighting synced with step-by-step animations, and the standard title → sections → checklist → practice structure. |
| [dependency-security-remediation](skills/dependency-security-remediation/SKILL.md) | Autonomous protocol for finding and fixing Critical, High, and Moderate dependency vulnerabilities in npm, Cargo, pip, Go modules, Gradle (Kotlin) and Bundler projects. It detects the package manager from the repo (monorepos included), upgrades direct and transitive packages, refactors breaking changes from official documentation, and tells you when a package manager is not supported. |
| [docusaurus-bun-setup](skills/docusaurus-bun-setup/SKILL.md) | Sets up Bun as the package manager and runtime for a Docusaurus v2/v3 + TypeScript project — installs Bun, migrates lockfile, configures `package.json`, pins the version locally and in CI (GitHub Actions). |
| [docusaurus-search-local](skills/docusaurus-search-local/SKILL.md) | Adds fully offline local full-text search to a Docusaurus v2/v3 + TypeScript project using `@easyops-cn/docusaurus-search-local`, with typed config and no external search service. |
| [gh-pr-creation](skills/gh-pr-creation/SKILL.md) | Opens a draft GitHub PR from the current work: conventional-commit branch (`type/slug`) and title (`type(scope): summary`), a diff-grounded Summary / Risks / Validation / Rollback / Monitoring description, and no AI attribution in commits or PRs. |
| [gh-pr-review](skills/gh-pr-review/SKILL.md) | Reviews a GitHub PR with the `agynio/gh-pr-review` extension: reads the diff and the surrounding code, flags real bugs, security, concurrency and performance issues (no nits), and leaves inline comments in a PENDING review. It never submits or approves; you finish the review yourself. |
| [gh-remote-skills-reader](skills/gh-remote-skills-reader/SKILL.md) | Browses and reads skills directly from a GitHub repository without cloning it: resolves repo, `blob` and raw URLs, lists skills from a catalog or the tree API, and opens supporting files only when needed. Handles private repos and rate limits, and never runs a fetched script without your explicit approval. |
| [ielts-listening-generator](skills/ielts-listening-generator/SKILL.md) | Generate one authentic IELTS Listening section at a time — a spoken transcript plus a ready-to-render Gemini multi-speaker TTS config. |
| [outcome-roadmap-planner](skills/outcome-roadmap-planner/SKILL.md) | Turns a big idea into an incremental plan of usable releases (skateboard → bicycle → car). Each release works end to end, separates stable core from disposable scaffold, budgets replacement cost and adaptation margin, and re-plans when feedback invalidates an assumption. |
| [personal-advisor](skills/personal-advisor/SKILL.md) | Advises on career, relationships, fitness, health, daily choices and personal finance, spotting blind spots and cross-domain trade-offs. Replies in B1-B2 English, asks questions only when stakes are high, and keeps optional notes across sessions. |
| [prompt-clarifier](skills/prompt-clarifier/SKILL.md) | Analyzes prompts, specifications, and instruction documents for ambiguities, generating a targeted Q&A template to refine requirements before execution. |
| [relational-databases](skills/relational-databases/SKILL.md) | Guides schema design, primary keys (UUIDv7 or BIGINT + `public_id`), safe migrations, indexing, transactions, caching, and schema review for PostgreSQL and SQLite, with TypeORM, MikroORM, Drizzle, Kysely, SQLx, and Active Record. Adding an engine or framework takes one new file and one routing row. |
| [trusted-libraries](skills/trusted-libraries/SKILL.md) | Chooses, installs and updates dependencies safely: reuses what the project has, then the standard library, then a vetted npm/Cargo catalog, and asks when two options compete. Installs only stable releases at least 7 days old (security fixes skip the wait) and preserves lockfiles. Adding a language takes one new file and one routing row, plus a registry entry in its script if the registry is new. |
| [ts-data-driven-tests](skills/ts-data-driven-tests/SKILL.md) | Enforces a strict data-driven test structure using `describe.each` and mandates modular, composable test data generation with `@faker-js/faker` under `test/examples/`. |
| [ts-es-toolkit](skills/ts-es-toolkit/SKILL.md) | Enforces the use of `es-toolkit` for standard utility operations to prevent code duplication and optimize bundle performance. |
| [typed-repo-scripts](skills/typed-repo-scripts/SKILL.md) | Writes repository scripts in exactly one stack per repo, either TypeScript `.mts` (native Node) or Python with uv. Scripts are fully typed and must pass `tsc --noEmit` or `mypy --strict`. It detects which stack the repo already uses and asks the user when there are no scripts yet. |

> **Note:** keep this table in alphabetical order by skill name. When you add a new skill, insert its row in the right place, not at the end.

---

## Available Agents

An **agent** is a subagent definition (`.md` with frontmatter: `name`, `description`, `tools`, `model`) that Claude Code can delegate work to.

| Agent | Description |
|-------|-------------|
| [code-simplifier](agents/code-simplifier.md) | Simplifies and refines code for clarity, consistency and maintainability while preserving behavior. Focuses on recently modified code unless told otherwise. |

---

## Adding a New Skill

1. Copy the [template/SKILL.md](template/SKILL.md) into a new folder under `skills/`.
2. Name the folder after the skill using `kebab-case`.
3. Fill in the `name`, `description` frontmatter fields and the instruction body.
4. Add the skill to the table above.

```
skills/
└── your-skill-name/
    └── SKILL.md
```

---

## Prerequisites

You don't need anything to use the skills. To run the helper scripts, you need:

- **TypeScript scripts** (`cp-slides-maker`): Node.js ≥ 22.18 → `npm install`, `npm test`
- **Python scripts** (`trusted-libraries`, `gh-remote-skills-reader`): Python ≥ 3.12 and [uv](https://docs.astral.sh/uv/) → `uv sync`, `uv run python -m unittest discover -s tests -t .`

Run the commands from each script folder. Versions aren't pinned, so check them with `node -v` and `uv run python -V` (the macOS system Python 3.9 won't work).

---

## License

[MIT](LICENSE)
