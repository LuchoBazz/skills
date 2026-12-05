/**
 * TODO(topic): <Topic title>
 * Interactive lecture slides for a university competitive programming course.
 *
 * Built from skills/cp-slides-maker/assets/deck-template.tsx. Everything above the
 * "EXAMPLE SLIDES" banner is the shared deck chassis copied verbatim from
 * src/pages/slides/07-dynamic-programming.tsx: keep it as is. Everything below
 * the banner is placeholder content: replace it with the slides for your topic.
 *
 * Stack: React + Tailwind core utilities, plus one small theme stylesheet
 * (CSS variables) so light and dark mode share every component.
 *
 * Keys:  ← →  slides    ↓ ↑  step the animation    Space  play/pause    T  theme
 *
 * Colour language used on every slide:
 *   highlighter yellow = what is executing / being written right now
 *   blue               = on the call stack, or a value being read
 *   green              = cached or correct
 *   red                = repeated work, overflow, or a failing verdict
 */
import React, { useState, useEffect, useMemo, useRef, useCallback, createContext, useContext } from "react";
import { ChevronLeft, ChevronRight, Sun, Moon, Play, Pause, RotateCcw, SkipForward, Maximize2, ExternalLink } from "lucide-react";

/* ============================================================================
   TypeScript types (chassis). Add topic-specific step types next to their slide.
   ========================================================================== */
type SpeedKey = "slow" | "normal" | "fast";
type TokenKind = "com" | "str" | "num" | "kw" | "type" | "fn" | "id" | "plain" | "pre";

interface Token { v: string; k: TokenKind; }
interface Section { id: number; name: string; short: string; minutes: number; }
interface StepHandle { next: () => void; prev: () => void; toggle: () => void; }
interface StepperApi {
  i: number; total: number; playing: boolean;
  speed: SpeedKey; setSpeed: (s: SpeedKey) => void;
  atEnd: boolean; next: () => void; prev: () => void;
  reset: () => void; end: () => void; seek: (v: number) => void; toggle: () => void;
}
interface TreeNode { id: number; n: number; parent: number | null; depth: number; children: number[]; }
interface LayoutResult { pos: Record<number, { x: number; y: number }>; leaves: number; depth: number; }
interface TreeNodeState { visible: boolean; cls: string; val?: number; edge?: string; faded?: boolean; fadeTo?: number; }
interface CodeBlockProps {
  lines: string[]; active?: number; ctx?: number[]; bad?: number[];
  strike?: number[]; size?: number; title?: string;
  className?: string; style?: React.CSSProperties;
}
interface StatProps { label: string; value: string | number; tone?: string; size?: number; }
interface LegendProps { items: [string, string][]; }
interface SlideProps { title: string; lede?: string; children: React.ReactNode; }
interface ArrayArc { from: number; to: number; kind?: string; label?: string; }
interface ArraySVGProps {
  values: string[]; cls?: (i: number) => string; arcs?: ArrayArc[];
  cw?: number; ch?: number; gap?: number; top?: number;
  onCell?: (i: number) => void; maxWidth?: number;
}
interface TreeSVGProps {
  nodes: TreeNode[]; layout: LayoutResult;
  stateOf: (id: number) => TreeNodeState;
  height?: number; onHoverN?: (n: number | null) => void;
  dx?: number; dy?: number; nw?: number; nh?: number; label?: (nd: TreeNode) => string;
}
interface TitleSlideProps { jumpSection: (sid: number) => void; }
interface GridArc { fr: number; fc: number; tr: number; tc: number; kind?: string; label?: string; }
interface GridSVGProps {
  rows: string[][]; cls?: (r: number, c: number) => string; arcs?: GridArc[];
  rowLabels?: string[]; rowCls?: (r: number) => string;
  cw?: number; ch?: number; gap?: number; rgap?: number; lw?: number;
  onCell?: (r: number, c: number) => void; maxWidth?: number;
}

const STAGE_W = 1280;
const STAGE_H = 720;

/* ============================================================================
   Theme stylesheet
   ========================================================================== */
