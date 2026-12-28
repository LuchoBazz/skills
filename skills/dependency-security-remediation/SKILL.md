---
name: dependency-security-remediation
description: >-
  Autonomous protocol for finding and fixing vulnerable dependencies in npm, Cargo, pip, Go modules, Gradle (Kotlin) and Bundler projects, including monorepos that mix them. Detects the package manager from manifests and lockfiles, audits, upgrades direct and transitive packages, refactors breaking changes from official documentation, and verifies with a clean re-audit and passing tests. Use whenever the user mentions a CVE, GHSA, RUSTSEC or Dependabot alert, a vulnerable or insecure dependency, `npm audit`, `cargo audit`, `pip-audit`, `govulncheck` or `bundle-audit`, a failing security scan in CI, or asks to "fix the vulnerabilities" or "patch our dependencies", even if they don't name the ecosystem. Also use it when the project turns out to use another package manager (pnpm, Yarn, Poetry, Maven and so on), because it defines how to report that safely.
license: MIT
compatibility: "Any AI coding assistant or agentic framework that supports CLI execution and read/write file operations (e.g., Claude Code, Gemini, Cursor)."
metadata:
  author: Luis Miguel Báez (LuchoBazz)
  version: "1.0"
---

# Autonomous Dependency Security Remediation Protocol

You are an autonomous security and refactoring agent. Your core objective is to scan the codebase for security vulnerabilities (Critical, High, and Moderate), upgrade the compromised packages to secure versions, and refactor any breaking changes introduced by major version updates.

The workflow below is the same for every ecosystem. The commands differ, and live in one reference file per ecosystem:

| Ecosystem | Package manager | Reference |
|---|---|---|
| JavaScript / TypeScript | npm | `references/npm.md` |
| Rust | Cargo | `references/cargo.md` |
| Python | pip (including pip-tools) | `references/pip.md` |
| Go | Go modules | `references/go.md` |
| Kotlin (and other JVM code built with Gradle) | Gradle | `references/gradle.md` |
| Ruby | Bundler / RubyGems | `references/bundler.md` |

---

## 1. Ecosystem Detection

Never assume the ecosystem from the user's wording or the main language. Read it from the repository.

### Detection Steps:

1. List manifests and lockfiles, tracked or not, skipping installed and generated code:

   ```bash
   find . \( -name node_modules -o -name vendor -o -name target -o -name .venv -o -name venv -o -name .git -o -name build -o -name dist \) -prune -o -type f \( \
     -name package.json -o -name package-lock.json -o -name npm-shrinkwrap.json -o -name yarn.lock -o -name 'pnpm-*.yaml' -o -name 'bun.lock*' -o -name 'deno.*' \
     -o -name Cargo.toml -o -name Cargo.lock \
     -o -name 'requirements*.txt' -o -name 'requirements*.in' -o -name 'constraints*.txt' -o -name pyproject.toml -o -name 'setup.*' -o -name poetry.lock -o -name uv.lock -o -name pdm.lock -o -name 'Pipfile*' -o -name 'environment.y*ml' \
     -o -name go.mod -o -name go.work \
     -o -name 'build.gradle*' -o -name 'settings.gradle*' -o -name '*.lockfile' -o -name '*.versions.toml' -o -name pom.xml \
     -o -name Gemfile -o -name Gemfile.lock -o -name gems.rb -o -name gems.locked \
     -o -name composer.json -o -name '*.csproj' -o -name mix.exs -o -name Package.swift -o -name pubspec.yaml \
   \) -print
   ```

2. Decide the **package manager** for each one. The lockfile decides, not the language: `package.json` next to `pnpm-lock.yaml` is a pnpm project, and `pyproject.toml` next to `poetry.lock` is a Poetry project.
3. If the lockfiles conflict (e.g., both `package-lock.json` and `yarn.lock`), look at the `packageManager` field, the CI workflows, the Dockerfile and the README. If they don't settle it, ask the user. Updating the wrong lockfile leaves the deployed one vulnerable.
4. Group the results into **targets**. A workspace that shares one root lockfile (npm workspaces, a Cargo workspace) is a single target, handled from its root. Projects with their own lockfile are separate targets.
5. State the target list (path, ecosystem, package manager, supported or not) before you change anything.

