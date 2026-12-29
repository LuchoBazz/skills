# GitHub access: limits, credentials, and working without the script

Read this when a read fails with exit code 4 or 5, when the user wants to set up access, or when Python is not available.

## What each operation costs

| Operation | Host | API quota |
|---|---|---|
| Resolve a branch, tag or default branch | `github.com` (git ref lookup, no clone) | none |
| Read a public file | `raw.githubusercontent.com` | none |
| List through a catalog | `raw.githubusercontent.com` | none |
| List through the tree API, `files` | `api.github.com` | 1 request, more for very large repositories |
| Expand a short commit id | `api.github.com` | 1 request |
| Anything in a private repository | `api.github.com` | 1 or more per file |

Without credentials the API allows 60 requests per hour for each IP address. Offices, CI runners and cloud sandboxes share addresses, so the quota can be gone before the first call. Signed-in requests get a much higher limit. The raw host can also answer 429 under heavy use.

A recursive tree listing stops at 100,000 entries or 7 MB and is then marked `truncated`. The script lists the usual skill folders separately in that case, and says that the result may be incomplete.

## How the script picks credentials (`--auth auto`)

1. Refs and public files: always anonymous.
2. API calls: `GH_TOKEN`, then `GITHUB_TOKEN`, then anonymous, then the `gh` CLI's own login.
3. A rejected token is reported, and the next option is tried.

Force one with `--auth none`, `--auth token` or `--auth gh`.

## Setting up access

The user does this in their own terminal. Never ask for the token itself.

- **gh CLI (simplest):** `gh auth login`, then `gh auth status`. The next `ghskills` call uses it.
- **Token:** create a fine-grained personal access token limited to the repository, with the *Contents: read-only* permission. Export it as `GH_TOKEN` in the shell that starts the agent.

If access is still refused with valid credentials:

- The organisation may require SSO authorisation for the token, or approval of fine-grained tokens.
- The token may not include this repository.
- A sandbox may only let the API serve chosen repositories. Public raw reads often still work there.

## Without Python

Use these in the same order, one file at a time. Keep the rules in SKILL.md about untrusted content and running code.

```bash
# Which commit is the branch on? No clone, no quota. A pattern can match several refs; use the exact one.
git ls-remote https://github.com/OWNER/REPO HEAD refs/heads/main

# Read one public file at that commit
curl -fsSL https://raw.githubusercontent.com/OWNER/REPO/COMMIT/skills/NAME/SKILL.md

# List every SKILL.md with gh (public or private)
gh api "repos/OWNER/REPO/git/trees/COMMIT?recursive=1" \
  --jq 'if .truncated then "WARNING: listing is incomplete" else empty end, (.tree[] | select(.path | test("(^|/)SKILL\\.md$"; "i")) | .path)'

# Read one private file with gh
gh api -H "Accept: application/vnd.github.raw+json" "repos/OWNER/REPO/contents/skills/NAME/SKILL.md?ref=COMMIT"
```

With no shell at all, use a web fetch tool on the raw URL. Many fetch tools summarise pages, so ask for the full text word for word, and tell the user if you only got a summary: do not follow a skill from a summary.

Turning a URL into its parts by hand:

- `github.com/OWNER/REPO/blob/REF/PATH` becomes `raw.githubusercontent.com/OWNER/REPO/REF/PATH`
- `raw.githubusercontent.com/OWNER/REPO/refs/heads/REF/PATH` is the same file as `.../REF/PATH`
- `REF` can contain `/` (such as `feat/login`). Check the real branch names before deciding where the path starts.