const CSS = `
@import url('https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:ital,wght@0,400;0,700;1,400&family=JetBrains+Mono:wght@400;500;700&display=swap');

.deck{
  --surround:#D8DEE5;--paper:#EBEEF2;--sheet:#F9FAFC;--sheet2:#E2E7EE;--ink:#172033;--muted:#566077;--faint:#848DA0;--rule:#CAD1DB;--grid:rgba(23,32,51,.045);
  --accent:#2E4FD1;--accent-soft:rgba(46,79,209,.10);--accent-ink:#FFFFFF;
  --hl:rgba(245,203,66,.50);--hl-solid:#F1C232;--hl-ink:#2A2100;
  --good:#11805A;--good-soft:rgba(17,128,90,.12);--bad:#C0392F;--bad-soft:rgba(192,57,47,.10);
  --c-kw:#2E4FD1;--c-type:#0C7373;--c-fn:#172033;--c-num:#AD4C12;--c-str:#11805A;--c-com:#7A8497;--c-pre:#7747B0;
  font-family:"Atkinson Hyperlegible","Segoe UI",system-ui,-apple-system,sans-serif;
  color:var(--ink);background:var(--surround);-webkit-font-smoothing:antialiased;
}
.deck.dark{
  --surround:#0F141C;--paper:#161C28;--sheet:#1D2433;--sheet2:#262F41;--ink:#E3E8F0;--muted:#9AA5B9;--faint:#6F7B91;--rule:#313B4F;--grid:rgba(227,232,240,.03);
  --accent:#90A6FF;--accent-soft:rgba(144,166,255,.14);--accent-ink:#10172A;
  --hl:rgba(234,193,80,.22);--hl-solid:#E6BE52;--hl-ink:#1C1500;
  --good:#55C795;--good-soft:rgba(85,199,149,.14);--bad:#F27D71;--bad-soft:rgba(242,125,113,.13);
  --c-kw:#9DB1FF;--c-type:#66CDC8;--c-fn:#E3E8F0;--c-num:#F3A870;--c-str:#8AD9AB;--c-com:#77849B;--c-pre:#C8AAF3;
}
.deck *{box-sizing:border-box}
:where(.deck h1,.deck h2,.deck h3,.deck p,.deck pre,.deck ol,.deck ul){margin:0}
.deck .mono{font-family:"JetBrains Mono",ui-monospace,"SF Mono",Menlo,Consolas,monospace;font-variant-ligatures:none}
.stage{background-color:var(--paper);background-image:linear-gradient(var(--grid) 1px,transparent 1px),linear-gradient(90deg,var(--grid) 1px,transparent 1px);background-size:32px 32px;border:1px solid var(--rule);position:relative}
.panel{background:var(--sheet);border:1px solid var(--rule);border-radius:10px}
.ink{color:var(--ink)}.muted{color:var(--muted)}.faint{color:var(--faint)}.acc{color:var(--accent)}.good{color:var(--good)}.bad{color:var(--bad)}
.rule-b{border-bottom:1px solid var(--rule)}.rule-t{border-top:1px solid var(--rule)}
.deck button,.deck input{font-family:inherit}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:6px;height:34px;padding:0 12px;border:1px solid var(--rule);background:var(--sheet);color:var(--ink);border-radius:6px;font-size:14px;cursor:pointer;transition:border-color .15s,background-color .15s,color .15s;white-space:nowrap}
.btn:hover{border-color:var(--accent)}
.btn.on{background:var(--accent);border-color:var(--accent);color:var(--accent-ink);font-weight:700}
.btn.icon{width:34px;padding:0}
.btn:disabled{opacity:.4;cursor:default}
.btn:disabled:hover{border-color:var(--rule)}
.seg{display:inline-flex;border:1px solid var(--rule);border-radius:6px;overflow:hidden;background:var(--sheet);flex-shrink:0}
.seg button{height:32px;padding:0 11px;font-size:13.5px;color:var(--muted);background:transparent;border:0;border-right:1px solid var(--rule);cursor:pointer;white-space:nowrap}
.seg button:last-child{border-right:0}
.seg button:hover{color:var(--ink)}
.seg button.on{background:var(--accent-soft);color:var(--accent);font-weight:700}
.deck button:focus-visible,.deck input:focus-visible,.deck a:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.deck input[type=range]{accent-color:var(--accent);cursor:pointer}
.field{height:34px;border:1px solid var(--rule);background:var(--sheet);color:var(--ink);border-radius:6px;padding:0 10px;font-size:14px}
.kbd{display:inline-block;min-width:20px;text-align:center;font-size:12px;line-height:18px;border:1px solid var(--rule);border-bottom-width:2px;border-radius:4px;padding:0 5px;background:var(--sheet);color:var(--ink);font-family:"JetBrains Mono",ui-monospace,monospace}
.note{background:var(--sheet);border:1px solid var(--rule);border-left:4px solid var(--hl-solid);border-radius:4px 10px 10px 4px;padding:10px 14px;font-size:16px;line-height:1.45;min-height:72px}
.rail-track{display:block;height:4px;border-radius:2px;background:var(--rule);overflow:hidden}
.rail-fill{display:block;height:100%;background:var(--accent);transition:width .35s ease}
.rail-wrap{position:relative;display:block}
.rail-dot{position:absolute;top:50%;width:9px;height:9px;border-radius:50%;transform:translate(-50%,-50%);background:var(--paper);border:2px solid var(--faint);pointer-events:none;transition:width .2s,height .2s,background-color .2s,border-color .2s}
.rail-dot.here{width:15px;height:15px;border:3px solid var(--hl-solid);animation:railPulse 1.6s ease-in-out infinite}
.rail-dot.here.played{background:var(--hl-solid);animation:none}
@keyframes railPulse{0%,100%{box-shadow:0 0 0 0 var(--hl)}50%{box-shadow:0 0 0 6px var(--hl)}}
.agenda-row{display:flex;align-items:center;gap:14px;width:100%;padding:15px 4px;border:0;border-bottom:1px solid var(--rule);background:transparent;color:var(--ink);cursor:pointer;text-align:left}
.agenda-row:hover .ag-name{color:var(--accent)}
.link{color:var(--accent);text-decoration:none;border-bottom:1px solid var(--accent-soft)}
.link:hover{border-bottom-color:var(--accent)}
.code-line{display:flex;white-space:pre;position:relative;transition:background-color .2s}
.code-line .ln{width:2.9em;flex-shrink:0;text-align:right;padding-right:1.1em;color:var(--faint);user-select:none}
.code-line.is-active{background:var(--hl)}
.code-line.is-active::before{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:var(--hl-solid)}
.code-line.is-active .ln{color:var(--ink);font-weight:700}
.code-line.is-ctx{background:var(--accent-soft)}
.code-line.is-bad{background:var(--bad-soft)}
.code-line.is-bad::before{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:var(--bad)}
.code-line.is-strike .lc{text-decoration:line-through;opacity:.45}
.tk-kw{color:var(--c-kw);font-weight:500}.tk-type{color:var(--c-type)}.tk-fn{color:var(--c-fn);font-weight:700}
.tk-num{color:var(--c-num)}.tk-str{color:var(--c-str)}.tk-com{color:var(--c-com);font-style:italic}.tk-pre{color:var(--c-pre)}
.tk-id,.tk-plain{color:var(--ink)}
.tn{transition:opacity .35s}
.tn rect{fill:var(--sheet);stroke:var(--rule);stroke-width:1.5;transition:fill .25s,stroke .25s,stroke-width .25s}
.tn text{fill:var(--ink);font-size:13px;font-family:"JetBrains Mono",ui-monospace,monospace;transition:fill .25s}
.tn.active rect{fill:var(--hl-solid);stroke:var(--ink);stroke-width:2}
.tn.active text{fill:var(--hl-ink);font-weight:700}
.tn.waiting rect{fill:var(--sheet);stroke:var(--accent);stroke-width:2.5}
.tn.waiting text{fill:var(--accent);font-weight:700}
.tn.done rect,.tn.base rect{fill:var(--sheet2);stroke:var(--faint)}
.tn.hit rect{fill:var(--good-soft);stroke:var(--good);stroke-width:2;stroke-dasharray:4 3}
.tn.hit text{fill:var(--good);font-weight:700}
.tn.dup rect{fill:var(--bad-soft);stroke:var(--bad);stroke-width:2.5}
.tn.dup text{fill:var(--bad);font-weight:700}
.tn.now rect{stroke-width:3}
.tn text.val{fill:var(--muted);font-size:11px;font-weight:400;paint-order:stroke;stroke:var(--sheet);stroke-width:4px;stroke-linejoin:round}
.te{stroke:var(--rule);stroke-width:1.5;transition:opacity .35s,stroke .25s}
.te.live{stroke:var(--accent);stroke-width:2.4}
.dag-e{fill:none;stroke:var(--accent);stroke-width:1.8;opacity:.75}
.ac rect{fill:var(--sheet);stroke:var(--rule);stroke-width:1.5;transition:fill .25s,stroke .25s}
.ac text{font-family:"JetBrains Mono",ui-monospace,monospace}
.ac text.v{fill:var(--ink);font-size:15px}
.ac text.i{fill:var(--faint);font-size:11px}
.ac.filled rect{fill:var(--sheet2)}
.ac.cur rect{fill:var(--hl-solid);stroke:var(--hl-solid)}
.ac.cur text.v{fill:var(--hl-ink);font-weight:700}
.ac.read rect{fill:var(--accent-soft);stroke:var(--accent);stroke-width:2}
.ac.read text.v{fill:var(--accent);font-weight:700}
.ac.good rect{fill:var(--good-soft);stroke:var(--good);stroke-width:2}
.ac.good text.v{fill:var(--good);font-weight:700}
.ac.bad rect{fill:var(--bad-soft);stroke:var(--bad);stroke-width:2}
.ac.bad text.v{fill:var(--bad);font-weight:700}
.ac.empty text.v{fill:var(--faint)}
.ac.dim{opacity:.38}
.arc{fill:none;stroke-width:2}
.arc.acc{stroke:var(--accent)}.arc.good{stroke:var(--good)}.arc.mut{stroke:var(--faint)}.arc.bad{stroke:var(--bad)}
.arclbl{font-size:12px;font-family:"JetBrains Mono",ui-monospace,monospace;paint-order:stroke;stroke:var(--sheet);stroke-width:4px;stroke-linejoin:round}
.arclbl.acc{fill:var(--accent)}.arclbl.good{fill:var(--good)}.arclbl.mut{fill:var(--faint)}.arclbl.bad{fill:var(--bad)}
.mk-acc{fill:var(--accent)}.mk-good{fill:var(--good)}.mk-mut{fill:var(--faint)}.mk-bad{fill:var(--bad)}
.frame{display:flex;justify-content:space-between;align-items:center;gap:10px;height:38px;padding:0 12px;border:1.5px solid var(--rule);border-radius:6px;background:var(--sheet);transition:background-color .2s,border-color .2s}
.frame.run{background:var(--hl);border-color:var(--hl-solid)}
.frame.wait{border-color:var(--accent)}
.frame.ret{background:var(--good-soft);border-color:var(--good)}
.frame.main{background:var(--sheet2)}
.bar{fill:var(--rule);cursor:pointer;transition:fill .2s}
.bar.over{fill:var(--bad);opacity:.5}
.bar.sel{fill:var(--hl-solid);opacity:1}
.gridline{stroke:var(--rule);stroke-width:1;stroke-dasharray:2 4}
.axis{fill:var(--faint);font-size:11px;font-family:"JetBrains Mono",ui-monospace,monospace}
.axis.on{fill:var(--accent);font-weight:700}
.thr{stroke:var(--bad);stroke-width:1.5;stroke-dasharray:6 4}
.thr-l{fill:var(--bad);font-size:12px}
.verdict{display:inline-flex;align-items:center;min-height:36px;padding:4px 14px;border-radius:6px;font-weight:700;font-size:16px}
.verdict.good{background:var(--good-soft);color:var(--good)}
.verdict.bad{background:var(--bad-soft);color:var(--bad)}
.coinseg{display:flex;align-items:center;justify-content:center;border-radius:5px;font-family:"JetBrains Mono",ui-monospace,monospace;font-size:15px;font-weight:700;min-width:24px}
.coinseg.acc{background:var(--accent-soft);color:var(--accent);border:1.5px solid var(--accent)}
.coinseg.good{background:var(--good-soft);color:var(--good);border:1.5px solid var(--good)}
.dot{width:12px;height:12px;border-radius:3px;background:var(--sheet2);transition:background-color .2s}
.dot.on{background:var(--accent)}
.dot.root{background:var(--hl-solid)}
.unfold{padding:0 10px;border-radius:4px;transition:background-color .2s}
.unfold.now{background:var(--hl)}
.unfold.error{color:var(--bad)}
.unfold.done{color:var(--good);font-weight:700}
.chip{display:inline-flex;align-items:center;justify-content:center;min-width:40px;height:30px;padding:0 12px;border-radius:15px;border:1.5px solid var(--rule);background:var(--sheet);font-size:14px;transition:background-color .2s,border-color .2s,opacity .2s}
.chip.cur{background:var(--hl);border-color:var(--hl-solid);font-weight:700}
.chip.skip{opacity:.5;text-decoration:line-through}
.gauge{display:block;height:18px;border-radius:4px;background:var(--sheet2);overflow:hidden}
.gauge span{display:block;height:100%;transition:width .4s ease,background-color .3s}
.freq-row{display:flex;align-items:center;gap:10px;width:100%;height:36px;padding:0 10px;border:1.5px solid transparent;border-radius:6px;background:transparent;color:var(--ink);cursor:pointer;font-size:14.5px}
.freq-row:hover{border-color:var(--rule)}
.freq-row.on{border-color:var(--bad);background:var(--bad-soft)}
.freq-bar{flex:1;height:10px;background:var(--sheet2);border-radius:5px;overflow:hidden}
.freq-bar span{display:block;height:100%;background:var(--faint);transition:width .3s}
.freq-bar span.rep{background:var(--bad)}
.sample{background:var(--sheet2);border-radius:6px;padding:10px 12px;font-size:15px;line-height:1.5;margin-top:4px;white-space:pre}
.tbl-row{display:grid;grid-template-columns:128px 1fr 1fr;gap:16px;padding:8px 2px;border-bottom:1px solid var(--rule);font-size:14.5px;line-height:1.4}
.mantra{font-size:30px;line-height:1.3;font-weight:700;letter-spacing:-.01em}
.mantra span{background:linear-gradient(transparent 60%,var(--hl) 60%);padding:0 2px}
.swatch{display:inline-block;width:14px;height:14px;border-radius:3px;vertical-align:-2px}
.slide-enter{animation:deckFade .22s ease-out}
@keyframes deckFade{from{opacity:0}to{opacity:1}}
@media (prefers-reduced-motion:reduce){.deck *,.deck *::before,.deck *::after{transition:none!important;animation:none!important}}
`;

