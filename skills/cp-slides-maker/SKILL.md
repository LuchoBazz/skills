---
name: cp-slides-maker
description: Builds interactive lecture slide decks for the cp-slides repository (Docusaurus + React/TSX + Tailwind, single-file decks under src/pages/slides/) in the exact house style: the shared deck chassis, a light/dark theme driven by CSS variables, C++ code highlighting synced with step-by-step animations, and the standard title → sections → checklist → practice structure. Use this skill whenever the user asks to create, add, draft, extend, restyle or convert slides, a deck, a presentation, a lecture, a class or a "clase" / "diapositivas" for any topic in this project (e.g. "make the slides for class 6, BFS and DFS", "add a binary search lecture", "turn these notes into a deck", "add a slide on X to the DP deck", "port this deck to the site"), even if they never mention the skill, React or Docusaurus. Also use it to add or update a class card on the landing page (src/pages/index.tsx), or when a deck looks wrong in dark or light mode.
metadata:
  author: Luis Miguel Báez (LuchoBazz)
  version: "1.0"
---

# cp-slides-maker

Build decks the way `src/pages/slides/07-dynamic-programming.tsx` is built. That file is the
reference implementation (the only finished deck so far). `skills/cp-slides-maker/assets/deck-template.tsx`
is its shared chassis (theme CSS, code highlighter, stepper, visuals, deck shell) with one placeholder
slide per archetype. A new deck is a copy of the template plus your slides.

All paths below are relative to the repo root.

## How the slides are built (stack)

| piece | what it is |
|---|---|
| Site | Docusaurus 3.10 (`docusaurus.config.ts`, `baseUrl: '/cp-slides/'`, deployed to GitHub Pages branch `gh-pages`) |
| Deck | one self-contained React 19 + TypeScript (strict) page: `src/pages/slides/NN-slug.tsx` → URL `/cp-slides/slides/NN-slug`. No Docusaurus `Layout`: the deck is the whole page |
| Styling | Tailwind 3 utilities for layout only (`tailwind.config.js`: `preflight: false`). All colour and component styling is in the deck's own `CSS` template string, injected with `<style>{CSS}</style>` |
| Fonts | Atkinson Hyperlegible (UI) and JetBrains Mono (code, numbers), loaded via `@import` of Google Fonts inside `CSS` |
| Icons | `lucide-react` only (ChevronLeft/Right, Sun, Moon, Play, Pause, RotateCcw, SkipForward, Maximize2, ExternalLink) |
| Code | an in-file C++ tokenizer + `CodeBlock`. Not Prism, not an external highlighter |
| Math | Unicode text in mono spans (`O(n · x)`, `dp[i − 1]`, `10⁸`, `φ`, `wᵢ`, `≤`, `∈`) plus the `sup()` / `minus()` helpers. No KaTeX/MathJax |
| Animation | `useStepper` over precomputed snapshots, CSS transitions, and `prefers-reduced-motion` respected |
| Notes | no speaker notes. The `Note` caption under each animation carries the narration |

Don't add dependencies. Everything a deck needs is already in `package.json`, and
`skills/cp-slides-maker/scripts/check-deck.mts` rejects imports other than `react` and `lucide-react`.

## Workflow

### 1. Plan the lecture before writing code
Write a short teaching plan: what the students should be able to do at the end, the order of
ideas, and which one or two animations will carry the hardest idea. Turn it into `SECTIONS`: 3–6
blocks, each with `name`, a one-word `short` for the top rail, and `minutes` (most sections are
20–30; the final summary is 5–10). The minutes add up to the class length (the DP class is 125).
If the user gave an outline with times, map it one-to-one.

### 2. Create the file from the template
```bash
cp skills/cp-slides-maker/assets/deck-template.tsx src/pages/slides/NN-slug.tsx
```
- `NN` is the two-digit class number and `slug` is kebab-case. Both must match the `href` in
  `src/pages/index.tsx` (the planned ones are `01-complexity`, `02-cpp-stl`, `03-binary-search`,
  `04-prefix-sums`, `05-greedy`, `06-bfs-dfs`, `07-dynamic-programming`).
