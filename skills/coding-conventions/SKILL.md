---
name: coding-conventions
description: The user's personal coding conventions, organized by programming language. Use this skill whenever writing, editing, refactoring, reviewing or scaffolding code in any language, including starting a project, adding a file, fixing a bug, writing tests, or setting up build, lint or formatter config, even if the user does not mention conventions or style. Also use it when the user asks what their conventions say, or wants to add or change a language or a rule.
metadata:
  author: Luis Miguel Báez (LuchoBazz)
  version: "1.0"
---

# Coding conventions

Work out which language the task touches, then read the one file for it. The language files are long and self-contained, so opening one the task doesn't need only uses up context.

## Detect the language

Stop at the first step that gives an answer:

1. **The files being created, changed or reviewed.** Their extensions decide, even when most of the repository is in another language.
2. **The language the user names**, when no file exists yet.
3. **The nearest project manifest**, searching upward from the folder being worked in. In a monorepo, the closest one wins over the root.
4. **Ask**, if it is still unclear.

Load a second language file only when the task changes or reviews code in both languages. Generated code, vendored code, and a manifest that merely sits elsewhere in the repository don't count. Neither does one language file mentioning another language.

## Route to the file

Paths are relative to this file.

| Language | Signals | Read |
|---|---|---|
| TypeScript | `.ts`, `.tsx`, `.mts`, `.cts`, `<script lang="ts">`, `tsconfig*.json`. `package.json` alone is not enough: plain JavaScript uses it too. | `references/languages/typescript.md` |
| Rust | `.rs`, `Cargo.toml`, `rust-toolchain.toml`, `clippy.toml` | `references/languages/rust.md` |

| Situation | Read |
|---|---|
| The conventions conflict with a request, the project's config, existing code or each other; the task mixes languages; or the language has no row above | `references/shared.md` |
| Adding a language, or changing a rule | `references/languages/_template.md` |

**How much to read.** For a new project or module, or a review, read the whole language file, continuing if the read is cut off. For a small change, list its headings (`grep -n '^## ' <file>`) and read only the sections the change touches, plus naming and formatting, which apply to almost every edit.