/* ============================================================================
   Course structure
   TODO(topic): one entry per teaching block, in lecture order. `short` labels
   the top rail; minutes size the rail segments and add up to the class length.
   ========================================================================== */
const SECTIONS: Section[] = [
  { id: 1, name: "The problem and the naive approach", short: "Problem", minutes: 20 },
  { id: 2, name: "The technique, step by step", short: "Technique", minutes: 30 },
  { id: 3, name: "Summary and practice", short: "Summary", minutes: 10 },
];

/* ============================================================================
   Small helpers
   ========================================================================== */
const SUP: Record<string, string> = { 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹", "-": "⁻" };
const sup = (s: string | number): string => String(s).split("").map((ch) => SUP[ch] || ch).join("");
const minus = (s: string | number): string => String(s).replace(/-/g, "−");

function useReducedMotion(): boolean {
  const [reduced, setReduced] = useState(false);
  useEffect(() => {
    try {
      setReduced(window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    } catch (e) {
      setReduced(false);
    }
  }, []);
  return reduced;
}

/* ============================================================================
   C++ syntax highlighting
   ========================================================================== */
const KEYWORDS = new Set(["int", "long", "void", "return", "if", "else", "for", "while", "const", "auto", "using", "namespace", "bool", "char", "unsigned", "sizeof", "true", "false", "static", "struct", "break", "continue"]);
const LIBNAMES = new Set(["vector", "map", "string", "std", "size_t", "INT_MAX", "cin", "cout"]);

function tokenize(line: string): Token[] {
  if (/^\s*#/.test(line)) return [{ v: line, k: "pre" }];
  const out: Token[] = [];
  const re = /(\/\/.*)|("(?:[^"\\]|\\.)*")|('(?:[^'\\]|\\.)*')|(\b0x[0-9a-fA-F]+\b|\b\d+(?:\.\d+)?(?:e\d+)?\b)|([A-Za-z_]\w*)|(\s+)|(.)/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(line)) !== null) {
    if (m[1]) out.push({ v: m[1], k: "com" });
    else if (m[2] || m[3]) out.push({ v: m[0], k: "str" });
    else if (m[4]) out.push({ v: m[4], k: "num" });
    else if (m[5]) {
      const w = m[5];
      const rest = line.slice(re.lastIndex);
      if (KEYWORDS.has(w)) out.push({ v: w, k: "kw" });
      else if (LIBNAMES.has(w)) out.push({ v: w, k: "type" });
      else if (/^\s*\(/.test(rest)) out.push({ v: w, k: "fn" });
      else out.push({ v: w, k: "id" });
    } else out.push({ v: m[0], k: "plain" });
  }
  return out;
}

function CodeBlock({ lines, active = -1, ctx = [], bad = [], strike = [], size = 14, title, className = "", style }: CodeBlockProps) {
  return (
    <div className={`panel overflow-hidden ${className}`} style={style}>
      {title ? (
        <div className="flex items-center px-4 rule-b" style={{ height: 32 }}>
          <span className="mono faint" style={{ fontSize: 12 }}>{title}</span>
        </div>
      ) : null}
      <div className="mono py-2" style={{ fontSize: size, lineHeight: 1.62 }}>
        {lines.map((ln, i) => {
          const c = ["code-line"];
          if (i === active) c.push("is-active");
          else if (bad.includes(i)) c.push("is-bad");
          else if (ctx.includes(i)) c.push("is-ctx");
          if (strike.includes(i)) c.push("is-strike");
          return (
            <div key={i} className={c.join(" ")}>
              <span className="ln">{i + 1}</span>
              <span className="lc">
                {ln.length === 0 ? " " : tokenize(ln).map((t, j) => (
                  <span key={j} className={`tk-${t.k}`}>{t.v}</span>
                ))}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

/* ============================================================================
   Stepper: shared playback engine for every synced animation
   ========================================================================== */
const StepCtx = createContext<React.MutableRefObject<StepHandle | null> | null>(null);
// Tells the deck that the current slide's animation has been started (drives the rail marker).
const PlayedCtx = createContext<(() => void) | null>(null);
const SPEEDS: Record<SpeedKey, number> = { slow: 1400, normal: 800, fast: 330 };

function useStepper(total: number, resetKey: string | number): StepperApi {
  const [i, setI] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState<SpeedKey>("normal");
  const last = Math.max(total - 1, 0);
  const safeI = Math.min(i, last);

  useEffect(() => {
    setI(0);
    setPlaying(false);
  }, [resetKey]);

  useEffect(() => {
    if (!playing) return undefined;
    if (safeI >= last) {
      setPlaying(false);
      return undefined;
    }
    const t = setTimeout(() => setI((x) => Math.min(x + 1, last)), SPEEDS[speed]);
    return () => clearTimeout(t);
  }, [playing, safeI, last, speed]);

  const api: StepperApi = {
    i: safeI,
    total,
    playing,
    speed,
    setSpeed,
    atEnd: safeI >= last,
    next: () => { setPlaying(false); setI((x) => Math.min(x + 1, last)); },
    prev: () => { setPlaying(false); setI((x) => Math.max(Math.min(x, last) - 1, 0)); },
    reset: () => { setPlaying(false); setI(0); },
    end: () => { setPlaying(false); setI(last); },
    seek: (v: number) => { setPlaying(false); setI(v); },
    toggle: () => {
      if (safeI >= last) { setI(0); setPlaying(true); } else setPlaying((p) => !p);
    },
  };

  const onPlayed = useContext(PlayedCtx);
  useEffect(() => {
    if ((safeI > 0 || playing) && onPlayed) onPlayed();
  }, [safeI, playing, onPlayed]);

  const reg = useContext(StepCtx);
  const apiRef = useRef(api);
  apiRef.current = api;
  useEffect(() => {
    if (!reg) return undefined;
    const handle: StepHandle = {
      next: () => apiRef.current.next(),
      prev: () => apiRef.current.prev(),
      toggle: () => apiRef.current.toggle(),
    };
    reg.current = handle;
    return () => {
      if (reg.current === handle) reg.current = null;
    };
  }, [reg]);

  return api;
}

function Seg<T extends string | number | boolean>({ options, value, onChange, label }: {
  options: Array<T | { value: T; label: string }>;
  value: T;
  onChange: (v: T) => void;
  label?: string;
}) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map((o) => {
        const v = typeof o === "object" && o !== null && "value" in o ? (o as { value: T; label: string }).value : o as T;
        const l = typeof o === "object" && o !== null && "label" in o ? (o as { value: T; label: string }).label : String(o);
        const on = v === value;
        return (
          <button key={String(v)} type="button" className={on ? "on" : ""} aria-pressed={on} onClick={() => onChange(v)}>
            {l}
          </button>
        );
      })}
    </div>
  );
}

function StepControls({ st }: { st: StepperApi }) {
  const label = st.playing ? "Pause" : st.atEnd ? "Replay" : "Play";
  return (
    <div className="flex items-center gap-2">
      <button type="button" className="btn icon" onClick={st.reset} aria-label="Back to the first step" title="Back to the first step">
        <RotateCcw size={16} />
      </button>
      <button type="button" className="btn icon" onClick={st.prev} disabled={st.i === 0} aria-label="Previous step" title="Previous step (↑)">
        <ChevronLeft size={18} />
      </button>
      <button type="button" className="btn on" onClick={st.toggle} style={{ width: 106 }}>
        {st.playing ? <Pause size={16} /> : <Play size={16} />}
        {label}
      </button>
      <button type="button" className="btn icon" onClick={st.next} disabled={st.atEnd} aria-label="Next step" title="Next step (↓)">
        <ChevronRight size={18} />
      </button>
      <button type="button" className="btn icon" onClick={st.end} aria-label="Jump to the last step" title="Jump to the last step">
        <SkipForward size={16} />
      </button>
      <input
        type="range"
        min={0}
        max={Math.max(st.total - 1, 0)}
        value={st.i}
        onChange={(e) => st.seek(Number(e.target.value))}
        className="flex-1 mx-2"
        aria-label="Animation step"
      />
      <span className="mono muted" style={{ fontSize: 13, minWidth: 72, textAlign: "right" }}>
        {st.i + 1} / {st.total}
      </span>
      <Seg
        options={[{ value: "slow" as SpeedKey, label: "Slow" }, { value: "normal" as SpeedKey, label: "Normal" }, { value: "fast" as SpeedKey, label: "Fast" }]}
        value={st.speed}
        onChange={st.setSpeed}
        label="Playback speed"
      />
    </div>
  );
}

function Note({ children }: { children: React.ReactNode }) {
  return <div className="note" aria-live="polite">{children}</div>;
}

function Stat({ label, value, tone = "", size = 26 }: StatProps) {
  return (
    <div>
      <div className="muted" style={{ fontSize: 13.5 }}>{label}</div>
      <div className={`mono ${tone}`} style={{ fontSize: size, fontWeight: 700, lineHeight: 1.25 }}>{value}</div>
    </div>
  );
}

function Legend({ items }: LegendProps) {
  return (
    <div className="flex flex-wrap gap-4 muted" style={{ fontSize: 13 }}>
      {items.map(([cls, text]) => (
        <span key={cls + text} className="flex items-center gap-2">
          <svg width="28" height="16" aria-hidden="true">
            <g className={`tn ${cls}`}>
              <rect x="1.5" y="1.5" width="25" height="13" rx="6.5" />
            </g>
          </svg>
          {text}
        </span>
      ))}
    </div>
  );
}

function Slide({ title, lede, children }: SlideProps) {
  return (
    <div className="h-full flex flex-col">
      <header style={{ marginBottom: 18 }}>
        <h2 style={{ fontSize: 31, lineHeight: 1.15, fontWeight: 700, letterSpacing: "-0.012em" }}>{title}</h2>
        {lede ? <p className="muted" style={{ fontSize: 17.5, lineHeight: 1.45, marginTop: 6, maxWidth: 860 }}>{lede}</p> : null}
      </header>
      <div className="flex-1 min-h-0">{children}</div>
    </div>
  );
}

/* ============================================================================
   Array visual (dp tables, memo arrays) with dependency arcs
   ========================================================================== */
function ArraySVG({ values, cls = () => "", arcs = [], cw = 52, ch = 44, gap = 6, top = 64, onCell, maxWidth }: ArraySVGProps) {
  const uid = useMemo(() => "m" + Math.random().toString(36).slice(2, 9), []);
  const n = values.length;
  const W = n * cw + Math.max(n - 1, 0) * gap + 4;
  const H = top + ch + 22;
  const cx = (i: number) => 2 + i * (cw + gap) + cw / 2;
  const byTo: Record<number, number> = {};
  arcs.forEach((a) => { byTo[a.to] = (byTo[a.to] || 0) + 1; });
  const seen: Record<number, number> = {};
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" style={{ display: "block", maxWidth: maxWidth || W * 1.25, margin: "0 auto" }} role="img" aria-label="Array">
      <defs>
        {["acc", "good", "mut", "bad"].map((k) => (
          <marker key={k} id={`${uid}-${k}`} viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
            <path d="M0,0 L10,5 L0,10 z" className={`mk-${k}`} />
          </marker>
        ))}
      </defs>
      {arcs.map((a, k) => {
        const kind = a.kind || "acc";
        const m = byTo[a.to];
        seen[a.to] = (seen[a.to] || 0) + 1;
        const j = seen[a.to] - 1;
        const off = (j - (m - 1) / 2) * Math.min(12, cw / (m + 1));
        const x1 = cx(a.from);
        const x2 = cx(a.to) + off;
        const base = top - 3;
        const h = Math.max(8, Math.min(top - 18, 12 + Math.abs(x2 - x1) * 0.22));
        const mx = (x1 + x2) / 2;
        return (
          <g key={`arc${k}`}>
            <path d={`M ${x1} ${base} Q ${mx} ${base - 2 * h} ${x2} ${base}`} className={`arc ${kind}`} markerEnd={`url(#${uid}-${kind})`} />
            {a.label ? (
              <text className={`arclbl ${kind}`} x={mx} y={base - h - 5} textAnchor="middle">{a.label}</text>
            ) : null}
          </g>
        );
      })}
      {values.map((v, i) => (
        <g key={i} className={`ac ${cls(i)}`} onClick={onCell ? () => onCell(i) : undefined} style={{ cursor: onCell ? "pointer" : "default" }}>
          <rect x={cx(i) - cw / 2} y={top} width={cw} height={ch} rx="5" />
          <text className="v" x={cx(i)} y={top + ch / 2 + 5} textAnchor="middle">{v}</text>
          <text className="i" x={cx(i)} y={top + ch + 15} textAnchor="middle">{i}</text>
        </g>
      ))}
    </svg>
  );
}

/* ============================================================================
   Tree visual (recursion trees, search trees): layout + rendering.
   Your simulation builds TreeNode[] and a stateOf(id) -> { visible, cls, val, edge }.
   ========================================================================== */
function layoutTree(nodes: TreeNode[]): LayoutResult {
  let leaf = 0;
  const pos: Record<number, { x: number; y: number }> = {};
  const dfs = (id: number) => {
    const nd = nodes[id];
    if (nd.children.length === 0) {
      pos[id] = { x: leaf, y: nd.depth };
      leaf += 1;
      return;
    }
    nd.children.forEach(dfs);
    const xs = nd.children.map((c) => pos[c].x);
    pos[id] = { x: (Math.min(...xs) + Math.max(...xs)) / 2, y: nd.depth };
  };
  if (nodes.length) dfs(0);
  return { pos, leaves: leaf, depth: nodes.length ? Math.max(...nodes.map((d) => d.depth)) : 0 };
}

function stackPath(nodes: TreeNode[], active: number | null): number[] {
  const p: number[] = [];
  let v: number | null = active;
  while (v !== null && v !== undefined) {
    p.push(v);
    v = nodes[v].parent;
  }
  return p.reverse();
}

function TreeSVG({ nodes, layout, stateOf, height = 320, onHoverN, dx = 58, dy = 58, nw = 44, nh = 26, label = (nd) => `f(${nd.n})` }: TreeSVGProps) {
  const { pos, leaves, depth } = layout;
  const W = Math.max(leaves, 1) * dx;
  const H = (depth + 1) * dy;
  const X = (id: number) => pos[id].x * dx + dx / 2;
  const Y = (id: number) => pos[id].y * dy + dy / 2 - 3;
  const states = nodes.map((nd) => stateOf(nd.id));
  const op = (s: TreeNodeState) => (s.visible ? (s.faded ? (s.fadeTo !== undefined ? s.fadeTo : 0.22) : 1) : 0);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" height={height} preserveAspectRatio="xMidYMid meet" role="img" aria-label="Recursion tree">
      {nodes.map((nd) =>
        nd.parent === null ? null : (
          <line
            key={`e${nd.id}`}
            className={`te ${states[nd.id].edge || ""}`}
            x1={X(nd.parent)}
            y1={Y(nd.parent) + nh / 2}
            x2={X(nd.id)}
            y2={Y(nd.id) - nh / 2}
            style={{ opacity: op(states[nd.id]) }}
          />
        )
      )}
      {nodes.map((nd) => {
        const s = states[nd.id];
        return (
          <g
            key={`n${nd.id}`}
            className={`tn ${s.cls || ""}`}
            style={{ opacity: op(s), cursor: onHoverN ? "pointer" : "default" }}
            onMouseEnter={onHoverN ? () => onHoverN(nd.n) : undefined}
            onMouseLeave={onHoverN ? () => onHoverN(null) : undefined}
          >
            <rect x={X(nd.id) - nw / 2} y={Y(nd.id) - nh / 2} width={nw} height={nh} rx={nh / 2} />
            <text x={X(nd.id)} y={Y(nd.id) + 4.5} textAnchor="middle">{label(nd)}</text>
            {s.val !== undefined && s.visible ? (
              <text className="val" x={X(nd.id)} y={Y(nd.id) + nh / 2 + 12} textAnchor="middle">{`= ${s.val}`}</text>
            ) : null}
          </g>
        );
      })}
    </svg>
  );
}

/* ============================================================================
   2D table visual (grids, 2D dp) with dependency arrows
   ========================================================================== */
function GridSVG({ rows, cls = () => "", arcs = [], rowLabels = [], rowCls = () => "", cw = 40, ch = 30, gap = 5, rgap = 14, lw = 0, onCell, maxWidth }: GridSVGProps) {
  const uid = useMemo(() => "g" + Math.random().toString(36).slice(2, 9), []);
  const R = rows.length;
  const C = R ? rows[0].length : 0;
  const TH = 18;
  const W = lw + C * cw + Math.max(C - 1, 0) * gap + 4;
  const H = TH + R * ch + Math.max(R - 1, 0) * rgap + 2;
  const cx = (c: number) => lw + 2 + c * (cw + gap) + cw / 2;
  const top = (r: number) => TH + r * (ch + rgap);
  const byTo: Record<string, number> = {};
  arcs.forEach((a) => { const k = `${a.tr},${a.tc}`; byTo[k] = (byTo[k] || 0) + 1; });
  const seen: Record<string, number> = {};
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" style={{ display: "block", maxWidth: maxWidth || W, margin: "0 auto" }} role="img" aria-label="DP table">
      <defs>
        {["acc", "good", "mut", "bad"].map((k) => (
          <marker key={k} id={`${uid}-${k}`} viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
            <path d="M0,0 L10,5 L0,10 z" className={`mk-${k}`} />
          </marker>
        ))}
      </defs>
      {lw ? <text className="axis" x={lw - 8} y={12} textAnchor="end">j</text> : null}
      {Array.from({ length: C }, (_, c) => (
        <text key={`h${c}`} className="axis" x={cx(c)} y={12} textAnchor="middle">{c}</text>
      ))}
      {rowLabels.map((l, r) => (
        <text key={`l${r}`} className={`axis ${rowCls(r)}`} x={lw - 8} y={top(r) + ch / 2 + 4} textAnchor="end">{l}</text>
      ))}
      {rows.map((row, r) => row.map((v, c) => (
        <g key={`${r}-${c}`} className={`ac ${cls(r, c)}`} onClick={onCell ? () => onCell(r, c) : undefined} style={{ cursor: onCell ? "pointer" : "default" }}>
          <rect x={cx(c) - cw / 2} y={top(r)} width={cw} height={ch} rx="5" />
          <text className="v" x={cx(c)} y={top(r) + ch / 2 + 5} textAnchor="middle">{v}</text>
        </g>
      )))}
      {arcs.map((a, k) => {
        const kind = a.kind || "acc";
        const key = `${a.tr},${a.tc}`;
        const m = byTo[key];
        seen[key] = (seen[key] || 0) + 1;
        const off = (seen[key] - 1 - (m - 1) / 2) * Math.min(12, cw / (m + 1));
        const x1 = cx(a.fc);
        const y1 = top(a.fr) + ch + 1;
        const x2 = cx(a.tc) + off;
        const y2 = top(a.tr) - 1;
        return (
          <g key={`arc${k}`}>
            <path d={`M ${x1} ${y1} L ${x2} ${y2}`} className={`arc ${kind}`} markerEnd={`url(#${uid}-${kind})`} />
            {a.label ? (
              <text className={`arclbl ${kind}`} x={(x1 + x2) / 2} y={(y1 + y2) / 2 + 4} textAnchor="middle">{a.label}</text>
            ) : null}
          </g>
        );
      })}
    </svg>
  );
}

/* ############################################################################
   EXAMPLE SLIDES: placeholder content (prefix sums), one per slide archetype.
   Replace every slide below with your topic. Keep the patterns:
   - each slide is a function component wrapped in <Slide title lede>
   - the banner comment above each slide carries its code ("1.1 ...")
   - data (code lines, presets, problem lists) lives in consts above the slide
   - animated slides: build*Steps() simulation -> useStepper -> CodeBlock active
     line + Note caption + visual + StepControls, and `anim: true` in SLIDES
   ######################################################################### */

/* ============================================================================
   Slide 0: title
   ========================================================================== */
const TITLE_A = [3, 1, 4, 1, 5, 9, 2, 6];
const TITLE_P = TITLE_A.reduce<number[]>((acc, v) => [...acc, acc[acc.length - 1] + v], [0]);

function TitleSlide({ jumpSection }: TitleSlideProps) {
  const reduced = useReducedMotion();
  const [k, setK] = useState(1);
  useEffect(() => {
    if (reduced) {
      setK(TITLE_P.length);
      return undefined;
    }
    const t = setInterval(() => setK((v) => (v >= TITLE_P.length + 2 ? 1 : v + 1)), 800);
    return () => clearInterval(t);
  }, [reduced]);
  const cur = k < TITLE_P.length ? k : -1;
  const values = TITLE_P.map((v, i) => (i <= k ? String(v) : ""));
  const cls = (i: number) => (i === cur ? "cur" : cur >= 1 && i === cur - 1 ? "read" : i < k ? "filled" : "empty");
  const arcs: ArrayArc[] = cur >= 1 ? [{ from: cur - 1, to: cur, kind: "acc", label: `+${TITLE_A[cur - 1]}` }] : [];
  return (
    <div className="h-full grid" style={{ gridTemplateColumns: "1.5fr 1fr", gap: 64 }}>
      <div className="flex flex-col justify-center">
        <h1 style={{ fontSize: 78, lineHeight: 1.0, fontWeight: 700, letterSpacing: "-0.025em" }}>
          Prefix
          <br />
          sums
        </h1>
        <p className="muted" style={{ fontSize: 21, lineHeight: 1.45, marginTop: 22, maxWidth: 620 }}>
          From an O(n) loop per query to O(1) per query, with one pass of precomputation.
        </p>
        <div className="panel mt-8 px-5 pt-3 pb-3" style={{ maxWidth: 720 }}>
          <ArraySVG values={values} cls={cls} arcs={arcs} cw={48} ch={42} top={58} />
          <div className="mono mt-2" style={{ fontSize: 18 }}>p[i + 1] = p[i] + a[i]</div>
        </div>
      </div>
      <div className="flex flex-col justify-center">
        <div className="flex items-baseline justify-between rule-b pb-3">
          <span style={{ fontSize: 20, fontWeight: 700 }}>Today's session</span>
          <span className="muted" style={{ fontSize: 15 }}>{SECTIONS.reduce((a, sec) => a + sec.minutes, 0)} minutes</span>
        </div>
        {SECTIONS.map((sec) => (
          <button key={sec.id} type="button" className="agenda-row" onClick={() => jumpSection(sec.id)}>
            <span className="mono acc" style={{ fontSize: 15, width: 22 }}>{sec.id}</span>
            <span className="ag-name" style={{ fontSize: 18, flex: 1 }}>{sec.name}</span>
            <span className="muted" style={{ fontSize: 15 }}>{sec.minutes} min</span>
          </button>
        ))}
      </div>
    </div>
  );
}

/* ============================================================================
   1.1 The problem: concept slide (definitions left, interactive visual right)
   ========================================================================== */
const CONCEPT_A = [3, 1, 4, 1, 5, 9, 2, 6];
const CONCEPT_QUERIES: [number, number][] = [[0, 3], [2, 5], [1, 7]];

function ConceptSlide() {
  const [q, setQ] = useState(1);
  const [l, r] = CONCEPT_QUERIES[q];
  const sum = CONCEPT_A.slice(l, r + 1).reduce((a, b) => a + b, 0);
  return (
    <Slide title="Range sum queries" lede="Answer many questions of the form: what is a[l] + … + a[r]?">
      <div className="grid h-full" style={{ gridTemplateColumns: "0.85fr 1.15fr", gap: 32 }}>
        <div className="flex flex-col gap-6 justify-center">
          <div>
            <div style={{ fontWeight: 700, fontSize: 21 }}>The query</div>
            <p className="muted mt-2" style={{ fontSize: 17, lineHeight: 1.55 }}>
              Given l and r, return the sum of a[l..r]. The array never changes between queries.
            </p>
          </div>
          <div>
            <div style={{ fontWeight: 700, fontSize: 21 }}>The naive answer</div>
            <p className="muted mt-2" style={{ fontSize: 17, lineHeight: 1.55 }}>
              Loop from l to r. That costs r − l + 1 reads per query, up to n.
            </p>
          </div>
          <p className="mantra"><span>Precompute once, answer every query in O(1).</span></p>
        </div>
        <div className="panel p-5 flex flex-col gap-4">
          <div className="flex items-center justify-between">
            <span style={{ fontWeight: 700, fontSize: 17 }}>a = {"{"}{CONCEPT_A.join(", ")}{"}"}</span>
            <Seg options={CONCEPT_QUERIES.map((x, k) => ({ value: k, label: `[${x[0]}, ${x[1]}]` }))} value={q} onChange={setQ} label="Query" />
          </div>
          <div className="flex-1 min-h-0 flex items-center">
            <ArraySVG values={CONCEPT_A.map(String)} cls={(i) => (i >= l && i <= r ? "read" : "dim")} top={20} />
          </div>
          <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 12 }}>
            <Stat label="Sum" value={sum} tone="acc" />
            <Stat label="Reads, naive" value={r - l + 1} />
          </div>
          <Note>{`sum(${l}, ${r}) reads ${r - l + 1} cells. With q queries this is O(n · q) in the worst case.`}</Note>
        </div>
      </div>
    </Slide>
  );
}

