# External Skills Catalog

A curated list of external skills compatible with Claude Code and Agent SDK-compatible hosts.

---

## Code Quality

### [ponytail](https://github.com/DietrichGebert/ponytail)
Enforces a lazy-coding ruleset — YAGNI, stdlib-first, shortest diff — as an always-on mode with slash commands (`/ponytail-review`, `/ponytail-audit`, `/ponytail-debt`).

**Install:** Add the repo to your agent's skill config (no CLI installer).

---

### [no-mistakes](https://github.com/kunchenguid/no-mistakes)
Gates coding tasks through an AI-driven validation pipeline. Auto-applies safe fixes and escalates judgment calls. Usable as `/no-mistakes <task>` or as a pre-commit gate.

**Install:**

```bash
no-mistakes init
```

---

## Writing & Communication

### [caveman](https://github.com/juliusbrussee/caveman)
Compresses AI agent output to ~65% fewer tokens using fragment-based responses while preserving full technical accuracy. Compatible with 30+ agents.

**Install:**
```bash
# macOS/Linux
curl -fsSL https://raw.githubusercontent.com/JuliusBrussee/caveman/main/install.sh | bash

# Windows
irm https://raw.githubusercontent.com/JuliusBrussee/caveman/main/install.ps1 | iex
```

---

### [humanizer](https://github.com/blader/humanizer/blob/main/SKILL.md)
Strips 33+ patterns of AI-generated writing — inflated language, filler, em-dash overuse, vague attributions — and optionally calibrates to a provided human writing sample.

**Install:** Load as an agent skill in any Claude Agent SDK-compatible host (no CLI installer).

---

## AI / Browser Automation

### [video-use](https://github.com/browser-use/video-use)
Edits video via Claude Code automation — filler removal, color grading, subtitle burning, and animation generation — using `ffmpeg` and `uv` under the hood.

**Install:**
```bash
git clone https://github.com/browser-use/video-use ~/Developer/video-use
ln -sfn ~/Developer/video-use ~/.claude/skills/video-use
cd ~/Developer/video-use && uv sync && brew install ffmpeg
```

---

## Frontend & Design

### [impeccable](https://github.com/pbakaus/impeccable)
Design commands plus a rule-based detector that help the agent avoid generic, AI-looking interfaces. Use it when the frontend keeps coming out the same.

**Install:**
```bash
# From the project root
npx impeccable install
```
Or in Claude Code: `/plugin marketplace add pbakaus/impeccable`, then install Impeccable from `/plugin`. Pick one method.

---

### [shadcn/ui](https://github.com/shadcn-ui/ui)
Official agent skill for shadcn/ui. It reads the project's `components.json` and runs `shadcn info --json` so the agent uses the right components, aliases and registry setup.

**Install:**
```bash
pnpm dlx skills add shadcn/ui
```
Optional MCP server: `pnpm dlx shadcn@latest mcp init --client claude`.

---

## Developer Experience

### [agent-skills](https://github.com/addyosmani/agent-skills)
A collection of 24 opinionated Claude Code skills covering the full dev lifecycle — define, plan, build, verify, review, ship — each enforcing a specific engineering discipline.

**Install:**
```bash
# All skills
npx skills add addyosmani/agent-skills

# Single skill
npx skills add addyosmani/agent-skills --skill <skill-name>
```

---

### [ECC](https://github.com/affaan-m/ECC)
Agent harness performance system — skills, agents, commands, hooks, memory and security tooling for Claude Code, Codex, Cursor, Opencode and more. MIT licensed.

**Install:**
```text
/plugin marketplace add https://github.com/affaan-m/ECC
/plugin install ecc@ecc
```
Or guided setup: `npx ecc-universal@2.2.3 setup` (Node 18+). Pick one method, don't stack installs.

---

### [superpowers](https://github.com/obra/superpowers)
Agentic skills framework and software development methodology — brainstorming, planning, TDD, systematic debugging, code review and subagent-driven development as composable skills.

**Install:**
```text
/plugin install superpowers@claude-plugins-official
```

---

### [find-skills](https://github.com/vercel-labs/skills/blob/main/skills/find-skills/SKILL.md)
Discovers and installs skills from the public ecosystem with `npx skills`. Use it when you are not sure a tool already exists for what you need.

**Install:**
```bash
npx skills add vercel-labs/skills --skill find-skills
```

---

### [claude-mem](https://github.com/thedotmack/claude-mem)
Persistent memory across sessions. It records what the agent does, compresses it, and injects the relevant context into later sessions. Use it when the agent forgets decisions already made.

**Install:**
```bash
npx claude-mem install
```
Or in Claude Code: `/plugin marketplace add thedotmack/claude-mem`, then `/plugin install claude-mem`. `npm install -g claude-mem` installs only the SDK, not the plugin hooks.

---

### [task-observer](https://github.com/rebelytics/one-skill-to-rule-them-all)
Meta-skill that watches your sessions and proposes updates to your other skills or new skill candidates. It changes nothing until you approve. Use it once you have several skills and want them to improve over time.

**Install:**
```bash
npx skills@1.8.1 add rebelytics/one-skill-to-rule-them-all --skill task-observer
```
Or in Claude Code: `/plugin marketplace add rebelytics/one-skill-to-rule-them-all`, then `/plugin install task-observer@one-skill-to-rule-them-all`. Installing the files alone under-triggers: Claude Code also needs the session-start hook and the activation block in `CLAUDE.md` described in its README. Licensed CC BY 4.0.
