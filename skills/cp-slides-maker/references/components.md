# Deck chassis: component and CSS class reference

Everything here already exists in `skills/cp-slides-maker/assets/deck-template.tsx`, copied from
`src/pages/slides/07-dynamic-programming.tsx`. Read this file when you write slides, so you reuse
the chassis instead of inventing new components or colours. For a full working example of any
pattern, search the DP deck for the component name.

## Contents
1. Layout primitives: `Slide`, `panel`, `Note`, `Stat`, `Legend`, `Seg`
2. Code: `CodeBlock` and the C++ tokenizer
3. Animations: `useStepper`, `StepControls`, and the step simulation pattern
4. Visuals: `ArraySVG`, `GridSVG`, `TreeSVG`, call-stack frames, charts
5. CSS state classes (cheat sheet)
6. Slide archetypes found in the DP deck

---

## 1. Layout primitives

**`<Slide title lede>`** wraps every content slide (all except the title). Title: 31px bold, sentence
case. Lede: one muted sentence, max 860px wide. Children fill the remaining height, so give the
root child `h-full`.

```tsx
<Slide title="Visualizing the call stack" lede="Each active call owns a frame. Stack memory grows with depth, not with the total number of calls.">
  <div className="grid h-full" style={{ gridTemplateColumns: "1fr 1fr", gap: 28 }}>…</div>
</Slide>
```

Layout uses Tailwind utilities (`flex`, `grid`, `gap-*`, `p-*`, `h-full`, `min-h-0`, `flex-1`). Most
column templates and font sizes are inline `style={{ … }}` values in px, because the stage is a
fixed 1280×720 canvas.

- **`.panel`**: the card surface (`--sheet`, 1px `--rule` border, radius 10). Use `p-4` or `p-5`. Panel
  headers are a bold 16.5–19px `div` with an optional right-aligned `Seg` or mono meta text.
- **`<Note>`**: the step caption (yellow left border, `aria-live="polite"`, min height 72px). It
  replaces speaker notes: whatever the presenter would say about the current step goes here.
- **`<Stat label value tone? size?>`**: a muted label over a big mono number. `tone` is a
  colour class: `"acc" | "good" | "bad" | ""`.
- **`<Legend items={[["active","executing now"],["waiting","on the stack, waiting"],["done","returned"]]}>`**:
  pill swatches that reuse the `.tn` tree-node state classes.
- **`<Seg options value onChange label>`**: a segmented control for presets (`n = 3/4/5/6`,
  inputs, modes). Options are values or `{ value, label }`. Prefer it to free text inputs.
- Other text helpers: `.mono`, `.ink`, `.muted`, `.faint`, `.acc`, `.good`, `.bad`, `.rule-b`, `.rule-t`,
  `.link`, `.kbd`, `.mantra` (a big bold sentence with a highlighter underline:
  `<p className="mantra"><span>…</span></p>`), `.verdict.good` / `.verdict.bad` (judge verdict
  badge, e.g. "Accepted" / "Time Limit Exceeded"), `.btn`, `.btn.on`, `.btn.icon`.

## 2. Code

```tsx
const FIB_NAIVE = [
  "long long fib(int n) {",
  "    if (n <= 1) return n;            // base case",
  "    return fib(n - 1) + fib(n - 2);  // recursive step",
  "}",
];
<CodeBlock title="fib_naive.cpp" lines={FIB_NAIVE} active={s.line} size={14} />
```

| prop | meaning |
|---|---|
| `lines` | `string[]`, one C++ line per entry, 4-space indent, aligned `//` comments |
| `active` | 0-based line index highlighted yellow with a left bar (`-1` = none) |
| `ctx` | lines tinted blue (context, e.g. the loop header around the active line) |
| `bad` | lines tinted red with a red bar (bug, overflow) |
| `strike` | lines struck through (deleted code, e.g. "delete the base case") |
| `size` | font px, 12.5–16 |
| `title` | the file name shown in the header, e.g. `"coin_tab.cpp"` |

The tokenizer only knows the words in `KEYWORDS` and `LIBNAMES`. If your snippets use other STL
names (`queue`, `pair`, `priority_queue`, `lower_bound`, `set`, `deque`, `INF`, …), add them to
`LIBNAMES` (type colour) or `KEYWORDS`. Any identifier followed by `(` is coloured as a function.
Lines starting with `#` take the preprocessor colour.

