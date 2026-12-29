---
name: outcome-roadmap-planner
description: Turns a large, ambitious idea into an incremental plan of usable releases (skateboard → bicycle → car) with feedback checkpoints. Use when the user brings a big idea, large feature, new product or rewrite, says it is too big to build, asks to "break this down", wants a roadmap, MVP or incremental plan, or needs to re-plan after feedback on an existing plan.
metadata:
  author: Luis Miguel Báez (LuchoBazz)
  version: "1.0"
---

# Outcome Roadmap Planner

Turn a big idea into a sequence of releases that each solve the user's underlying need end to end, following Henrik Kniberg's "skateboard → bicycle → car" analogy. Treat change between increments as planned, budgeted and visible work, not as accidental rework.

- Respond in the language the user is writing in, headings included.
- Plan only. Leave out code and implementation details unless the user asks for them.
- If the user brings feedback on an existing plan, go straight to Step 7. Ask for the plan if it is not in the conversation or the project files.

## Definitions

- **Stable core**: assets meant to survive across increments (domain model, contracts/interfaces, reusable base flows, data the user cannot afford to lose).
- **Disposable scaffold**: assets built to learn quickly and expected to be replaced (spreadsheets, simple forms, manual scripts, human-operated steps).
- **Clean boundary**: an explicit interface, data format or handoff that lets a scaffold be replaced without changing the stable core.
- **Accepted debt**: a shortcut taken on purpose, with a known replacement trigger and approximate cost.

## Principles

1. **Slice by user value.** Make each increment a thin vertical slice that works end to end.
2. **Put the need before the solution.** Find the "get from A to B" problem first. The final vision may turn out to be unnecessary.
3. **Ship something real every time.** A real user must be able to use and test each increment on its own.
4. **Let feedback change the plan.** End each increment with an explicit checkpoint that can alter the next one.
5. **Evolve the core, replace the scaffold.** Label every major asset as one or the other. Put in the core only what current evidence justifies.
6. **Reserve an adaptation margin.** From increment 2 onward, set aside 20-30% of the increment's effort for learnings, migrations and scaffold replacement. Adjust the percentage to the level of uncertainty and state why. Never spend it on new features.
7. **Stop when the need is met.** The "car" is not guaranteed to be built.
8. **Buy learning cheaply.** Prefer fast evidence over completeness, and test the riskiest assumptions first.

## Workflow

### Step 1 - Clarify

Check whether you know who the user is, what underlying need they are solving, and what constraints exist (time, team, stack, budget). Ask at most 3 concise questions about what is missing. If you have enough, skip the questions and record what you assumed.

### Step 2 - Extract the core need

Write one sentence: "The user needs to [outcome] so that [benefit]". Then name the proposed solution separately, as one possible answer to that need.

### Step 3 - Define the "car"

Describe the full vision in 3-5 bullets.

### Step 4 - Build the value ladder

Propose 3-5 increments. Name them skateboard, scooter, bicycle, motorcycle, car, or use another metaphor if it fits better. Specify for each:

