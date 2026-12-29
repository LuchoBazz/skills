---
name: gh-pr-review
description: >-
  Review a GitHub pull request and leave inline comments in a PENDING (draft) review under the user's own GitHub account, using the `agynio/gh-pr-review` gh extension. Fetches the PR metadata and diff, reads surrounding code at the PR's head commit, flags real bugs, security holes, race conditions, edge cases, performance problems and logic errors (no style nitpicks), places each comment on a valid diff line, then summarizes what was added. Never submits, approves or publishes anything: the user edits and submits the review themselves. Use whenever the user says "review PR #123", pastes a GitHub pull request URL, asks to "leave review comments on this PR", "code review this pull request", "draft a review I can submit", "look at my teammate's PR", or wants a PR checked for bugs before they approve it, even if they don't mention pending reviews or the extension. Not for reviewing local uncommitted changes that have no PR.
metadata:
  author: Luis Miguel Báez (LuchoBazz)
  version: "1.0"
---

# PR Review (pending, human-in-the-loop)

Review a GitHub PR the way a careful senior engineer would, and leave the findings as inline comments in a **PENDING** review. A pending review is visible only to the user. They read the comments, edit or delete them, and submit the review themselves in GitHub. You do the analysis; the user keeps the final word on what gets posted under their name.

## Step 0: Prerequisites

```bash
gh auth status
gh extension list | grep -q gh-pr-review && echo installed || echo missing
```

- Not authenticated: stop and tell the user to run `gh auth login`.
- Extension missing: ask the user whether you may run `gh extension install agynio/gh-pr-review`, or tell them to run it themselves. Wait for the answer, because installing software on their machine is their call.

## Step 1: Resolve the PR and repo

Accept any of these:

- **A PR URL** such as `https://github.com/owner/repo/pull/42`: take `owner/repo` and `42` from it.
- **A number**, with an optional `-R owner/repo`. Without `-R`, get the repo from the current directory: `gh repo view --json nameWithOwner -q .nameWithOwner`.
- **Nothing:** use the PR of the current branch: `gh pr view --json number,url -q '.number'`. If the branch has no PR, stop and ask which PR to review.

From here on, pass `-R <owner/repo>` and the number explicitly on every command. In a fork, `gh` can otherwise pick the parent repo or the fork without telling you.

## Step 2: Gather context

```bash
gh pr view <n> -R <repo> --json number,title,body,url,state,isDraft,author,baseRefName,headRefName,headRefOid,files
gh pr diff <n> -R <repo>
```

- If `state` is `CLOSED` or `MERGED`, tell the user and ask whether to continue. Reviewing a closed PR is usually a mistake.
- For a large PR, run `gh pr diff <n> -R <repo> --name-only` first, then read the diff file by file, so nothing gets truncated or skimmed.
- Read the title and description. They tell you what the author intended, which is how you spot code that does something else.

**Surrounding code.** A diff hides the guard three lines above the hunk and the caller in another file. Before you claim a bug, read enough of the real file to be sure. Read it at the PR's head commit (`headRefOid`), not from the working tree, because the user's checkout may be on a different branch. Never check out or switch branches for this, since the working tree belongs to the user:

```bash
# If the commit exists locally (same repo, fetched):
git cat-file -e <headRefOid> 2>/dev/null && git show <headRefOid>:<path>
# Otherwise:
gh api "repos/<repo>/contents/<path>?ref=<headRefOid>" -H "Accept: application/vnd.github.raw"
```

## Step 3: Analyze

Look for things that would hurt in production:

- **Bugs and logic errors:** wrong conditions, off-by-one, wrong variable, inverted checks, broken error handling, unhandled `null`/`undefined`/empty input.
- **Security:** injection (SQL, shell, path, template), missing authz checks, secrets in code, unsafe deserialization, SSRF, data leaks in logs or responses.
- **Concurrency:** races, check-then-act, missing `await`, shared mutable state, unreleased locks.
- **Edge cases:** empty collections, zero, negative numbers, unicode, time zones, very large inputs, retries and partial failure.
- **Performance:** N+1 queries, work inside hot loops, unbounded growth, a missing pagination or limit.

Skip style, naming, formatting and personal preference. Linters exist for those, and nits bury the comments that matter.

**The bar for a comment:** you can describe a concrete scenario (this input, this state) that leads to a wrong result, a crash, or an exploit. If you cannot, or a guard elsewhere already handles it, leave it out. One false positive costs the reviewer more trust than a missed nit.

Give each finding a severity:

| Severity | Meaning |
|---|---|
| Critical | Security hole, data loss or corruption, or an outage in a common path |
| High | Wrong behavior that users will hit in normal use |
| Medium | Wrong behavior in an edge case, or a real performance problem |
| Low | A latent bug or risky pattern that is not broken yet |