/* ============================================================================
   1.2 Limits: slider + stats + verdict (the "find the cliff" archetype)
   ========================================================================== */
function LimitsSlide() {
  const [e, setE] = useState(5);
  const RATE = 5e8;
  const n = Math.pow(10, e);
  const naive = n * n;
  const fast = 2 * n;
  const tle = naive / RATE > 1;
  return (
    <Slide title="When O(n · q) is too slow" lede={`With n = q = 10${sup(e)}, count the work before you submit.`}>
      <div className="grid h-full" style={{ gridTemplateColumns: "1fr 390px", gap: 24 }}>
        <div className="panel p-5 flex flex-col gap-4">
          <div className="flex items-center gap-3">
            <span className="muted mono">n = q = 10^</span>
            <input type="range" min={2} max={6} value={e} onChange={(ev) => setE(Number(ev.target.value))} className="flex-1" aria-label="Exponent of n" />
            <span className="mono" style={{ width: 36, textAlign: "right", fontWeight: 700 }}>{e}</span>
          </div>
          <div className="grid" style={{ gridTemplateColumns: "1fr 1fr", gap: 16 }}>
            <Stat label="Naive: n · q reads" value={fmtSci(naive)} tone={tle ? "bad" : ""} />
            <Stat label="Prefix sums: n + q" value={fmtSci(fast)} tone="good" />
          </div>
          <p className="muted" style={{ fontSize: 15.5, lineHeight: 1.5 }}>
            Budget roughly 10⁸ to 10⁹ simple operations per second. Typical limits are n, q ≤ 2 · 10⁵.
          </p>
        </div>
        <div className="panel p-5 flex flex-col gap-3">
          <div className="muted" style={{ fontSize: 14 }}>Naive verdict</div>
          <div className={`verdict ${tle ? "bad" : "good"}`}>{tle ? "Time Limit Exceeded" : "Accepted"}</div>
          <div className="muted mt-2" style={{ fontSize: 14 }}>Prefix sums verdict</div>
          <div className="verdict good">Accepted</div>
        </div>
      </div>
    </Slide>
  );
}

