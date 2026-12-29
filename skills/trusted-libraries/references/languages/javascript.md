---
language: JavaScript / TypeScript
registry: npm
verified: 2026-12-29
---

# JavaScript / TypeScript

Contents: [Project facts](#project-facts) · [Standard library first](#standard-library-first) · [Catalog](#catalog) · [Contested choices](#contested-choices) · [Commands](#commands) · [Known traps](#known-traps)

## Project facts

- **Package manager**, from the lockfile: `package-lock.json` npm, `pnpm-lock.yaml` pnpm, `yarn.lock` yarn, `bun.lock` bun. The `packageManager` field in `package.json` confirms it.
- **Runtime version**: `engines.node`, `.nvmrc`, `.node-version`, the CI config or the Dockerfile base image. If they disagree, use the lowest. If an existing project declares none, assume the oldest Node.js line still supported.
- **Where the code runs**: `node:*` modules do not exist in browsers. Code shared with a browser needs Web APIs (`fetch`, `crypto.randomUUID`, `structuredClone`, `Intl`) or a library from the catalog.
- **Module system**: `"type": "module"` or not. Several catalog packages are ESM-only; see [Known traps](#known-traps).

## Standard library first

"Stable since" is the first Node.js version where the feature is stable. Below that version, use the package instead.

| Need | Built-in | Stable since | Use the package when |
| --- | --- | --- | --- |
| HTTP requests | `fetch`, `AbortSignal.timeout()` | 21 (works from 18) | You need interceptors, retries, upload progress, connection pools or proxies: see [HTTP client](#http-client) |
| Load `.env` | `node --env-file=.env`, `process.loadEnvFile()` | 22.21 / 24.10 (works from 20.12) | You need variable expansion, several merged files with override rules, or an older Node: `dotenv` |
| UUID v4 | `crypto.randomUUID()` | 14.17 | Never needed for v4 |
| UUID v7 (sortable keys) | `crypto.randomUUIDv7()` | 24.16 / 26.1 | Older Node, or you need v5 or parsing: `uuid` |
| Random token | `crypto.randomBytes(32).toString('base64url')` | all | You need a custom alphabet or short public IDs: `nanoid` |
| Hash, HMAC, constant-time compare | `node:crypto` (`createHash`, `createHmac`, `timingSafeEqual`) | all | Passwords: `argon2` |
| Terminal colours | `util.styleText()` | 22.13 | You need chained styles or colour-level detection: `chalk` |
| Parse CLI flags | `util.parseArgs()` | 20 | You need subcommands, generated help or validation: see [CLI framework](#cli-framework) |
| Match files | `fs.promises.glob()` | 22.17 / 24 | You need ignore files or advanced patterns: `glob` |
| Copy, remove, create directories | `fs.cp`, `fs.rm({ recursive: true })`, `fs.mkdir({ recursive: true })` | 22.3 for `cp`, all for the rest | You need moves across devices or JSON read and write helpers: `fs-extra` |
| Run TypeScript | `node file.ts` (type stripping) | 24.12 (works unflagged from 22.18) | Code uses `enum`, parameter properties, decorators or `tsconfig` path aliases: `tsx` |
| Restart on change | `node --watch` | 22 | |
| Tests | `node:test` + `node:assert` | 20 | You need module mocking, coverage gates, DOM, JSX or a bundler pipeline: see [Test runner](#test-runner) |
| Dates and time zones | `Temporal` | 26 | Older Node or a browser without it: see [Dates](#dates) |
| Format dates, numbers, currency | `Intl.*` | all | |
| Deep clone, group, unique | `structuredClone`, `Object.groupBy` (21), `Set`, `toSorted` (20) | see left | You need `debounce`, deep merge, deep equality and similar: `es-toolkit` |
| Embedded SQLite | `node:sqlite` | not yet (release candidate) | Production use today: ask, no catalog entry |

A built-in in the "works from" range is still marked experimental there. Use it for scripts and local development. For production, prefer the package until the stable version.

## Catalog

| Need | Use | Notes |
| --- | --- | --- |
| Runtime validation | `zod` / `valibot` | Contested: [Validation](#validation) |
| HTTP client beyond `fetch` | `undici` / `axios` | Contested: [HTTP client](#http-client) |
| Dates before `Temporal` | `date-fns` / `dayjs` / `luxon` | Contested: [Dates](#dates) |
| Logging | `pino` / `winston` | Contested: [Logging](#logging). `console` is enough for scripts |
| JWT | `jose` / `jsonwebtoken` | Contested: [JWT](#jwt) |
| CLI framework | `commander` / `yargs` | Contested: [CLI framework](#cli-framework) |
| Test runner | `vitest` / `jest` | Contested: [Test runner](#test-runner) |
| ORM or query builder | `drizzle-orm` / `prisma` | Contested: [Database layer](#database-layer) |
| PostgreSQL driver | `pg` | Use it directly when plain SQL is enough. Always pass parameters, never build SQL from strings. Types: `@types/pg` |
| Redis client | `ioredis` | Its maintainers now do best-effort maintenance and point new projects to `redis`. Mention that if the need includes Redis 8 features such as search, JSON or vector sets |
| Utility functions | `es-toolkit` | Use instead of `lodash`. `es-toolkit/compat` matches lodash behaviour for migrations |
| Environment files | `dotenv` | Only where `--env-file` does not fit |
| UUID | `uuid` | Only for v5, v7 on older Node, or parsing |
| Short or custom-alphabet IDs | `nanoid` | For URLs and public IDs, not for secrets with a shortened length |
| Password hashing | `argon2` | Prefer over `crypto.argon2()`, which gives raw bytes with no encoding, verification or default parameters. Native module with an install script |
| Phone numbers | `awesome-phonenumber` | Parse on input, store E.164 |
| Security headers | `helmet` | For Express and Connect-style apps. Other frameworks have their own plugin, such as `@fastify/helmet`: use that one |
| CORS | `cors` | Same rule as `helmet`. Set explicit origins; a wildcard with credentials does not work |
| Email | `nodemailer` | SMTP. With an email API provider, use the provider's SDK |
| Images | `sharp` | Native module, prebuilt for common platforms |
| CSV parsing | `csv-parse` | Use the stream API for large files. Do not split on commas |
| Version comparison | `semver` | Never compare versions as strings |
| File globs | `glob` | Only where `fs.glob` does not fit |
| File-system helpers | `fs-extra` | Only where `node:fs` does not fit |
| Reactive streams | `rxjs` | For combining several event sources over time. For one stream, use async iterators or `EventEmitter`. Required by Angular and NestJS |
| Terminal colours | `chalk` | Only where `util.styleText` does not fit |
| Type checking | `typescript` | Dev dependency. See the TypeScript 7 entry in [Known traps](#known-traps) |
| Run TypeScript directly | `tsx` | Dev dependency. Only where type stripping does not fit |
| Linting | `eslint` | Dev dependency. Flat config (`eslint.config.js`). TypeScript rules need `typescript-eslint` |
| Formatting | `prettier` | Dev dependency. Let it own formatting and keep style rules out of ESLint |

## Contested choices

Ask the user, unless SKILL.md says the answer is settled.

### Validation

| Option | Choose it when | Cost |
| --- | --- | --- |
| `zod` | Server code, or you want the widest support in other tools (forms, OpenAPI, AI SDKs, ORMs) | Larger in a browser bundle |
| `valibot` | Schemas ship to the browser or an edge function and size matters | Fewer integrations; pipe-style API |

### HTTP client

Only after ruling out `fetch`.

| Option | Choose it when | Cost |
| --- | --- | --- |
| `undici` | Node.js only, and you need pools, proxies, HTTP/2 or request mocking. It is the engine behind Node's `fetch` | No browser support |
| `axios` | You need interceptors, progress events, or one client for browser and server | More dependencies than `fetch` |

### Dates

Only if `Temporal` is not available.

| Option | Choose it when | Cost |
| --- | --- | --- |
| `date-fns` | You want plain functions over `Date`, and to ship only what you import | Time zones need `@date-fns/tz` |
| `dayjs` | You are replacing `moment`, or need the smallest API | Time zones, UTC and durations are plugins |
| `luxon` | Time zones, intervals and durations are central | Larger; one class does most of the work |

### Logging

| Option | Choose it when | Cost |
| --- | --- | --- |
| `pino` | Services that write JSON to stdout, or high log volume. Fastify includes it | Readable local output needs `pino-pretty` |
| `winston` | The application itself must route logs to several destinations or formats | Slower; more configuration |

### JWT

| Option | Choose it when | Cost |
| --- | --- | --- |
| `jose` | Edge, browser or several runtimes, or you need JWKS, key rotation or encryption (JWE). Has no dependencies | Async API |
| `jsonwebtoken` | Node.js only, with simple sign and verify | No JWKS or JWE; types come from `@types/jsonwebtoken` |

With either one, pass the allowed algorithms explicitly when verifying.

### CLI framework

Only if `util.parseArgs` is not enough.

| Option | Choose it when | Cost |
| --- | --- | --- |
| `commander` | Typical subcommands and options. Has no dependencies | Less built-in validation |
| `yargs` | You need rich validation, shell completion or config-file input | More dependencies |

### Test runner

Only if `node:test` is not enough.

| Option | Choose it when | Cost |
| --- | --- | --- |
| `vitest` | ESM, TypeScript, or a project already on Vite | Needs a recent Node.js |
| `jest` | React Native, or an existing suite and plugins built on Jest | ESM and TypeScript need extra setup |

### Database layer

| Option | Choose it when | Cost |
| --- | --- | --- |
| `drizzle-orm` | You want to stay close to SQL, with a small runtime or edge deployment. Add `drizzle-kit` for migrations | Still `0.x`, so minor versions may break |
| `prisma` | You want a schema-first workflow with generated types and managed migrations | Heavier toolchain. Prisma 8 is generally available for PostgreSQL only; see [Known traps](#known-traps) |

For a few queries, `pg` alone may be enough. Say so.

## Commands

| Action | npm | pnpm |
| --- | --- | --- |
| Add | `npm install <pkg>@<version>` | `pnpm add <pkg>@<version>` |
| Add as dev dependency | `npm install -D <pkg>@<version>` | `pnpm add -D <pkg>@<version>` |
| Reproducible install | `npm ci` | `pnpm install --frozen-lockfile` |
| List outdated | `npm outdated` | `pnpm outdated` |
| Audit | `npm audit` | `pnpm audit` |

Keep the project's range style: `save-exact` in `.npmrc` means exact versions; otherwise the default `^` is fine, because the lockfile pins the real version.

**Resolve a version by hand** if the script cannot run: `npm view <pkg> time --json` lists every version with its date. Pick the newest one with no prerelease label that is 7 or more days old, then check it with `npm view <pkg>@<version> engines peerDependencies deprecated`.

**Make the 7-day wait permanent.** The script checks only the packages you name, while these settings also cover transitive dependencies. Offer the setting; do not add it unasked.

| Tool | Setting |
| --- | --- |
| npm 11.10+ | `.npmrc`: `min-release-age=7` (days) |
| pnpm | `pnpm-workspace.yaml`: `minimumReleaseAge: 10080` (minutes) |
| yarn | `.yarnrc.yml`: `npmMinimalAgeGate: "7d"` |
| bun | `bunfig.toml`, under `[install]`: `minimumReleaseAge = 604800` (seconds) |

## Known traps

- **TypeScript 7 and tools that use the compiler API.** As of the verified date, `typescript-eslint` accepts `typescript` only below 6.1, and `ts-jest` only below 7. In a project that uses them, resolve with `--below 6.1.0`. Check the current range with `npm view typescript-eslint peerDependencies.typescript`, because this will change.
- **Prisma 7 to 8 is a rewrite, not an upgrade.** The version 8 CLI does not read `schema.prisma` and has no `generate`, `migrate dev` or `db push`. MySQL, MariaDB, SQLite and MongoDB support is still in early access, which the version policy excludes, so use Prisma 7 for them. In a Prisma 7 project, stay on it with `--below 8.0.0` and run `npx prisma@7`, never plain `npx prisma`.
- **`argon2` 0.45 crashes on Node 20.** It declares support for it, but 0.45.3 fails with a segmentation fault on Linux x64 when hashing; 0.44.0 works. On Node 20 use `--below 0.45.0`. Node 22 and later are fine.
- **ESM-only packages.** `uuid`, `nanoid`, `chalk` and `jose` have no CommonJS build in current majors. `require()` of them works from Node 20.19 and 22.12. On an older CommonJS project, use the newest major that still supports it.
- **Types.** `cors`, `jsonwebtoken`, `pg`, `semver`, `nodemailer`, `fs-extra` and `yargs` need their `@types/*` package in TypeScript, unless the resolved version ships its own. Use the closest major version.
- **Do not add** `moment` (its maintainers advise against it for new projects), `request` (deprecated), `node-fetch` (use `fetch`), `lodash` (use `es-toolkit`) or `bcrypt` for a new system (use `argon2`). Where they are already installed, follow the "Already installed" rule.