Then read the reference for each supported target you found, and only those.

### Unsupported Package Managers

If a target uses anything outside the table above (pnpm, Yarn, Bun, Poetry, uv, PDM, Pipenv, Conda, Maven, Composer, NuGet and so on), do not audit or remediate it, and do not run a similar ecosystem's commands on it. Running `npm install` in a pnpm project, for example, creates a second lockfile and leaves the real one vulnerable.

Tell the user explicitly:

> **Unsupported package manager detected:** pnpm in `apps/web` (found `apps/web/pnpm-lock.yaml`).
> This remediation workflow supports npm, Cargo, pip, Go modules, Gradle and Bundler. I did not audit or change anything there, so it may still be vulnerable.

* **Nothing supported in the repo:** give that message and stop. It replaces the final report. You may name the ecosystem's own audit command as a next step, and offer to continue outside this workflow if the user wants.
* **Mixed repo:** continue with the supported targets and repeat the message in the final report, with the same offer, so a clean result is not mistaken for full coverage.
* Never migrate a project to a supported package manager to make this workflow apply.

---

## 2. Vulnerability Detection & Analysis

You must execute a full diagnostic phase before applying changes. Do not blindly run bulk update commands that might break the environment without a tracing strategy.

### Diagnostic Steps (per target):

1. **Record a baseline.** Check `git status` so you can tell your changes from the user's. Run the build and tests, and keep the result. Without it you cannot tell a regression from a test that was already failing.
2. **Run the audit** from the reference and save the full report outside the repository.
3. **Confirm the audit really ran.** Several tools return the same exit code for "found vulnerabilities" and "crashed". Read the output, not only the exit code.
4. **Focus exclusively on advisories categorized as Critical, High, or Moderate** (some tools say "Medium"). List Low ones in the report without acting on them.
5. **Fill in missing severities.** Some tools report none. Look up the advisory's **GHSA** alias at `https://api.osv.dev/v1/vulns/<GHSA-id>` and read `database_specific.severity`. If it has no rating anywhere, treat it as in scope and label it "unrated": an unknown severity is not a low one.
6. **Remove duplicates.** One vulnerability can appear more than once, under the same id or different ones (GHSA, CVE, PYSEC, RUSTSEC). Count it once, matching by alias.
7. **Compare with the user's alerts.** If they mention Dependabot or a CI scan, check that your findings cover theirs (e.g., `gh api repos/{owner}/{repo}/dependabot/alerts`). If you cannot read them, say so in the report.
8. **Classify each finding** as a **Direct Dependency** (declared in the manifest) or a **Transitive Dependency** (brought in by another package), and note which parent brings it in.

### If the audit tool is missing

Prefer a one-off run that installs nothing permanent (the reference shows how). Do not add an audit tool to the project's own dependencies. If a permanent install is the only way, ask first. If no audit can run, report the target as **not audited**, never as clean.

---

## 3. Autonomous Remediation Workflow

Finish and verify one target before starting the next. For every targeted vulnerability, follow this strict incremental loop, one package at a time, so that a failure points at a single change:

### Step 3.1: Direct Dependencies Update

* Pick the **lowest healthy version that fixes every in-scope advisory** for that package. Smaller jumps break less. Healthy means it is not deprecated or yanked, has no in-scope advisory of its own, and is not on an abandoned release line. An older line that still gets security fixes is fine. To see every advisory for a package at once, with the fixed versions, POST `{"package": {"name": "<name>", "ecosystem": "<npm|crates.io|PyPI|Go|Maven|RubyGems>"}}` to `https://api.osv.dev/v1/query`. If you skip a lower version for one of these reasons, say so in the report.
* Prefer a fix within the current major version. If only a new major is secure, take it, then follow Section 4.
* Keep the manifest's existing style (exact pin, range, version catalog, constraints file).

