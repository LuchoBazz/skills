---
name: trusted-libraries
description: Choose, install and update third-party dependencies safely. Provides a vetted catalog for JavaScript/TypeScript (npm, pnpm, yarn, bun) and Rust (Cargo), plus rules that apply to any language - standard library first, latest stable version only, no prereleases, lockfile preserved. Use this skill whenever a task adds, suggests, compares, replaces or upgrades a library, package or crate, even if the user never says "library". Typical cases are validation, HTTP calls, dates, logging, IDs, hashing, JWT, CLI parsing, testing, database access, CSV, images or email in a new or existing project, or running npm install, pnpm add or cargo add. Not for choosing a framework or application stack, or for folder structure and architecture.
metadata:
  author: Luis Miguel Báez (LuchoBazz)
  version: "1.0"
---

# Trusted Libraries

Pick the smallest dependency that solves the need, from a vetted set, at a version that is stable and safe to install.

Every dependency is code someone else can change, abandon or have hijacked. Most mistakes here come from acting on memory: a remembered version is stale, a remembered favourite may be abandoned, and a remembered gap in the standard library may have been filled. So check the project, then the catalog, then the registry.

## Scope

- **In scope:** libraries, core utilities and supporting tools (test runner, linter, formatter) for a specific need.
- **Ask first:** the framework, runtime, database engine or overall stack of a new project (Express or Fastify, Axum or Actix, React or Vue). Ask what the user wants and do not pick one for them. Once it is settled, return here for the libraries around it.
- **Out of scope:** folder layout and architecture.

## Languages

Read the file for the project's language before recommending anything. It holds the standard-library equivalents, the catalog, the contested choices and the commands.

| Language | Detect by | File |
| --- | --- | --- |
| JavaScript / TypeScript | `package.json` | [references/languages/javascript.md](references/languages/javascript.md) |
| Rust | `Cargo.toml` | [references/languages/rust.md](references/languages/rust.md) |

