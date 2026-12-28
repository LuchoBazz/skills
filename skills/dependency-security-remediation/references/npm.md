# npm

## Detect

`package-lock.json` or `npm-shrinkwrap.json`. A `package.json` with no lockfile and no other manager's traces (`packageManager`, `pnpm-workspace.yaml`, `.yarnrc.yml`) is also npm. For workspaces, run everything from the root that holds the lockfile.

## Audit

```bash
npm audit --json
```

* With no lockfile, create one first: `npm install --package-lock-only`. Tell the user, and ask before leaving it in the repo.
* In the JSON, `isDirect` marks direct packages. A direct package whose `via` contains only package **names** is not vulnerable itself: it is listed because of a child. Fix the child.
* `fixAvailable.isSemVerMajor: true` means the suggested fix is a major bump.
* `npm ls <package>` shows which parents bring it in.

## Direct fix

If the audit offers fixes inside the declared ranges, preview the automated fix. Skip it when the vulnerable packages are pinned exactly or need a new major, because it has nothing to change:

```bash
npm audit fix --dry-run
```

If the preview changes only vulnerable packages, run `npm audit fix`. If it changes more, or a package needs a version outside its range, install that package explicitly:

```bash
npm install <package-name>@<secure-version>
```

Add `--save-dev` for dev dependencies, `--save-exact` if the project pins exact versions, and `-w <workspace>` inside a workspace.

## Transitive fix

1. `npm audit fix` or `npm update <package>` if the parent's range allows it.
2. Upgrade the parent: `npm install <parent>@<version>`.
3. Use `overrides` in the **root** `package.json` (npm ignores it in workspace members):

   ```json
   "overrides": {
     "vulnerable-package-name": "^<secure-version>"
   }
   ```

   If different parents need different majors, scope it so the others are untouched:

   ```json
   "overrides": {
     "parent-package": { "vulnerable-package-name": "^<secure-version>" }
   }
   ```

   Run `npm install` to regenerate `package-lock.json`, then `npm ls <package>` to confirm.

## Verify

`npm ci`, then the project's own scripts (`npm run build` or `npx tsc --noEmit`, `npm test`), then `npm audit`.

## Gotchas

* `fixAvailable` suggests the **newest** fix, which can be several majors ahead and may have dropped CommonJS (`require`). List the versions with `npm view <package> versions` and look for a lower secure one.
* Check the version you picked with `npm view <package>@<version> deprecated`. No output means it is fine.
* `npm install` can reformat `package.json`. Restore the original formatting so the diff shows only version changes.
* Do not use `npm audit fix --force`. It installs whatever clears the audit, including several majors at once or an old downgrade.
* If a package is both direct and overridden, npm fails with `EOVERRIDE` unless both specs match. Upgrade the direct dependency instead.
* If an override seems to have no effect, the old lockfile entry is being kept. Run `npm update <package>` before considering a full lockfile rebuild, which moves unrelated packages.