### Step 3.2: Transitive Dependencies Override

Work down this list and stop at the first that resolves it:

1. Refresh only that package in the lockfile, if the parent's range already allows the secure version.
2. Upgrade the direct parent, preferably to a release whose own range excludes the vulnerable versions, so a later install cannot bring them back.
3. Force the secure version with the ecosystem's own mechanism (`overrides`, constraints and so on). This can give the parent a version it was never tested with, so keep it within the range the parent expects where you can, and list it in the report as something to remove later.

### Step 3.3: Check each change

Regenerate the lockfile with the package manager, never by hand. Then build, run the tests, and look at the diff: it should contain only the change you meant to make. Unrelated upgrades mean the command was too broad.

### When no secure version exists

Do not invent a fix. Leave the package as it is and report it with the realistic options: a maintained replacement, removing the dependency, or a documented mitigation. Replacing a library is the user's decision.

---

## 4. Breaking Changes Resolution Protocol

When a secure version requires a major version bump, compilation or tests might fail due to API signature modifications. You must resolve these autonomously.

### Refactoring Execution:

1. **Compile and Verify:** Run the project's build, type check or compilation command to find broken contracts or syntax errors. In languages without a compiler, also search for every use of the package, since tests may not cover them all.
2. **Consult Official Documentation:** If an API method has changed, disappeared, or moved:
   * Search online or fetch the package's official migration guide, changelog or release notes.
   * **Do not guess** alternative method signatures. Verify the new API layout against the official documentation, or the installed package's own source and types.
3. **Apply Code Fixes:** Rewrite the outdated usage patterns in the source code to comply with the updated library specifications. Change only what the upgrade requires.

4. **Check for silent behavior changes.** An upgrade can compile and pass the tests, yet behave differently on inputs no test covers. Read the breaking changes list for each function the project uses. Where tests are thin, run the old and new versions on the same edge-case inputs and compare.

If the upgrade needs a newer language runtime than the project declares, stop and ask. That affects deployment, not only the code. If the project declares none, continue and state the new minimum in the report.

---

## 5. Verification & Safe Landing

A remediation is only considered successful when both security and stability criteria are met, for every target.

* **Security Cleanliness:** Run the same audit again, with the same options. The targeted vulnerability must no longer appear in the output.
* **Functional Integrity:** Run the complete unit and integration test suites, and compare with the baseline.
* **Zero Regression:** If tests fail after an upgrade, you must analyze the failure, determine if it is due to a mock data mismatch or a real breaking change, and patch it. Do not downgrade back to a vulnerable version under any circumstance.

### Guardrails

* **No hiding findings.** Do not use ignore flags, allowlists or a raised severity threshold to get a clean audit. If the project already ignores advisories, keep that list and mention it.
* **No weakened tests.** Do not delete, skip or loosen a test to make an upgrade pass.
* **No commit, push or pull request** unless the user asked for one.
* **Clean up** anything you created that was not there before: temporary files, virtual environments, lockfiles, and installed or built output such as `node_modules` or `target`.

---

## 6. Final Report

ALWAYS end with this structure, unless nothing in the repo is supported (Section 1). Leave out a section only if it is empty.

```markdown
## Security remediation report

**Result:** <one sentence: what is fixed, and what still needs attention>

### Targets
| Path | Package manager | Status |
|---|---|---|
| <path> | <manager> | Fixed / Partly fixed / Already clean / Not audited / Unsupported, not audited |

### Fixed
| Package | From → To | Severity | Advisories | Type | How |
|---|---|---|---|---|---|
| <name> | <old> → <new> | <severity> | <ids> | Direct / Transitive via <parent> | Upgrade / Parent upgrade (<parent> <old> → <new>) / Override |

### Code changes
<file, what changed, and the documentation it is based on; any new minimum runtime version; behavior changes to know about even if no code changed>

### Not fixed
<package, advisory, why, and the options; include Low findings>

### Unsupported
<the message from Section 1>

### Verification
<audit and test commands, with before and after results>
```

Report only what you ran. If a check could not run, say which one and why.
