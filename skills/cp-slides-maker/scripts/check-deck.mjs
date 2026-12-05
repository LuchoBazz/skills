#!/usr/bin/env node
// Checks a deck file against the house conventions that keep it correct in
// light and dark mode and keep the deck chrome working.
// Usage: node skills/cp-slides-maker/scripts/check-deck.mjs src/pages/slides/NN-slug.tsx
import { readFileSync } from "node:fs";

const file = process.argv[2];
if (!file) {
  console.error("usage: node skills/cp-slides-maker/scripts/check-deck.mjs <deck.tsx>");
  process.exit(2);
}
const src = readFileSync(file, "utf8");
const template = readFileSync(new URL("../assets/deck-template.tsx", import.meta.url), "utf8");

const cssOf = (s) => {
  const m = s.match(/const CSS = `([\s\S]*?)\n`;/);
  return m ? m[1] : null;
};
const block = (s, name) => {
  const m = s.match(new RegExp(`const ${name}[^=]*= \\[([\\s\\S]*?)\\n\\];`));
  return m ? m[1] : "";
};

const fails = [];
const check = (ok, msg) => { if (!ok) fails.push(msg); };

const css = cssOf(src);
check(css !== null, "no `const CSS = `...`;` theme stylesheet found");
check(css === null || css === cssOf(template), "CSS string differs from the template: the palette and component classes must be copied verbatim");

const rest = css === null ? src : src.replace(css, "");
const colors = rest.match(/#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(/g);
check(!colors, `hardcoded colours outside the CSS string (${colors && [...new Set(colors)].join(", ")}): use var(--…) or a theme class`);
check(!/\bdark:[a-z]/.test(src), "Tailwind `dark:` classes found: the deck themes through .deck.dark CSS variables, not data-theme");

const imports = [...src.matchAll(/^import .* from "([^"]+)";?$/gm)].map((m) => m[1]);
const extra = imports.filter((p) => p !== "react" && p !== "lucide-react");
check(extra.length === 0, `imports outside react / lucide-react: ${extra.join(", ")}`);

const sections = [...block(src, "SECTIONS").matchAll(/\bid:\s*(\d+)/g)].map((m) => +m[1]);
const slideS = [...block(src, "SLIDES").matchAll(/\bs:\s*(\d+)/g)].map((m) => +m[1]);
check(sections.length > 0, "no SECTIONS array found");
check(slideS.length > 0, "no SLIDES registry found");
check(slideS[0] === 0, "SLIDES[0] must be the title slide (s: 0)");
for (const id of sections) check(slideS.includes(id), `section ${id} has no slides (TopRail would crash)`);
for (const s of slideS) check(s === 0 || sections.includes(s), `slide in section ${s}, which is not in SECTIONS`);
check(slideS.every((s, i) => i === 0 || s >= slideS[i - 1]), "SLIDES are not ordered by section");
const animated = (block(src, "SLIDES").match(/\banim:\s*true\b/g) || []).length;
check(animated > 0, "no slide has `anim: true`: every deck needs at least one step-through animation");

check(/^export default function \w+\(/m.test(src), "no `export default function` deck component");
const topLevel = src.split("\n").filter((l) => /^\S/.test(l) && /\b(window|document|localStorage)\./.test(l));
check(topLevel.length === 0, `browser globals at module top level break \`npm run build\` (SSR): ${topLevel.join(" | ")}`);

if (fails.length) {
  console.error(`✗ ${file}`);
  for (const f of fails) console.error(`  - ${f}`);
  process.exit(1);
}
console.log(`✓ ${file}: ${slideS.length} slides, ${sections.length} sections, ${animated} animated`);