- Rename `export default function TopicDeck()` to `<Topic>Deck`, and replace the header comment's
  `TODO(topic)` with the topic title.
- **Don't edit anything above the `EXAMPLE SLIDES` banner** except:
  - adding words to `KEYWORDS` / `LIBNAMES` so your C++ highlights correctly
  - adding new types
  - adding a topic-specific visual component next to the existing ones

  The `CSS` string must stay byte-identical to the template; the checker enforces this.
- To extend an existing deck instead, add slide components to that file and rows to its
  `SLIDES`. Don't copy the template again.

### 3. Write the slides
Replace the example slides below the banner. Each slide is a function component. Its data (code
lines, presets, problem lists) goes in consts right above it, under a banner comment with its code:
```
/* ============================================================================
   2.3 Memoized Fibonacci with the tree pruned in sync
   ========================================================================== */
```
Register every slide in `SLIDES` in order: `{ s: sectionId, code: "2.3", C: Component, anim?: true }`.
The title slide is `{ s: 0, code: "" }`. Every section needs at least one slide (otherwise the top
rail crashes). Mark `anim: true` on slides that use `useStepper`; the top rail then shows a dot for
them.

Read `skills/cp-slides-maker/references/components.md` for the component APIs, the step simulation
pattern, the CSS state classes and the table of slide archetypes. When unsure how something
looks, find the matching slide in the DP deck and mirror it.

### 4. Register the class on the landing page
Add an entry to `CLASSES` in `src/pages/index.tsx` (keep it sorted by `id`; un-comment the planned
entry if one exists):
```ts
{
  id: 6,
  date: '2026-09-15',                 // ISO, a weekly cadence (the DP class is 2026-09-22)
  title: 'BFS and DFS',               // sentence case
  description: 'One sentence listing the ideas covered, ending with a period.',
  topics: ['Graphs'],                 // reuse existing topic names when they fit
  slides: 22,                         // = SLIDES.length
  minutes: 100,                       // = sum of SECTIONS minutes
  motif: 'graph',                     // a key of MOTIFS
  href: '/slides/06-bfs-dfs',         // leading slash, no baseUrl (the page adds baseUrl)
},
```
Reuse a `MOTIFS` thumbnail (`dp`, `curve`, `array`, `bars`, `prefix`, `intervals`, `graph`) or add one.
A new motif is a 160×90 SVG `<g>` drawn only with the `S` class map (`S.cell`, `S.done`, `S.read`,
`S.now`, `S.line`, `S.soft`, `S.limit`, `S.mark`) so it works in both themes. Update `NEXT_CLASS`
if it pointed at this class.

### 5. Verify
```bash
node skills/cp-slides-maker/scripts/check-deck.mts src/pages/slides/NN-slug.tsx   # house rules
npm run typecheck                                                              # tsc, strict
npm run build                                                                  # static build; catches SSR (window) errors
npm run start                                                                  # dev server
```
`check-deck.mts` is a typed script that Node runs directly (type stripping, no build step), so it
needs **Node ≥ 22.18**. It takes one argument, the deck path, and exits 0 when the deck passes, 1 when
a rule fails (each failure is printed) and 2 when the argument is missing. It needs no install to run.
To change it, run `npm install` once in `skills/cp-slides-maker/scripts/`, then `npm run typecheck`
there (strict `tsc`, must report zero errors).
Open `http://localhost:3000/cp-slides/slides/NN-slug`. To find overflow automatically, run
`skills/cp-slides-maker/scripts/audit-overflow.js` on that page in each theme: paste it into the browser
console, or pass it to Chrome DevTools MCP `evaluate_script` as `sourcePath`. It returns
`{ slides, theme, problems }`, and an empty `problems` list means everything fits. It stays plain
JavaScript because it runs in the page, not in Node, so it is not type-checked. Step through every slide in **both themes**
(press **T**). Play every animation to the end and try every preset. Look for text that
overflows its panel or the 1280×720 stage. Content must fit without scrolling: if it doesn't, split
the slide or shrink the font within the ranges below. `npm run deploy` publishes to GitHub Pages;
only run it when the user asks.

