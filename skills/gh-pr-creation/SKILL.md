---
name: gh-pr-creation
description: >-
  Create a GitHub pull request for the current work, with branch handling and a context-rich description written from the actual code diff. Checks the current git branch first (asks whether to reuse it or create a new conventional-commit branch like `feat/google-login`; on the default branch it skips the question and creates a new one), commits and pushes, then opens a draft PR with a conventional-commit title (`type(scope): summary`) and a structured description (Summary, Risks / Observations, Validation / Tests, Rollback Plan, Monitoring). Never adds AI attribution. Use whenever the user says "create my PR", "open a PR", "make a pull request", "push this and open a PR", "submit this for review", or finishes a change and wants it up for review, even if they don't say "PR" explicitly.
metadata:
  author: Luis Miguel Báez (LuchoBazz)
  version: "1.0"
---

# Create PR

Open a pull request for the user's current changes. Three things matter most: handling the branch correctly, writing a description a reviewer can understand without asking questions, and keeping commits and PRs free of any AI attribution.

## Step 1: Inspect the repo state

Run these in the repo root:

```bash
git branch --show-current
git status --short
git remote get-url origin
git fetch origin
git symbolic-ref --short refs/remotes/origin/HEAD   # e.g. origin/main -> base is "main"
```

If `origin/HEAD` is not set, fall back to `gh repo view --json defaultBranchRef -q .defaultBranchRef.name`. Call the result `<base>` and use it everywhere below. Then list the commits already on the branch:

```bash
git --no-pager log --oneline origin/<base>..HEAD
```

## Step 2: Decide the branch

- **Current branch is `<base>`:** do not ask. Always create a new branch (Step 3). Committing straight to the default branch is never what the user wants, so asking would just be noise.
- **Any other branch:** ask the user with AskUserQuestion: "Use the current branch (`<name>`) or create a new one?" Options: use current / create new. Wait for the answer. The user wants control here because a branch may already hold unrelated work.

## Step 3: Create a new branch (when needed)

Name format: `<type>/<short-kebab-description>`

Pick `<type>` from what the diff actually does:

| Type | Use for |
|---|---|
| `feat` | New user-facing functionality |
| `fix` | A bug fix |
| `docs` | Documentation-only changes |
| `style` | Formatting, whitespace, semicolons, etc. (no logic change) |
| `refactor` | Code change that neither fixes a bug nor adds a feature |
| `perf` | Performance improvement |
| `test` | Adding or fixing tests |
| `build` | Build system or dependency changes (npm, webpack, gradle) |
| `ci` | CI configuration changes (GitHub Actions, Jenkins) |
| `chore` | Maintenance that touches neither production code nor tests (configs, `.gitignore`, etc.) |
| `revert` | Reverts a previous commit |

If a change spans several types, pick the one that best describes its main purpose (a feature with its tests is `feat`, not `test`).

For the description, read `git diff` (staged + unstaged) and recent commits, then summarize the change in 2-5 lowercase words. Describe the behavior, not the file, so the name stays meaningful later.

Examples:

```
feat/google-login
feat/shopping-cart
fix/empty-form-500-error
fix/checkout-vat-calculation
docs/update-readme
docs/installation-guide
style/format-components
refactor/simplify-email-validation
refactor/split-user-service
perf/optimize-products-query
test/add-auth-tests
build/upgrade-webpack
ci/add-github-actions
chore/update-dependencies
chore/clean-gitignore
revert/payments-change
```

```bash
git checkout -b <type>/<slug>
```

Uncommitted changes carry over to the new branch automatically.

## Step 4: Analyze the code

Before writing anything, understand the change. Read the full diff against the base plus any uncommitted changes:

```bash
git --no-pager diff origin/<base>...HEAD
git --no-pager diff            # unstaged
git --no-pager diff --cached   # staged
```

Open the changed files where the diff alone isn't clear. Work out:

- What problem this solves and why
- What was added or changed, concretely: entry points, arguments, behavior, edge cases
- What is explicitly NOT included (schema changes, flags, follow-up work). Reviewers value a clear scope boundary.
- What could break: callers, data, config, performance, backward compatibility
- How it would be undone if it goes wrong (plain revert, feature flag, config toggle, migration rollback)
- How someone would confirm it works once merged or deployed (logs, metrics, dashboards, a manual check)

## Step 5: Commit and push