function fmtSci(x: number): string {
  if (x < 1e4) return String(x);
  const e = Math.floor(Math.log10(x));
  return `${(x / Math.pow(10, e)).toFixed(1)} × 10${sup(e)}`;
}

/* ============================================================================
   2.1 Animated code trace: the core archetype (anim: true in SLIDES)
   ========================================================================== */
const PREFIX_CODE = [
  "vector<long long> p(n + 1, 0);",
  "for (int i = 0; i < n; i++)",
  "    p[i + 1] = p[i] + a[i];",
  "",
  "// sum of a[l..r] in O(1)",
  "long long query(int l, int r) {",
  "    return p[r + 1] - p[l];",
  "}",
];
const PREFIX_PRESETS: { label: string; a: number[] }[] = [
  { label: "a = 3 1 4 1 5", a: [3, 1, 4, 1, 5] },
  { label: "a = 2 7 1 8 2 8", a: [2, 7, 1, 8, 2, 8] },
];

interface PrefixStep { line: number; note: string; p: (number | null)[]; i?: number; final?: boolean; }

// The simulation runs once per preset and records a snapshot per visible step.
// Each snapshot holds the code line to highlight, the caption, and the state to draw.
function buildPrefixSteps(a: number[]): PrefixStep[] {
  const steps: PrefixStep[] = [];
  const p: (number | null)[] = Array(a.length + 1).fill(null);
  const snap = (line: number, note: string, extra?: Partial<PrefixStep>) => steps.push({ line, note, p: p.slice(), ...(extra || {}) });
  snap(-1, "Press Play or ↓ to build the prefix array.");
  p[0] = 0;
  snap(0, "p has n + 1 cells. p[0] = 0 is the sum of the empty prefix.");
  for (let i = 0; i < a.length; i++) {
    snap(1, `i = ${i}: extend the prefix by a[${i}] = ${a[i]}.`, { i });
    p[i + 1] = (p[i] as number) + a[i];
    snap(2, `p[${i + 1}] = p[${i}] + a[${i}] = ${p[i]} + ${a[i]} = ${p[i + 1]}.`, { i });
  }
  snap(-1, `Done in one pass. Any range sum is now one subtraction, e.g. sum(1, ${a.length - 1}) = p[${a.length}] − p[1] = ${(p[a.length] as number) - (p[1] as number)}.`, { final: true });
  return steps;
}