If the language is not listed, the workflow below still applies. Say that there is no vetted catalog for it, and use [Vetting](#vetting-a-library-outside-the-catalog) for each candidate. To add a language, follow [references/adding-a-language.md](references/adding-a-language.md).

## Workflow

### 1. Read the project

Look at the manifest, the lockfile and the declared runtime version (the language file says where to find each). They decide which standard-library features exist, which package manager to use, and what is already installed. If there is no project yet, assume the current LTS or stable runtime and say so.

### 2. Choose, stopping at the first match

1. **Already installed.** If a dependency in the project covers the need, including a feature built into its framework, use it, even when the catalog prefers another. Two libraries for one job cost more than a second-best one. Mention the catalog alternative in one sentence at most. Suggest migrating only if the user asks, or if the installed one is unmaintained or has an unfixed vulnerability; then propose it as separate work.
2. **Standard library.** If a built-in covers the need, use it and install nothing. It covers the need when all of these hold:
   - it exists and is stable (not experimental) in the project's runtime version;
   - it does what was asked without you writing a small library around it;
   - for security-sensitive work, it does not leave you to design formats, parameters or comparisons yourself.
3. **Catalog, one fit.** If the catalog has one entry for the need, use it. A catalog entry wins over any library outside the catalog that does the same job.
4. **Catalog, contested.** If several entries do the same job, the user decides. See [Contested choices](#contested-choices).
5. **Outside the catalog.** Only when nothing above fits. Vet the candidate first.

A library the user names explicitly wins over this order. Use it, and mention a problem only if there is a real one, such as being abandoned or vulnerable.

### 3. Resolve the version

Never write a version from memory. Use the script, which applies the version policy below. Run it as a module from this skill's `scripts/` folder, which is a uv project:

```bash
cd scripts
uv run python -m versions.latest_stable npm zod pino --runtime 22.17.0
uv run python -m versions.latest_stable cargo serde tokio --runtime 1.88.0
```

`--runtime` is the project's language or runtime version, such as Node.js or Rust. `--below 7.0.0` caps the major, for when a peer dependency or an existing major requires it. Read the notes it prints: they report withheld releases, peer dependencies, install scripts and advisories. If uv or the network is unavailable, use the manual commands in the language file. If the version cannot be checked at all, say so rather than guessing a number.

### 4. Install without disturbing the lockfile

Use the package manager that owns the existing lockfile, and add only what was asked. Afterwards, check that the lockfile diff contains the new package and its own dependencies, not unrelated upgrades. Then run the project's build or tests, and exercise the new package once on the project's own runtime version. Declared runtime support is a claim, and native modules in particular can install cleanly and still crash.

Read the documentation for the installed major before writing code against it. APIs change between majors, and memory usually reflects an older one.

### 5. Report

Keep it short: what was chosen and why in one line, the exact version, and anything the user should know (a withheld newer release, a runtime limit, an existing library that was kept). When the standard library won, name the built-in and the package it made unnecessary.

## Version policy

- **Stable only.** Install a plain `MAJOR.MINOR.PATCH` release, such as `2.4.1`, or the equivalent where a registry uses another format. Never install or suggest `alpha`, `beta`, `rc`, `canary`, `next`, `dev` or nightly builds. A `latest` tag is no guarantee: Prisma's pointed at release candidates for months in 2026. Build metadata after `+` (`1.2.3+spec-1.1.0`) is not a prerelease. `0.x.y` is stable if it has no prerelease label.
- **At least 7 days old.** Pick the newest stable version published 7 or more days ago. Hijacked releases look exactly like a normal latest version, and are usually caught within hours or days; `axios@1.14.1` carried malware for about three hours in March 2026.
- **Security fixes skip the wait.** If the aged version has a known vulnerability that a newer stable release fixes, take the fix now and say why.
- **Compatible.** The version must support the project's runtime and satisfy the peer ranges of installed packages. If the newest stable does not, use the newest that does, and say what is holding it back. Do not raise the runtime or force peer conflicts to get a higher number.
- **Majors are decisions.** Do not cross a major version as part of a routine update. Report it as available, with the breaking changes that affect this code.

## Lockfile policy

The lockfile is what makes installs reproducible, and what keeps an unreviewed release out of a build.

- Keep it committed. Never delete or regenerate it to get past an error; fix the cause.
- One lockfile per project. Do not run a second package manager, because it would create another.
- Update only the packages in question, never everything as a side effect.
- Use the frozen or locked install in CI and in reproduction steps.

The commands are in each language file.

## Contested choices

When the catalog marks a need as contested, ask the user before installing. The entries are all trustworthy, so the difference is fit and taste, which they know better.

Do not ask when the answer is already settled:

- the project already uses one of them;
- the user named one, or handed you the decision ("you pick", "whatever you think is best");
- the standard library covers the need;
- a stated requirement leaves only one that works.

"Which libraries should I use?" and "set up the `package.json`" are requests for this list, not permission to decide. Leave contested libraries out of the manifest and the install until the user answers, because an installed default tends to stay. Everything settled can go in now.

Ask once, with all the open choices in a single message, together with the framework question if there is one. For each one give the options, the difference that matters in *this* project, and which way you lean.

> **Validation:** `zod` or `valibot`? Your API runs on Node, so bundle size does not matter, and zod works with more tools. valibot pays off if these schemas also ship to the browser. I lean zod.

If nobody can answer (CI, a scheduled run), go with your lean, state it as an assumption, and keep the library behind a small module so it is easy to swap.

## Vetting a library outside the catalog

Check these on the registry and the repository, not from memory:

| Criterion | Look for |
| --- | --- |
| Need | Real complexity. A few clear lines of your own are better than a dependency. |
| Maintenance | A release or meaningful commits within about 12 months, and maintainers who respond. Small finished libraries may be quieter. |
| Adoption | Wide use by projects you recognise, not only a download count. |
| Status | Not deprecated, archived or marked unmaintained. No open advisory on the chosen version. |
| Weight | Few transitive dependencies. No install script unless it is a native module. |
| Fit | Supports the runtime and module system, has types, and a licence the project can use. |
| Identity | The exact package name from the official docs or repository. Look-alike names are a common attack. |

Recommend one candidate and say it is outside the catalog, with the evidence in a line or two. If it fails maintenance or status, do not install it.

## Updating dependencies

1. List what is outdated, and separate security fixes, patch and minor updates, and majors.
2. Apply security fixes first, then patch and minor updates, resolving each version as in step 3.
3. Run the tests after each group, so a failure has an obvious cause.
4. List majors separately, for the user to decide.