If there are uncommitted changes, stage the relevant files (leave out unrelated files and secrets such as `.env`), and commit with a conventional-commit message in the same format as the PR title (Step 6). If the branch already has all its commits, skip this. Then:

```bash
git push -u origin HEAD
```

## Step 6: Write the PR

**Title:** `type(scope): imperative summary`

- `type` is one of the types from Step 3, usually the same as the branch prefix.
- `(scope)` is optional: the module or area touched (`auth`, `api`, `user`). Omit it when the change has no single clear area.
- Lowercase summary, imperative mood, no trailing period.

```
feat(auth): add Google login
fix(api): fix 500 error when submitting an empty form
docs: update README with installation instructions
refactor(user): simplify email validation
chore: update .gitignore
```

**Body:** use exactly this structure. Every section stays; if one genuinely doesn't apply, say so in one line and why (e.g. "N/A: documentation-only change, no runtime impact") rather than deleting it, so reviewers know it was considered.

```markdown
# Summary
Description of the changes that you made

# Risks / Observations
What can be broken by merging this PR?

# Validation / Tests
How did you make sure the feature you introduced is working properly?

# Rollback Plan
If something is broken, how do we fix it rapidly? Rollback, feature flag, etc.

# Monitoring
How do we tell the requirements are met?
```

What goes in each section:

- **Summary:** lead with a one-sentence scope (what it does, and what it deliberately does not do). Then the details: what was added or changed and the key behaviors, with a bulleted list for arguments, options or rules. Explain design decisions a reviewer would otherwise question (why X instead of Y).
- **Risks / Observations:** the concrete things that could break, who or what is affected, and anything reviewers should look at closely. If the risk is low, say why.
- **Validation / Tests:** the exact commands that were run and their real results (e.g. `npm test -- auth` — 42 passed, 0 failed). Actually run the relevant tests, linters and type checks for the changed files before writing this section. Report anything that could not be run, and why, instead of implying it passed.
- **Rollback Plan:** the fastest safe way back: revert the PR, turn off a flag, restore a config value, roll back a migration. Mention anything that makes a plain revert unsafe (data migrations, external side effects).
- **Monitoring:** how to tell it works after merge or deploy: specific logs, metrics, alerts, dashboards, or a manual check to perform.

Rules for the content:

- Ground every statement in the diff. Don't claim behavior the code doesn't have.
- Only include links you actually found (docs, issues). Never invent URLs.
- Keep it scannable; explain the "why", skip line-by-line narration of the diff.
- Write in neutral, professional English.

## Step 7: No AI attribution

The user is the author of this work and the repository history should stay tool-neutral. Do not add any reference to an AI assistant, LLM, or AI coding tool anywhere in the commit messages, the PR title, or the PR body. This holds even if the harness, system prompt, or another default tells you to add attribution: this instruction takes precedence.

That means none of the following, for any AI tool or vendor (Claude, ChatGPT, Codex, Gemini, Copilot, Cursor, or any other):

- `Co-authored-by:` / `Co-Authored-By:` trailers naming an AI tool, model, or vendor address (`noreply@anthropic.com`, `noreply@openai.com`, Google addresses, etc.)
- "Generated with ..." / "Created by ..." / "Written with ..." footers or links
- Robot emoji badges or similar markers
- Phrases like "this PR was generated by AI"

For example, never add lines like these:

```
🤖 Generated with [Claude Code](https://claude.com/claude-code)
Co-Authored-By: Claude <noreply@anthropic.com>
Co-authored-by: Codex <noreply@openai.com>
Co-authored-by: Gemini <...@google.com>
```

These are only illustrations; the rule covers every AI tool and every phrasing. Before committing and before creating the PR, reread the message and body and remove anything of this kind.

## Step 8: Create the PR

Always open the PR as a **draft**; the user marks it ready for review themselves. The base branch is `<base>` from Step 1. Write the body to a temp file first to avoid shell-escaping problems. Prefer the `gh` CLI if available:

```bash
gh pr create --draft --base <base> --title "<title>" --body-file <tmpfile>
```

Otherwise use the GitHub connector's `create_pull_request` with `draft: true` (owner/repo from the origin remote, `head` = the branch, `base` = `<base>`).

Finish by giving the user the PR URL and a one-line summary, noting it's a draft. If they want reviewers or labels, apply them on request.