function AnimatedCodeSlide() {
  const [k, setK] = useState(0);
  const a = PREFIX_PRESETS[k].a;
  const steps = useMemo(() => buildPrefixSteps(a), [a]);
  const st = useStepper(steps.length, k);
  const s = steps[st.i];
  const pCls = (j: number) => (s.i !== undefined && j === s.i + 1 && s.line === 2 ? "cur" : s.i !== undefined && j === s.i ? "read" : s.p[j] === null ? "empty" : "filled");
  const aCls = (j: number) => (s.i === j ? "read" : "");
  return (
    <Slide title="Building the prefix array" lede="One pass, each cell built from the cell before it. Step through it.">
      <div className="flex flex-col h-full gap-4">
        <div className="grid flex-1 min-h-0" style={{ gridTemplateColumns: "520px 1fr", gap: 24 }}>
          <div className="flex flex-col gap-3">
            <CodeBlock title="prefix.cpp" lines={PREFIX_CODE} active={s.line} size={14} />
            <Note>{s.note}</Note>
          </div>
          <div className="panel p-4 flex flex-col gap-3">
            <div className="flex items-center justify-between">
              <span style={{ fontWeight: 700, fontSize: 17 }}>Input and prefix array</span>
              <Seg options={PREFIX_PRESETS.map((x, j) => ({ value: j, label: x.label }))} value={k} onChange={setK} label="Input" />
            </div>
            <div className="muted mono" style={{ fontSize: 13 }}>a</div>
            <ArraySVG values={a.map(String)} cls={aCls} top={8} />
            <div className="muted mono" style={{ fontSize: 13 }}>p</div>
            <ArraySVG
              values={s.p.map((v) => (v === null ? "·" : String(v)))}
              cls={pCls}
              arcs={s.i !== undefined && s.line === 2 ? [{ from: s.i, to: s.i + 1, kind: "acc", label: `+${a[s.i]}` }] : []}
            />
            <Legend items={[["active", "being written"], ["waiting", "being read"], ["done", "filled"]]} />
          </div>
        </div>
        <StepControls st={st} />
      </div>
    </Slide>
  );
}