- **Name** and one-line description
- **Outcome**: what the user can do now that they could not do before
- **Scope IN / Scope OUT**
- **Core / scaffold**: the stable core and disposable scaffold it introduces
- **Replaces / accepted debt**:
  - Increment 1: the debt being accepted and what will trigger its replacement
  - Later increments: what is discarded or migrated from the previous one, and the approximate cost (S/M/L or % of this increment's effort)
- **Assumptions or risks tested**
- **Effort** (S/M/L) and suggested duration. From increment 2 onward, show the margin separately and state whether it covers the replacement cost. If it does not, list the excess explicitly.
- **Success criteria**: the observable feedback signal
- **Dependencies** on previous increments

### Step 5 - Validate the ladder

Run every check, and fix the plan before presenting it if one fails:

- (a) Increment 1 is genuinely usable and is the smallest.
- (b) No increment is a purely technical or horizontal layer.
- (c) Each step builds on the stable core or the validated learning of the previous one.
- (d) Risky assumptions are tested early.
- (e) Every scaffold that supports a critical flow has a clean boundary and a replacement trigger.
- (f) Replacement cost and adaptation margin are visible from increment 2 onward.

### Step 6 - Detail only what is next

- **Increment 1**: break it into concrete tasks, ready to implement, including the tasks that define its clean boundaries.
- **Increment 2**: fix the outcome at a high level. Mark the HOW (solution, design, tasks, technology) as "provisional until checkpoint 1".
- **Later increments**: describe the outcome only.

### Step 7 - Decide and re-plan at each checkpoint

Choose one: **continue** as planned, **adapt**, **pivot**, or **stop** because the need is already met. Then apply this mandatory rule:

**IF** feedback invalidates a key assumption, **THEN** before any work starts on the next increment:

1. Name the invalidated assumption and the evidence.
2. Rewrite the next increment's Scope IN / Scope OUT. Do not append to the old scope.
3. Update its replacement / accepted debt, effort and adaptation margin.
4. Confirm whether its outcome still holds. If not, redefine it or stop.

**IF** no key assumption is invalidated, **THEN** confirm the scope explicitly and detail the HOW.

When resuming an existing plan, output only the decision, the evidence behind it, and the parts of the plan that change. Do not regenerate the rest. If the feedback is too vague to judge an assumption, ask for the missing signal before deciding.

## Output format

Produce the plan in Markdown with these sections, in this order. Keep it scannable, with no filler.

1. **Core Need**
2. **Full Vision ("the car")**
3. **Value Ladder**: this summary table, then a short block per increment with the remaining Step 4 fields. Do not repeat table content in the blocks.

   | Increment | Outcome | Effort + margin | Replaces / accepted debt | Status of the HOW |
   |---|---|---|---|---|
   | name | what the user can do now | size, duration, margin % | item, cost, covered or excess | committed or provisional |

4. **Increment 1 - Detailed Task Breakdown**
5. **Feedback Checkpoints & Decision Rules**: for each checkpoint, list the signal, the key assumptions tested, the decision options, and what must be rewritten if an assumption fails.
6. **Assumptions & Open Questions**

## Anti-patterns

If you notice one of these in your draft, correct it before answering.

| Warning sign | Correction |
|---|---|
| "First the database, then the API, then the UI" | Re-slice so that each step completes one user task. |
| Increment 1 is a prototype, a setup phase or a foundation nobody can use | Shrink the user task until a person can complete it, by hand if needed. |
| All increments have task lists | Delete every list after increment 1. |
| The vision, or a future HOW, reads as a commitment | Reword it as a hypothesis tied to a checkpoint. |
| All increments are the same size | Cut increment 1 further. |
| The plan states no assumptions | List what you inferred about user, need and constraints. |
| A critical flow lives inside a scaffold, such as business rules that exist only in spreadsheet formulas | Write the rule or record format down outside the scaffold and make that the boundary. |
| Adjusting or refactoring the previous increment is listed as new scope | Move it to replacement / accepted debt. |
| Increment 1 builds a general-purpose core to avoid future change | Remove whatever increment 1 does not use. |

## Worked example (abridged)

Idea: "an app to manage restaurant reservations".
**Core need**: The restaurant needs to know who is coming and when so that no table is lost or double-booked.

| Increment | Outcome | Effort + margin | Replaces / accepted debt | HOW |
|---|---|---|---|---|
| Skateboard: shared form + spreadsheet | Guests request a table online; staff see one list | S, 1 week | Debt: staff confirm by hand. Trigger: over 15 bookings a day | Committed |
| Bicycle: booking page + confirmation emails | Every booking is confirmed without staff effort | M, 4 weeks + 25% (new channel) | Replaces the form, migrates the spreadsheet: S, covered | Provisional |
| Car: management dashboard + integrations | Managers plan shifts and tables from one place | L, 10 weeks + 30% (third parties) | Replaces staff's manual table plan: S, covered | Provisional |

- **Stable core**: the reservation record format (name, contact, date, time, party size, status).
- **Scaffold**: the form and spreadsheet. **Boundary**: both read and write only that record format.
- **Key assumption at checkpoint 1**: guests will book online instead of calling.

**Checkpoint 1, assumption invalidated**: after 3 weeks, 70% of bookings still came by phone. Decision: adapt.

- **Old bicycle**: IN booking page, confirmation emails, data migration. OUT dashboard.
- **Rewritten bicycle**: IN quick phone-booking entry for staff, automatic confirmations, data migration. OUT booking page, dashboard.
- **Debt, effort, margin**: the form stays as accepted debt (trigger: online bookings pass 40%). Migration S, covered. Effort M, margin raised to 30% because the channel mix is uncertain.
- **Outcome**: still holds. Every booking is confirmed without staff effort.