## 3. Animations: the step simulation pattern

Every animation is a **precomputed list of snapshots**. A pure function runs the algorithm once
and pushes a snapshot each time something visible happens. The slide then indexes that list with
`useStepper`. This keeps the code highlight, caption and visual in sync by construction.

```tsx
interface FactStep { line: number; note: string; stack: FactFrame[]; output?: number; }

function buildFactSteps(N: number): FactStep[] {
  const steps: FactStep[] = [];
  const stack: FactFrame[] = [{ key: "main", label: "main()", state: "main", note: `waiting for fact(${N})` }];
  const snap = (line: number, note: string, extra?: Partial<FactStep>) =>
    steps.push({ line, note, stack: stack.map((f) => ({ ...f })), ...(extra || {}) });   // copy mutable state!
  snap(6, `main() calls fact(${N}). Its frame will sit on top of main's frame.`);
  const rec = (n: number): number => {
    stack.push({ key: `f${n}`, label: `fact(n = ${n})`, state: "run", note: "running" });
    snap(0, `Enter fact(${n}). A frame is pushed to hold n = ${n} and the return address.`);
    // … one snap per line executed …
  };
  rec(N);
  return steps;
}

function CallStackSlide() {
  const [N, setN] = useState(4);
  const steps = useMemo(() => buildFactSteps(N), [N]);
  const st = useStepper(steps.length, N);       // 2nd arg: reset key (resets to step 0 when the preset changes)
  const s = steps[st.i];
  return (
    <Slide title=… lede=…>
      <div className="flex flex-col h-full gap-4">
        <div className="grid flex-1 min-h-0" style={{ gridTemplateColumns: "520px 1fr", gap: 24 }}>
          <div className="flex flex-col gap-3">
            <CodeBlock title="stack.cpp" lines={code} active={s.line} size={15} />
            <Note>{s.note}</Note>
            <Seg … value={N} onChange={setN} />
          </div>
          <div className="panel p-4 flex flex-col">… draw s …</div>
        </div>
        <StepControls st={st} />                    {/* always the bottom row */}
      </div>
    </Slide>
  );
}
```

Rules:
- The first snapshot is `line: -1` with a "Press Play or ↓ to …" note. The last is `line: -1` with
  `final: true` and a summary note ("Done: … in N calls …").
- Notes are full sentences with the actual numbers (`p[3] = p[2] + a[2] = 4 + 4 = 8.`).
- Keep a total of about 15–80 steps for the default preset. Offer 2–4 presets in a `Seg`, small to
  larger.
- `useStepper` registers itself with the deck, so ↓ ↑ Space work and the top rail dot lights
  up. Only one stepper per slide.
- Mark the slide `anim: true` in `SLIDES`.
- Hand-driven reveals that are not synced to code (e.g. "Unfold one call") use a plain `useState`
  counter with a primary `btn on` and a "Start over" `btn`. Those slides are not `anim`.

## 4. Visuals

**`<ArraySVG values cls arcs? onCell? cw ch top>`**: a row of cells with index labels and curved
dependency arrows above them.
- `values: string[]` (use `"·"` or `""` for empty cells)
- `cls(i)` returns `"cur" | "read" | "filled" | "good" | "bad" | "empty" | "dim" | ""`
- `arcs: { from, to, kind: "acc"|"good"|"mut"|"bad", label? }[]`
- `top` reserves vertical space for the arcs (use ~20 when there are no arcs)
- `onCell` makes cells clickable ("Click any sum i.")

**`<GridSVG rows cls(r,c) arcs rowLabels rowCls lw onCell>`**: a 2D table with column headers and
straight arrows between rows (`{ fr, fc, tr, tc, kind, label }`). `lw` is the left gutter width for
row labels.

**`<TreeSVG nodes layout stateOf height label>`**: a tidy tree. Build `TreeNode[]`
(`{ id, n, parent, depth, children }`) in your simulation, then call `layoutTree(nodes)` once.
`stateOf(id)` returns `{ visible, cls, val?, edge? }`, where `cls` is from the `.tn` classes below
and `edge: "live"` colours the edge to the parent. `stackPath(nodes, activeId)` gives the
root→active path for a "stack: f(5) › f(4) › …" line. For graphs, write a small SVG with the same
classes: nodes as `<g className="tn …">` and edges as `.te` / `.te.live` / `.dag-e`.

**Call-stack frames**: `<div className={`frame ${state}`}>` with `state` ∈ `run` (yellow),
`wait` (blue border), `ret` (green), `main` (grey), stacked bottom-up.

**Charts** (complexity, "find the cliff"): a hand-written SVG with `.gridline`, `.axis`, `.axis.on`,
`.bar`, `.bar.over`, `.bar.sel`, and a threshold line `.thr` + `.thr-l` label. Pair it with a range
`<input type="range">`, two `Stat`s and a `verdict`. See `BlowupSlide` in the DP deck.

**Other ready-made bits**: `.chip` / `.chip.cur` / `.chip.skip` (item tokens), `.coinseg.acc|good`
(segments of a total), `.dot` / `.dot.on` / `.dot.root` (a state-space dot grid), `.gauge > span`
(a fill bar), `.freq-row` + `.freq-bar` (clickable frequency rows), `.sample` (sample I/O block),
`.tbl-row` (3-column comparison table), `.unfold.now|error|done` (hand expansion lines).

## 5. CSS state classes (cheat sheet)

| family | states | meaning in the colour language |
|---|---|---|
| `.code-line` | `is-active`, `is-ctx`, `is-bad`, `is-strike` | executing / context / wrong / deleted |
| `.ac` (array cell) | `cur`, `read`, `filled`, `good`, `bad`, `empty`, `dim` | writing now / being read / done / optimal / wrong / unset / out of scope |
| `.tn` (tree node) | `active`, `waiting`, `done`, `base`, `hit`, `dup`, `now` | executing / on stack / returned / base case / cache hit (dashed) / repeated work / current (thick) |
| `.te` (tree edge) | `live` | edge on the current call path |
| `.arc`, `.arclbl`, `.mk-*` | `acc`, `good`, `mut`, `bad` | dependency arrows |
| `.frame` | `run`, `wait`, `ret`, `main` | call stack frames |
| `.verdict` | `good`, `bad` | Accepted / TLE, WA, RE |
| `.btn` / `.seg button` | `on` | selected |

## 6. Slide archetypes found in the DP deck

| archetype | layout | DP example |
|---|---|---|
| Title + agenda | `1.5fr 1fr`: h1 78px, one-line pitch, an animated motif in a panel, a clickable agenda with minutes | `TitleSlide` |
| Anatomy / definition | `1fr 1fr`: annotated `CodeBlock` + `btn` tabs per part + an explanation panel; right: a hand-driven reveal | `AnatomySlide` |
| Animated code trace | `520px 1fr` + `StepControls` row: code + Note + stats left, visual right | `CallStackSlide`, `NaiveFibSlide`, `CoinTabSlide` |
| Concept pair + mantra | `0.85fr 1.15fr`: two bold-titled paragraphs + `.mantra` left; a toggleable visual + Note right | `CoreIdeasSlide` |
| Limits / blow-up chart | `1fr 390px`: an SVG bar chart with a threshold + slider; Stats + verdict right | `BlowupSlide` |
| Setup tabs | `Seg` tabs that swap `CodeBlock` variants + an explanation | `CacheSetupSlide` |
| Problem statement | statement + sample I/O (`.sample`) + a greedy-vs-optimal counterexample with presets | `CoinProblemSlide`, `KnapProblemSlide` |
| State + recurrence | `470px 1fr`: State / Transition / Base case blocks (mono, with Unicode math) + a "why it's correct" paragraph; right: a clickable `ArraySVG` with arcs | `RecurrenceSlide` |
| Comparison | `.tbl-row` table + a rule of thumb, optionally with a live counterexample panel | `CompareSlide` |
| Pitfall / edge case | `Seg` modes of a wrong vs. right implementation, with the `verdict` | `UnreachableSlide` |
| Checklist | numbered rows `44px 440px 1fr`, with the right column applied to a `Seg`-chosen example | `ChecklistSlide` |
| Practice | `1.35fr 1fr`: CSES list (number, link, one-line "why"), LeetCode warm-ups, Codeforces filter, a "Before next class" note | `PracticeSlide` |