/* ============================================================================
   2.2 Comparison table archetype
   ========================================================================== */
const COMPARE_ROWS: [string, string, string][] = [
  ["Precomputation", "None.", "One pass, O(n)."],
  ["Per query", "O(r − l + 1), up to O(n).", "O(1): p[r + 1] − p[l]."],
  ["Memory", "The array only.", "One extra array of n + 1 values."],
  ["Updates", "Free.", "Rebuild in O(n). Use a Fenwick tree instead."],
];

function CompareSlide() {
  return (
    <Slide title="Naive loop vs. prefix sums" lede="Same answers. Pay once up front, or pay on every query.">
      <div className="panel p-5 flex flex-col">
        <div className="tbl-row" style={{ fontWeight: 700, paddingTop: 0 }}>
          <span />
          <span>Naive loop</span>
          <span>Prefix sums</span>
        </div>
        {COMPARE_ROWS.map(([x, y, z]) => (
          <div key={x} className="tbl-row">
            <span className="muted">{x}</span>
            <span>{y}</span>
            <span>{z}</span>
          </div>
        ))}
        <p className="mt-4" style={{ fontSize: 15.5, lineHeight: 1.5 }}>
          Rule of thumb: static array and many queries means prefix sums.
        </p>
      </div>
    </Slide>
  );
}

/* ============================================================================
   3.1 Checklist / summary archetype
   ========================================================================== */
const CHECK_STEPS = [
  { q: "Is the array static?", d: "Prefix sums assume no updates between queries.", ex: "a never changes" },
  { q: "Build p with n + 1 cells", d: "p[0] = 0 removes every special case for l = 0.", ex: "p[i + 1] = p[i] + a[i]" },
  { q: "Answer with one subtraction", d: "Mind the off-by-one: the range is inclusive.", ex: "p[r + 1] − p[l]" },
  { q: "Use long long", d: "n · max|a| can overflow a 32-bit int.", ex: "2 · 10⁵ × 10⁹ = 2 · 10¹⁴" },
];

function ChecklistSlide() {
  return (
    <Slide title="The prefix sum checklist" lede="Four questions before you write the code.">
      <div className="panel px-5 py-2">
        {CHECK_STEPS.map((c, i) => (
          <div key={c.q} className="grid rule-b items-center" style={{ gridTemplateColumns: "44px 440px 1fr", gap: 18, padding: "11px 0" }}>
            <span className="mono acc" style={{ fontSize: 24, fontWeight: 700 }}>{i + 1}</span>
            <div>
              <div style={{ fontWeight: 700, fontSize: 18.5 }}>{c.q}</div>
              <div className="muted" style={{ fontSize: 14.5, lineHeight: 1.45, marginTop: 2 }}>{c.d}</div>
            </div>
            <div className="mono" style={{ fontSize: 16, background: "var(--sheet2)", borderRadius: 6, padding: "10px 14px" }}>{c.ex}</div>
          </div>
        ))}
      </div>
    </Slide>
  );
}

/* ============================================================================
   3.2 Practice and next steps (always the last slide)
   ========================================================================== */
const CSES_LIST = [
  { id: 1646, name: "Static Range Sum Queries", why: "Today's problem. Submit the code from 2.1." },
  { id: 1650, name: "Range Xor Queries", why: "Same idea with xor instead of +." },
  { id: 1652, name: "Forest Queries", why: "Your first 2D prefix sum." },
];
const LEETCODE_LIST = [
  { id: 303, name: "Range Sum Query - Immutable", slug: "range-sum-query-immutable" },
  { id: 560, name: "Subarray Sum Equals K", slug: "subarray-sum-equals-k" },
];

function PracticeSlide() {
  return (
    <Slide title="Practice and next steps" lede="Solve these in order. Each one adds exactly one new idea.">
      <div className="grid h-full" style={{ gridTemplateColumns: "1.35fr 1fr", gap: 24 }}>
        <div className="panel p-5 flex flex-col">
          <div className="flex items-baseline justify-between rule-b pb-2">
            <span style={{ fontWeight: 700, fontSize: 18 }}>CSES Problem Set, Range Queries</span>
            <a className="link flex items-center gap-1" href="https://cses.fi/problemset/" target="_blank" rel="noreferrer" style={{ fontSize: 14 }}>cses.fi <ExternalLink size={13} /></a>
          </div>
          {CSES_LIST.map((p, i) => (
            <div key={p.id} className="grid rule-b items-baseline" style={{ gridTemplateColumns: "28px 230px 1fr", gap: 12, padding: "10px 0" }}>
              <span className="mono acc" style={{ fontWeight: 700 }}>{i + 1}</span>
              <a className="link" href={`https://cses.fi/problemset/task/${p.id}`} target="_blank" rel="noreferrer" style={{ fontSize: 16 }}>{p.name}</a>
              <span className="muted" style={{ fontSize: 14.5, lineHeight: 1.4 }}>{p.why}</span>
            </div>
          ))}
        </div>
        <div className="flex flex-col gap-4">
          <div className="panel p-5">
            <div style={{ fontWeight: 700, fontSize: 18 }}>LeetCode warm-ups</div>
            <div className="flex flex-col gap-2 mt-3">
              {LEETCODE_LIST.map((p) => (
                <a key={p.id} className="link" href={`https://leetcode.com/problems/${p.slug}/`} target="_blank" rel="noreferrer" style={{ fontSize: 16, alignSelf: "flex-start" }}>
                  {p.id}. {p.name}
                </a>
              ))}
            </div>
          </div>
          <div className="panel p-5">
            <div style={{ fontWeight: 700, fontSize: 18 }}>Codeforces</div>
            <p className="muted mt-2" style={{ fontSize: 15, lineHeight: 1.5 }}>
              Filter the problemset by a tag at rating 800 to 1300, sort by number solved, and work down the list.
            </p>
            <a className="link flex items-center gap-1 mt-2" href="https://codeforces.com/problemset?tags=implementation,800-1300" target="_blank" rel="noreferrer" style={{ fontSize: 15, width: "fit-content" }}>
              Open the filtered problemset <ExternalLink size={13} />
            </a>
          </div>
          <div className="note">
            Before next class: solve 1646 and 1652. Next lecture: TODO(topic) the next topic.
          </div>
        </div>
      </div>
    </Slide>
  );
}

/* ============================================================================
   Slide registry
   TODO(topic): one row per slide, in order. s = section id (0 = title),
   code = "section.k" shown in the footer, anim = has a step animation.
   ========================================================================== */
