#!/usr/bin/env node
// Checks a deck file against the house conventions that keep it correct in
// light and dark mode and keep the deck chrome working.
// Usage: node skills/cp-slides-maker/scripts/check-deck.mts src/pages/slides/NN-slug.tsx
// Exit codes: 0 ok, 1 checks failed, 2 usage error. Needs Node >= 22.18.
import { readFileSync } from "node:fs";
import { join } from "node:path";

const USAGE = "usage: node skills/cp-slides-maker/scripts/check-deck.mts <deck.tsx>";

function cssOf(s: string): string | null {
  const m = s.match(/const CSS = `([\s\S]*?)\n`;/);
  return m?.[1] ?? null;
}

function block(s: string, name: string): string {
  const m = s.match(new RegExp(`const ${name}[^=]*= \\[([\\s\\S]*?)\\n\\];`));
  return m?.[1] ?? "";
}

function numbers(re: RegExp, s: string): number[] {
  return [...s.matchAll(re)].map((m) => Number(m[1]));
}

function main(argv: readonly string[]): number {
  const file = argv[0];
  if (!file) {
    console.error(USAGE);
    return 2;
  }
  const src = readFileSync(file, "utf8");
  const template = readFileSync(join(import.meta.dirname, "../assets/deck-template.tsx"), "utf8");

  const fails: string[] = [];
  const check = (ok: boolean, msg: string): void => {
    if (!ok) fails.push(msg);
  };

  const css = cssOf(src);
  check(css !== null, "no `const CSS = `...`;` theme stylesheet found");
  check(css === null || css === cssOf(template), "CSS string differs from the template: the palette and component classes must be copied verbatim");

  const rest = css === null ? src : src.replace(css, "");
  const colors = rest.match(/#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(/g);
  check(!colors, `hardcoded colours outside the CSS string (${colors ? [...new Set(colors)].join(", ") : ""}): use var(--…) or a theme class`);
  check(!/\bdark:[a-z]/.test(src), "Tailwind `dark:` classes found: the deck themes through .deck.dark CSS variables, not data-theme");

  const imports = [...src.matchAll(/^import .* from "([^"]+)";?$/gm)].map((m) => m[1]);
  const extra = imports.filter((p) => p !== "react" && p !== "lucide-react");
  check(extra.length === 0, `imports outside react / lucide-react: ${extra.join(", ")}`);

  const slidesBlock = block(src, "SLIDES");
  const sections = numbers(/\bid:\s*(\d+)/g, block(src, "SECTIONS"));
  const slideS = numbers(/\bs:\s*(\d+)/g, slidesBlock);
  check(sections.length > 0, "no SECTIONS array found");
  check(slideS.length > 0, "no SLIDES registry found");
  check(slideS[0] === 0, "SLIDES[0] must be the title slide (s: 0)");
  for (const id of sections) check(slideS.includes(id), `section ${id} has no slides (TopRail would crash)`);
  for (const s of slideS) check(s === 0 || sections.includes(s), `slide in section ${s}, which is not in SECTIONS`);
  check(slideS.every((s, i) => i === 0 || s >= (slideS[i - 1] ?? 0)), "SLIDES are not ordered by section");
  const animated = (slidesBlock.match(/\banim:\s*true\b/g) ?? []).length;
  check(animated > 0, "no slide has `anim: true`: every deck needs at least one step-through animation");

  check(/^export default function \w+\(/m.test(src), "no `export default function` deck component");
  const topLevel = src.split("\n").filter((l) => /^\S/.test(l) && /\b(window|document|localStorage)\./.test(l));
  check(topLevel.length === 0, `browser globals at module top level break \`npm run build\` (SSR): ${topLevel.join(" | ")}`);

  if (fails.length) {
    console.error(`✗ ${file}`);
    for (const f of fails) console.error(`  - ${f}`);
    return 1;
  }
  console.log(`✓ ${file}: ${slideS.length} slides, ${sections.length} sections, ${animated} animated`);
  return 0;
}

try {
  process.exitCode = main(process.argv.slice(2));
} catch (err: unknown) {
  console.error(`error: ${err instanceof Error ? err.message : String(err)}`);
  process.exitCode = 1;
}