## Dark and light mode

**How it works.** The deck themes itself, independently of the Docusaurus navbar theme.
- The `CSS` string defines every colour as a custom property on `.deck`, and `.deck.dark`
  overrides the same names.
- The root element is `<div className={`deck ${dark ? "dark" : ""}`}>`.
- `dark` starts from `window.matchMedia("(prefers-color-scheme: dark)")`, inside a `useState`
  initializer with `try/catch` so the static build doesn't crash.
- Users toggle it with the **T** key or the Sun/Moon footer button.

(The landing page is different: it stores the choice in `localStorage['lecture-slides-theme']`,
sets `data-theme` on `<html>`, and uses Tailwind `dark:` classes, which `tailwind.config.js` maps
to `[data-theme="dark"]`.)

**Palette** (from the `CSS` string; contrast is measured against `--sheet`, the panel background):

| token | role | light | dark | contrast L / D |
|---|---|---|---|---|
| `--surround` | outside the stage | `#D8DEE5` | `#0F141C` | |
| `--paper` | stage background (32px grid) | `#EBEEF2` | `#161C28` | |
| `--sheet` | panels, code, cells | `#F9FAFC` | `#1D2433` | |
| `--sheet2` | filled cells, inset boxes | `#E2E7EE` | `#262F41` | |
| `--ink` | body text | `#172033` | `#E3E8F0` | 15.6 / 12.6 |
| `--muted` | ledes, secondary text | `#566077` | `#9AA5B9` | 6.0 / 6.3 |
| `--faint` | line numbers, indices, axes | `#848DA0` | `#6F7B91` | 3.2 / 3.6 |
| `--rule` | borders, dividers | `#CAD1DB` | `#313B4F` | |
| `--grid` | stage grid lines | `rgba(23,32,51,.045)` | `rgba(227,232,240,.03)` | |
| `--accent` / `--accent-soft` | blue: being read, on the stack, links, selected | `#2E4FD1` / 10% | `#90A6FF` / 14% | 6.4 / 6.7 |
| `--accent-ink` | text on solid accent | `#FFFFFF` | `#10172A` | 6.7 / 7.7 on accent |
| `--hl` / `--hl-solid` | yellow: executing or written now | `rgba(245,203,66,.50)` / `#F1C232` | `rgba(234,193,80,.22)` / `#E6BE52` | |
| `--hl-ink` | text on `--hl-solid` | `#2A2100` | `#1C1500` | 9.5 / 10.2 on hl-solid |
| `--good` / `--good-soft` | green: cached, correct, Accepted | `#11805A` / 12% | `#55C795` / 14% | 4.7 / 7.4 |
| `--bad` / `--bad-soft` | red: repeated work, overflow, TLE/WA | `#C0392F` / 10% | `#F27D71` / 13% | 5.2 / 5.9 |
| `--c-kw` `--c-type` `--c-fn` `--c-num` `--c-str` `--c-com` `--c-pre` | C++ tokens | `#2E4FD1 #0C7373 #172033 #AD4C12 #11805A #7A8497 #7747B0` | `#9DB1FF #66CDC8 #E3E8F0 #F3A870 #8AD9AB #77849B #C8AAF3` | comments 3.6 / 4.1, others ≥ 4.7 |

The dark palette is not an inversion. Every hue is lightened and desaturated so it reaches at
least 4.5:1 on the dark sheets, and the highlighter yellow drops to 22% alpha so it doesn't glare.

**Rules that keep a deck correct in both modes:**
1. **Never write a colour literal in a slide.** Use the helper classes (`ink muted faint acc good bad`,
   `panel`, `note`, `verdict`, `ac`/`tn`/`frame` states) or `var(--token)` in an inline style
   (e.g. `background: "var(--sheet2)"`). A hex value that looks right in one mode is wrong in the
   other. The checker rejects hex/rgb/hsl outside `CSS`.