type AnySlideProps = { jumpSection?: (sid: number) => void };

// anim: the slide has a step animation (Play / ↓ / Space); the top rail marks it.
const SLIDES: Array<{ s: number; code: string; C: React.ComponentType<AnySlideProps>; anim?: boolean }> = [
  { s: 0, code: "", C: TitleSlide as React.ComponentType<AnySlideProps> },
  { s: 1, code: "1.1", C: ConceptSlide },
  { s: 1, code: "1.2", C: LimitsSlide },
  { s: 2, code: "2.1", C: AnimatedCodeSlide, anim: true },
  { s: 2, code: "2.2", C: CompareSlide },
  { s: 3, code: "3.1", C: ChecklistSlide },
  { s: 3, code: "3.2", C: PracticeSlide },
];

/* ============================================================================
   Deck chrome
   ========================================================================== */
function TopRail({ idx, played, jumpSection }: { idx: number; played: boolean; jumpSection: (sid: number) => void }) {
  return (
    <div className="flex gap-3 px-12 pt-4" style={{ height: 50 }}>
      {SECTIONS.map((sec) => {
        const own = SLIDES.map((x, i) => ({ ...x, i })).filter((x) => x.s === sec.id);
        const first = own[0].i;
        const last = own[own.length - 1].i;
        const done = idx > last ? 1 : idx < first ? 0 : (idx - first + 1) / own.length;
        const here = idx >= first && idx <= last;
        return (
          <button
            key={sec.id}
            type="button"
            onClick={() => jumpSection(sec.id)}
            aria-label={`Section ${sec.id}: ${sec.name}, ${sec.minutes} minutes${here && SLIDES[idx].anim ? ", current slide has an animation" : ""}`}
            style={{ flexGrow: sec.minutes, flexBasis: 0, minWidth: 140, whiteSpace: "nowrap", background: "none", border: 0, padding: 0, cursor: "pointer", textAlign: "left", color: "inherit" }}
          >
            <span className="flex justify-between" style={{ fontSize: 12.5 }}>
              <span className={here ? "ink" : "muted"} style={{ fontWeight: here ? 700 : 400 }}>{sec.id}. {sec.short}</span>
              <span className="faint">{sec.minutes} min</span>
            </span>
            <span className="rail-wrap" style={{ marginTop: 5 }}>
              <span className="rail-track">
                <span className="rail-fill" style={{ width: `${done * 100}%` }} />
              </span>
              {own.filter((x) => x.anim).map((x) => (
                <span
                  key={x.i}
                  className={`rail-dot ${x.i === idx ? "here" : ""} ${x.i === idx && played ? "played" : ""}`}
                  style={{ left: `${((x.i - first + 1) / own.length) * 100}%` }}
                />
              ))}
            </span>
          </button>
        );
      })}
    </div>
  );
}

// TODO(topic): rename to <Topic>Deck.
export default function TopicDeck() {
  const [idx, setIdx] = useState(0);
  const [played, setPlayed] = useState(false);
  useEffect(() => { setPlayed(false); }, [idx]);
  const markPlayed = useCallback(() => setPlayed(true), []);
  const [dark, setDark] = useState(() => {
    try {
      return window.matchMedia("(prefers-color-scheme: dark)").matches;
    } catch (e) {
      return false;
    }
  });
  const [scale, setScale] = useState(1);
  const wrapRef = useRef<HTMLDivElement>(null);
  const rootRef = useRef<HTMLDivElement>(null);
  const stepReg = useRef<StepHandle | null>(null);

  useEffect(() => {
    const el = wrapRef.current;
    if (!el) return undefined;
    const fit = () => {
      const r = el.getBoundingClientRect();
      if (r.width && r.height) setScale(Math.min(r.width / STAGE_W, r.height / STAGE_H));
    };
    fit();
    let ro: ResizeObserver | null = null;
    if (typeof ResizeObserver !== "undefined") {
      ro = new ResizeObserver(fit);
      ro.observe(el);
    }
    window.addEventListener("resize", fit);
    return () => {
      if (ro) ro.disconnect();
      window.removeEventListener("resize", fit);
    };
  }, []);

  const go = useCallback((d: number) => setIdx((i) => Math.max(0, Math.min(SLIDES.length - 1, i + d))), []);
  const jumpSection = useCallback((sid: number) => {
    const i = SLIDES.findIndex((x) => x.s === sid);
    if (i >= 0) setIdx(i);
  }, []);
  const toggleFullscreen = useCallback(() => {
    try {
      if (!document.fullscreenElement) {
        const el = rootRef.current;
        if (el && el.requestFullscreen) {
          el.requestFullscreen().catch(() => {});
        }
      } else if (document.exitFullscreen) {
        document.exitFullscreen().catch(() => {});
      }
    } catch (e) {
      /* fullscreen not allowed in this frame */
    }
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      const tag = e.target && (e.target as HTMLElement).tagName ? (e.target as HTMLElement).tagName : "";
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
      const k = e.key;
      if (k === "ArrowRight" || k === "PageDown") { e.preventDefault(); go(1); }
      else if (k === "ArrowLeft" || k === "PageUp") { e.preventDefault(); go(-1); }
      else if (k === "Home") { e.preventDefault(); setIdx(0); }
      else if (k === "End") { e.preventDefault(); setIdx(SLIDES.length - 1); }
      else if (k === "ArrowDown" && stepReg.current) { e.preventDefault(); stepReg.current.next(); }
      else if (k === "ArrowUp" && stepReg.current) { e.preventDefault(); stepReg.current.prev(); }
      else if (k === " " && stepReg.current) {
        e.preventDefault();
        if (tag === "BUTTON" && (e.target as HTMLElement).blur) (e.target as HTMLElement).blur();
        stepReg.current.toggle();
      } else if (k === "t" || k === "T") setDark((d) => !d);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go]);

  const Cur = SLIDES[idx].C;
  return (
    <div ref={rootRef} className={`deck ${dark ? "dark" : ""}`} style={{ width: "100%", height: "100vh" }}>
      <style>{CSS}</style>
      <div ref={wrapRef} className="w-full h-full flex items-center justify-center overflow-hidden">
        <div className="stage flex flex-col" style={{ width: STAGE_W, height: STAGE_H, transform: `scale(${scale})`, flexShrink: 0 }}>
          <TopRail idx={idx} played={played} jumpSection={jumpSection} />
          <main className="flex-1 min-h-0 px-12" style={{ paddingTop: 20, paddingBottom: 12 }}>
            <div key={idx} className="slide-enter h-full">
              <StepCtx.Provider value={stepReg}>
                <PlayedCtx.Provider value={markPlayed}>
                  <Cur jumpSection={jumpSection} />
                </PlayedCtx.Provider>
              </StepCtx.Provider>
            </div>
          </main>
          <div className="flex items-center justify-between px-12" style={{ height: 50 }}>
            <div className="flex items-center gap-3 muted" style={{ fontSize: 13 }}>
              {SLIDES[idx].code ? <span className="mono ink" style={{ fontWeight: 700 }}>{SLIDES[idx].code}</span> : null}
              <span>
                <span className="kbd">←</span> <span className="kbd">→</span> slides &nbsp; <span className="kbd">↑</span> <span className="kbd">↓</span> steps &nbsp; <span className="kbd">Space</span> play &nbsp; <span className="kbd">T</span> theme
              </span>
            </div>
            <div className="flex items-center gap-2">
              <button type="button" className="btn icon" onClick={() => go(-1)} disabled={idx === 0} aria-label="Previous slide">
                <ChevronLeft size={18} />
              </button>
              <span className="mono muted" style={{ fontSize: 13, minWidth: 60, textAlign: "center" }}>{idx + 1} / {SLIDES.length}</span>
              <button type="button" className="btn icon" onClick={() => go(1)} disabled={idx === SLIDES.length - 1} aria-label="Next slide">
                <ChevronRight size={18} />
              </button>
              <button type="button" className="btn icon" onClick={() => setDark((d) => !d)} aria-label={dark ? "Switch to light mode" : "Switch to dark mode"}>
                {dark ? <Sun size={17} /> : <Moon size={17} />}
              </button>
              <button type="button" className="btn icon" onClick={toggleFullscreen} aria-label="Full screen">
                <Maximize2 size={16} />
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
