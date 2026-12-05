// Walks every slide of the deck open in the browser, jumps every animation to its
// last step, and reports content that does not fit the 1280×720 stage, or code and
// panels that clip their content horizontally. Run it on the deck page
// (http://localhost:3000/cp-slides/slides/NN-slug) in both themes:
//   - Chrome DevTools MCP: evaluate_script with sourcePath = this file (format "script")
//   - or paste it into the browser console
// Resolves to { slides, problems: [] }. An empty `problems` list means everything fits.
(async () => {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const key = (k) => window.dispatchEvent(new KeyboardEvent("keydown", { key: k }));
  const name = (el) => `${el.tagName.toLowerCase()}.${String(el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className).trim().split(/\s+/).slice(0, 3).join(".")}`;
  const audit = (where) => {
    const found = [];
    const main = document.querySelector(".stage main");
    const m = main.getBoundingClientRect();
    let worst = 0;
    main.querySelectorAll("*").forEach((el) => {
      const r = el.getBoundingClientRect();
      if (r.width && r.height) worst = Math.max(worst, r.bottom - m.bottom, r.right - m.right);
    });
    if (worst > 2) found.push(`${where}: content overflows the stage by ${Math.round(worst)}px (scaled) — shrink or split the slide`);
    main.querySelectorAll(".panel, .note, .code-line").forEach((el) => {
      if (el.scrollWidth > el.clientWidth + 2) found.push(`${where}: ${name(el)} clips ${el.scrollWidth - el.clientWidth}px horizontally${el.classList.contains("code-line") ? ` ("${el.textContent.trim().slice(0, 40)}…") — shorten the line or its comment` : ""}`);
    });
    return found;
  };
  key("Home");
  await sleep(300);
  const counter = [...document.querySelectorAll(".stage .mono.muted")].map((e) => e.textContent).find((t) => /^\d+ \/ \d+$/.test(t.trim()));
  const total = counter ? Number(counter.split("/")[1]) : 0;
  const problems = [];
  for (let i = 0; i < total; i++) {
    const code = document.querySelector(".stage > div:last-child .mono.ink");
    const where = `slide ${i + 1}${code ? ` (${code.textContent})` : " (title)"}`;
    problems.push(...audit(where));
    const end = document.querySelector('button[aria-label="Jump to the last step"]');
    if (end) {
      end.click();
      await sleep(450);
      problems.push(...audit(`${where}, last step`));
    }
    key("ArrowRight");
    await sleep(350);
  }
  key("Home");
  return { slides: total, theme: document.querySelector(".deck").classList.contains("dark") ? "dark" : "light", problems: [...new Set(problems)] };
})();