If you find nothing actionable, skip Steps 5 and 6. Do not start a review: an empty pending review is clutter the user has to delete. Go to Step 8 and say so.

## Step 4: Find a commentable line for each finding

GitHub accepts inline comments only on lines that appear in the diff. Getting the line number right is what makes the comment land on the correct code, so work it out from the hunk header instead of guessing:

```
@@ -a,b +c,d @@
```

- The first line after the header is line `c` of the new file. Go down the hunk and add 1 for each context line (starting with a space) and each added line (`+`). Do not count removed lines (`-`).
- For an added or context line, use that new-file number as `--line`. The side is RIGHT, which is the default.
- For a removed line, count from `a` instead (add 1 for each context and `-` line, skip `+` lines) and pass `--side LEFT`.
- For a finding that spans several lines, pass `--start-line <first>` and `--line <last>`. Both must be in the same hunk.
- Double-check against the file at `headRefOid` from Step 2: the line you picked should contain the code you are talking about.

If the real problem is in code the PR did not touch, comment on the closest changed line that causes it. If no changed line fits, do not force it: list it under "Not posted" in the final summary.

## Step 5: Start the PENDING review

Only once you have at least one finding:

```bash
REVIEW_ID=$(gh pr-review review --start -R <repo> <n> | jq -r .id)
echo "$REVIEW_ID"   # PRR_...
```

The command prints JSON like `{"id":"PRR_kwDO...","state":"PENDING"}`. The id must start with `PRR_`; the extension rejects numeric ids. If `jq` is not installed, read the `id` field from the printed JSON.

GitHub allows one pending review per user per PR, and `--start` resumes an existing one. If the user already had pending comments on this PR, yours are added next to theirs. Mention that in the summary so they are not surprised.

## Step 6: Add the inline comments

Add one comment per finding. Pass the body through a quoted heredoc (`<<'EOF'`), so backticks, `$` and quotes in code reach GitHub unchanged:

````bash
gh pr-review review --add-comment \
  --review-id "$REVIEW_ID" \
  --path src/orders.ts \
  --line 42 \
  --body "$(cat <<'EOF'
**[High] Off-by-one reads past the end of `items`**

`i <= items.length` runs one extra iteration, so `items[i]` is `undefined` on the last pass and `.price` throws.

```suggestion
for (let i = 0; i < items.length; i++) {
```
EOF
)" \
  -R <repo> <n>
````

How to write the comment:

- Start with `**[Severity] short title**`, then one or two sentences on what breaks and when. The author should understand the problem without opening anything else.
- Be direct and constructive. Describe the code, not the person.
- Add a `suggestion` block when the fix is small and certain. GitHub replaces exactly the commented line range (`--start-line` to `--line`) with the block's contents, so the block must be a complete replacement for those lines, with the same indentation. If the fix touches lines outside the range, describe it in prose or in a normal code block instead.

If a command fails because the line is not part of the diff (usually HTTP 422), recompute the line once using Step 4. If it still fails, move on and list that finding under "Not posted".

## Step 7: Never publish (human-in-the-loop)

Everything you add stays PENDING. Submitting a review notifies the author, speaks for the user in public, and cannot be taken back. Approving can unblock a merge. Those decisions belong to the user, so none of the following ever runs as part of this skill, even if the user asks for it in the same message:

- `gh pr-review review --submit` (with any `--event`)
- `gh pr review` in any form (`--approve`, `--comment`, `--request-changes`)
- `gh pr comment`, `gh pr merge`, `gh pr close`, `gh pr ready`
- `gh pr-review comments reply` or `gh pr-review threads resolve` (they act on other people's threads)
- `gh api` calls that POST, PATCH or PUT to reviews, review events, comments or merges

If the user asks you to approve or submit, finish the pending review, then explain that you leave approving and submitting to them, and give them the link from Step 8. Opening the PR in GitHub and clicking "Finish your review" takes a few seconds.

## Step 8: Final summary

Reply in this format:

```markdown
## PR review: <title> (#<n>)

Pending review `<REVIEW_ID>` on <owner/repo>, with <k> inline comments. Nothing has been submitted.

| # | Severity | File:Line | Issue |
|---|---|---|---|
| 1 | High | src/orders.ts:42 | Off-by-one reads past the end of `items` |
| 2 | Medium | src/api.ts:88-91 | Missing `await` on `save()`; errors are swallowed |

**Not posted** (outside the diff or rejected by GitHub):
- src/db.ts:12: connection pool never released on error (unchanged code)

To review, edit and submit:

    gh pr view <n> -R <owner/repo> --web

Then use "Finish your review" to submit as Comment, Approve or Request changes.
```

- Leave out the "Not posted" section when it would be empty.
- If the user already had pending comments on this PR, say that your comments were added to that review.
- If there were no findings, say "No actionable findings; no pending review was created." Add one line on what you checked, so the user can tell a clean result from a shallow one.
