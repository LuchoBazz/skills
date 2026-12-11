# TypeScript `.mts` scripts

Reference for the `.mts` stack. Read it after SKILL.md has settled the stack as TypeScript.

## Contents
- [Layout](#layout)
- [Runtime: how scripts run](#runtime-how-scripts-run)
- [tsconfig.json](#tsconfigjson)
- [package.json](#packagejson)
- [Typing rules](#typing-rules)
- [Stdlib APIs to reach for](#stdlib-apis-to-reach-for)
- [Canonical example](#canonical-example)
- [Bootstrap (repo has no scripts yet)](#bootstrap-repo-has-no-scripts-yet)
- [Gotchas](#gotchas)

## Layout

```
scripts/
├── package.json        # one package for all scripts
├── tsconfig.json       # one strict config for all scripts
├── analysis/
│   └── sales.mts       # grouped by purpose
├── etl/
│   └── import.mts
└── utils/
    └── db.mts          # shared code: DB client, config, logging
```

- One `package.json` and one `tsconfig.json` for the whole `scripts/` folder, never one per subfolder.
- Group scripts by purpose (`analysis/`, `etl/`, `ops/`, …). Use an existing folder when one fits, and create a new folder only when none does.
- Shared helpers go in `utils/`. Before writing a DB, HTTP, config or logging helper, check `utils/` first.
- Use `.mts` for every file, including the shared modules. The `.mts` extension makes the file ESM regardless of `package.json`, which is the point of using it.

## Runtime: how scripts run

**Default: native Node type stripping.** Node ≥ 22.18 (and every 24.x LTS) runs `.mts` files directly, so there is no build step and no runtime dependency:

```bash
node etl/import.mts --file data.json
```

Node strips the type annotations and executes what is left. That has consequences:

- **Only erasable syntax works.** Node cannot run TS features that emit JavaScript. `erasableSyntaxOnly: true` in tsconfig makes `tsc` reject them, so you find out at type-check time and not at runtime.

  | Not allowed | Use instead |
  |---|---|
  | `enum Status { A, B }` | `const Status = { A: "A", B: "B" } as const; type Status = typeof Status[keyof typeof Status];` |
  | `namespace Foo {}` | an ES module |
  | `constructor(private x: T)` | declare the field, then assign it in the constructor |
  | `import x = require("y")` | `import x from "y"` |

- **Relative imports carry the `.mts` extension**: `import { querySales } from "../utils/db.mts";`. A bare specifier or a `.mjs` specifier fails at runtime.
- **Type-only imports must say `type`**: `import type { Sale } from "../utils/db.mts";`. Without the keyword Node tries to import a runtime binding that doesn't exist. `verbatimModuleSyntax` enforces this.
- **Node does not type-check.** A script that runs is not a script that type-checks. Always run `tsc --noEmit` as well.

**Already using `tsx` or `ts-node`?** Keep it, and match how the existing `package.json` scripts invoke files. Don't migrate the runner as a side effect of adding a script.

## tsconfig.json

```jsonc
{
  "compilerOptions": {
    "target": "esnext",
    "module": "nodenext",
    "moduleResolution": "nodenext",
    "lib": ["esnext"],
    "types": ["node"],

    // Type safety: none of these are optional for this skill
    "strict": true,
    "noUncheckedIndexedAccess": true,     // arr[i] is T | undefined
    "exactOptionalPropertyTypes": true,   // `x?: T` does not accept explicit undefined
    "noImplicitOverride": true,
    "noFallthroughCasesInSwitch": true,
    "useUnknownInCatchVariables": true,   // included in strict; listed for clarity

    // Native Node type stripping compatibility
    "noEmit": true,
    "allowImportingTsExtensions": true,
    "erasableSyntaxOnly": true,           // TS ≥ 5.8
    "verbatimModuleSyntax": true,

    "skipLibCheck": true
  },
  "include": ["**/*.mts"]
}
```

If the repo's tsconfig is weaker than this, don't silently rewrite it. Make the new script pass under the stricter flags anyway, and tell the user which flags are missing.

## package.json

```json
{
  "name": "<repo>-scripts",
  "private": true,
  "type": "module",
  "engines": { "node": ">=22.18" },
  "scripts": {
    "typecheck": "tsc --noEmit",
    "etl:import": "node etl/import.mts"
  },
  "devDependencies": {
    "@types/node": "^24.0.0",
    "typescript": "^5.9.0"
  }
}
```

- Add one `"<folder>:<name>"` entry per new script, so people discover scripts with `npm run`.
- Use the package manager the lockfile indicates (`package-lock.json` means npm, `pnpm-lock.yaml` pnpm, `bun.lock` bun, `yarn.lock` yarn).
- Add runtime dependencies only when the stdlib can't do the job (for example the official AWS SDK for S3). Install them with the package manager; don't hand-edit versions.

## Typing rules

- **Annotate every function's parameters and return type**, including `Promise<void>` and `never`. Inference is fine for locals.
- **`any` is banned.** That includes `as any`, `: any`, `any[]`, `Record<string, any>`, `// @ts-ignore` and `// @ts-expect-error`. External input (JSON, env vars, CLI args, API responses) enters as `unknown` and is narrowed:
  - Use a type guard (`function isSale(v: unknown): v is Sale`) or an assertion function (`asserts v is Sale`) for small shapes.
  - Use the schema library the repo already depends on (zod, valibot, …) for larger shapes. Don't add one for a two-field object.
- **Model domain data with `interface` or `type`, and mark fields `readonly`** unless the script mutates them. Function parameters that are arrays take `readonly T[]`.
- **Use literal unions instead of strings for known values**: `type Format = "csv" | "json"`. Validate CLI input into that union, not against a bare `string`.
- **Use discriminated unions for outcomes**: `type Result = { ok: true; rows: number } | { ok: false; error: string }`.
- **Use `as const` for constant tables, and `satisfies` to check config literals** without widening: `const DEFAULTS = { batchSize: 500 } as const satisfies Partial<Config>;`.
- **Make `switch` over a union exhaustive** with a `never` check in `default`.
- **Narrow `catch (err: unknown)`** before reading it: `err instanceof Error ? err.message : String(err)`.
- `as` casts are allowed only from `unknown` *after* a runtime check, never to silence an error.

## Stdlib APIs to reach for

| Need | Use |
|---|---|
| CLI args | `parseArgs` from `node:util` (`strict: true`, typed `options`) |
| Files | `node:fs/promises` (`readFile`, `writeFile`, `mkdir({ recursive: true })`) |
| Streaming large files | `node:fs` `createReadStream` + `node:readline`, or `node:stream/promises` `pipeline` |
| Paths relative to the script | `import.meta.dirname`, `node:path` `join` |
| Env files | `node --env-file=.env script.mts` (built into Node ≥ 20.6). No dotenv needed |
| HTTP | global `fetch` |
| Exit status | set `process.exitCode = 1` and return. Use `process.exit` only when you must abort immediately |
| Async entry | top-level `await` (works in `.mts`) |
| CSV output | write it by hand with proper quoting (see the example). Add a library only for parsing messy input CSV |

## Canonical example

`scripts/etl/export-sales.mts`. Typed config at the boundary, reuse of `utils/`, a dry run, data on stdout or in a file, logs on stderr, and an explicit exit code.

```ts
import { writeFile } from "node:fs/promises";
import { parseArgs } from "node:util";
import { querySales, type Sale } from "../utils/db.mts";

interface Options {
  readonly month: string; // YYYY-MM
  readonly out: string | undefined; // undefined -> stdout
  readonly dryRun: boolean;
}

function parseOptions(argv: readonly string[]): Options {
  const { values } = parseArgs({
    args: [...argv],
    strict: true,
    options: {
      month: { type: "string" },
      out: { type: "string" },
      "dry-run": { type: "boolean", default: false },
    },
  });
  const month = values.month ?? previousMonth(new Date());
  if (!/^\d{4}-\d{2}$/.test(month)) throw new Error(`--month must be YYYY-MM, got "${month}"`);
  return { month, out: values.out, dryRun: values["dry-run"] };
}

function previousMonth(now: Date): string {
  const d = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - 1, 1));
  return d.toISOString().slice(0, 7);
}

function csvCell(value: string | number): string {
  const s = String(value);
  return /[",\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s;
}

function toCsv(sales: readonly Sale[]): string {
  const header = ["id", "customer_id", "amount", "sold_at"];
  const rows = sales.map((s) =>
    [s.id, s.customerId, (s.amountCents / 100).toFixed(2), s.soldAt.toISOString()].map(csvCell).join(","),
  );
  return [header.join(","), ...rows].join("\n") + "\n";
}

async function main(argv: readonly string[]): Promise<number> {
  const opts = parseOptions(argv);
  const [year, month] = opts.month.split("-").map(Number) as [number, number]; // shape checked by the regex
  const from = new Date(Date.UTC(year, month - 1, 1));
  const to = new Date(Date.UTC(year, month, 1));

  const sales = await querySales(from, to);
  console.error(`found ${sales.length} sales for ${opts.month}`);

  const csv = toCsv(sales);
  if (opts.dryRun) {
    console.error(`[dry-run] would write ${csv.length} bytes to ${opts.out ?? "stdout"}`);
    return 0;
  }
  if (opts.out) await writeFile(opts.out, csv, "utf8");
  else process.stdout.write(csv);
  return 0;
}

try {
  process.exitCode = await main(process.argv.slice(2));
} catch (err: unknown) {
  console.error(`error: ${err instanceof Error ? err.message : String(err)}`);
  process.exitCode = 1;
}
```

Wiring: add `"etl:export-sales": "node etl/export-sales.mts"` to `package.json`. To verify, run `npx tsc --noEmit`, then `node etl/export-sales.mts --dry-run`.

## Bootstrap (repo has no scripts yet)

Only after the user has chosen `.mts`:

1. Create `scripts/package.json` and `scripts/tsconfig.json` exactly as above.
2. Create the script under a purpose folder (`scripts/<purpose>/<name>.mts`). Create `utils/` only when there is something to share. YAGNI.
3. Run `npm install --save-dev typescript @types/node` inside `scripts/` (or the repo's package manager).
4. Run `npx tsc --noEmit` and the script's `--help` or `--dry-run`.
5. If the repo has a root README, add one line saying where scripts live and how to run them.

## Gotchas

- `Cannot find module '../utils/db'`: the import is missing its `.mts` extension.
- `TS1294: This syntax is not allowed when 'erasableSyntaxOnly' is enabled`: you used an enum, a namespace or a parameter property. See the table above.
- `SyntaxError: The requested module does not provide an export named 'Sale'`: a type was imported without `import type`.
- `ExperimentalWarning: Type Stripping`: harmless on Node 22.x. It is gone on Node ≥ 23.6 / 24.
- Date math: compute month and day boundaries in UTC (`Date.UTC`). Local time makes "last month" depend on the machine's timezone.