2. **No Tailwind colour utilities and no `dark:` variants in a deck.** `dark:` keys off
   `data-theme`, not `.deck.dark`, so it follows the site theme instead of the deck's **T** toggle.
   Tailwind in a deck is for layout and spacing only.
3. **Pair the inks.** Text on `--hl-solid` uses `--hl-ink` and text on `--accent` uses
   `--accent-ink`. The existing `.cur`, `.active` and `.btn.on` states already do this; copy them.
   Tinted backgrounds (`*-soft`, `--hl`) keep their normal text colour or the matching strong hue.
4. **Body text is `--ink`, secondary is `--muted`.** `--faint` (≈3.2:1) is only for things a student
   can ignore: line numbers, array indices, axis ticks, "min" labels. Never use it for sentences.
5. **SVG goes through CSS classes.** Fills and strokes come from `.ac.*`, `.tn.*`, `.te`, `.arc.*`,
   `.mk-*`, `.bar`, `.axis`. Labels drawn over lines get the halo the DP deck uses
   (`paint-order: stroke; stroke: var(--sheet); stroke-width: 4px`, as in `.arclbl` and `.tn text.val`).
   Arrowhead markers use unique ids per SVG (`useMemo(() => "m" + random)`), as `ArraySVG` does.
6. **Never rely on colour alone.** Every state also changes something else: the active code line
   has a 4px bar, a cache hit is dashed, a repeated node has a thicker border, skipped items are
   struck through, the current node is `now` (3px stroke), and verdicts are words.
7. **Code colours come from the tokenizer** (`--c-*`), so syntax themes switch with the deck. Don't
   paste pre-highlighted HTML, and don't use Prism (the site's Prism theme is github/dracula and
   follows `data-theme`).
8. **Images are a last resort.** The decks draw everything as SVG/HTML so it themes. If you must
   use one, put it in `static/img/` on a `--sheet` panel and check it in both modes.
9. **Motion:** keep transitions at .15–.4s, and leave the global `prefers-reduced-motion` rule
   alone. Autoplaying title motifs check `useReducedMotion()` and show the final frame instead.
10. **SSR safety:** only touch `window`/`document` inside effects, handlers or `try/catch`
    initializers. `npm run build` pre-renders each page in Node.

## Colour language (same meaning on every slide)

| colour | meaning | classes |
|---|---|---|
| yellow highlighter | executing / being written right now | `is-active`, `ac.cur`, `tn.active`, `frame.run`, `chip.cur`, `unfold.now`, `.mantra span` |
| blue | on the call stack, being read, dependency, selected | `is-ctx`, `ac.read`, `tn.waiting`, `frame.wait`, `arc.acc`, `.acc` |
| green | cached, correct, optimal, Accepted | `ac.good`, `tn.hit`, `frame.ret`, `arc.good`, `verdict.good`, `.good` |
| red | repeated work, overflow, wrong, TLE/RE/WA | `is-bad`, `ac.bad`, `tn.dup`, `bar.over`, `.thr`, `verdict.bad`, `.bad` |
| grey | done / inactive / out of scope | `ac.filled`, `tn.done`, `ac.dim`, `arc.mut` |

Keep that mapping, and repeat it in a `Legend` on any slide that introduces new states.

## Standard deck structure (checklist)

- [ ] **Title slide** (`s: 0`). Two-line h1 (78px), one-sentence pitch, a small looping
      animation of the core idea in a panel (`ArraySVG`/`TreeSVG` + the key formula in mono),
      and on the right a "Today's session" agenda (one clickable row per section, minutes, total).
- [ ] **Per section, in roughly this order** (pick what the topic needs, 3–6 slides each):
  - [ ] *Problem or motivation*: the statement, a sample (`.sample`), and why the obvious approach fails.
  - [ ] *Definition / anatomy*: the minimal C++ with its parts highlighted (state, base case, step, invariant…).
  - [ ] *Animated code trace* (`anim: true`): the algorithm running on a small input, with the code
        line, a `Note` caption and the visual in sync, plus 2–4 presets. **At least one per
        algorithmic section.** This is the centrepiece of the deck.
  - [ ] *Complexity / limits*: an interactive "find the cliff" view (slider + Stats + verdict,
        optionally a log-scale chart) that connects the Big-O to TLE at 10⁸–10⁹ ops/s.
  - [ ] *Recurrence / correctness*: the state, the transition and the base case as mono Unicode math, plus a short "why it's correct".
  - [ ] *Pitfalls*: a wrong vs. right toggle with the verdict (overflow, INF choice, off-by-one, loop order).
  - [ ] *Comparison*: a `.tbl-row` table of approach A vs. B, with a rule of thumb.
- [ ] **Checklist / summary** slide: 3–5 numbered questions that turn a statement into code,
      applied to a `Seg`-chosen example.
- [ ] **Practice and next steps** (always last):
  - CSES problems in order, each with a one-line "why"
  - LeetCode warm-ups
  - a Codeforces tag filter link at rating 800–1300
  - a `.note` saying what to solve before next class and what the next lecture covers
- [ ] Slide codes are `section.k` (`1.1`, `1.2`, … `6.2`). A deck has about 20–30 slides for 100–125 minutes.
- [ ] Landing-page `CLASSES` entry added, with `slides` and `minutes` matching the deck.

## Style conventions

- **Language and tone:** English (`en-US` number formatting). Write like a precise teacher:
  - short declarative sentences, present tense, second person ("Drag n and find the cliff.")
  - no exclamation marks, no emoji, no marketing words
  - concrete numbers ("15 calls for only 6 distinct values", "about 50 MB")
  - contest vocabulary: TLE, WA, Runtime Error, Accepted, CSES, judge
- **Titles** are sentence case, about 2–7 words, and can name the idea ("Overlapping subproblems",
  "From O(2ⁿ) to Time Limit Exceeded"). **Ledes** are one sentence (two at most) that say what to
  notice or do on the slide.
- **One idea per slide**, laid out as 2–3 columns of panels. No bullet-list slides: explanations
  are 1–3 short paragraphs in panels, and the rest of the slide is something to interact with.
- **Every content slide is interactive.** At minimum there's a `Seg` of presets or modes; often
  there are also clickable cells, a slider, or a toggle that breaks the code ("Delete the base
  case"). Presets go from small to larger and include one tricky case.
- **Code:** contest-style C++17 (`long long`, global arrays or `vector`, `memset`/`fill`, `INF`,
  `cin`/`cout`), 4–20 lines, 4-space indent, short aligned `//` comments, and a file-name title
  (`coin_tab.cpp`). The code on screen is exactly what the animation executes.
- **Sizes (px)** on the fixed 1280×720 stage:
  - h1 78
  - slide title 31
  - lede 17.5
  - panel heading 16.5–21
  - body 14.5–17
  - code 12.5–16
  - Stat values 22–28
  - small meta text 12–14
- **No numbering in titles.** The slide code shows in the footer and the section on the top rail.
- **Links** use `className="link"`, `target="_blank" rel="noreferrer"`, and an `ExternalLink size={13}` icon for site links.
- **Accessibility:**
  - every icon button has an `aria-label`
  - SVGs have `role="img"` and an `aria-label`
  - `Seg` gets a `label`
  - `Note` is `aria-live`
  - focus rings come from the CSS; don't remove them

## Common mistakes

- Starting from scratch or from another framework instead of copying the template. The chassis
  (stage scaling, keys, rail, theme) is the point.
- Animations that mutate shared state inside `snap()`. Copy arrays and objects (`p.slice()`,
  `{ ...status }`) or every snapshot ends up showing the final state.
- A slide that overflows 720px because a panel grew. Reduce the content or split the slide; don't
  add scrollbars.
- `CLASSES.href` without the leading slash, or with `/cp-slides` already in it (the page prepends
  `baseUrl` itself).
