# Go modules

## Detect

`go.mod`. Each `go.mod` is its own target, even under a shared `go.work`: run the commands inside each module directory. If there is a committed `vendor/` directory, it must be kept in sync (see Verify).

## Audit

```bash
govulncheck ./...
```

* Tool missing: `go run golang.org/x/vuln/cmd/govulncheck@latest ./...` leaves `go.mod` untouched.
* Text mode exits non-zero when it finds vulnerabilities. **`-json` always exits 0 on a completed scan**, so parse the output if you use it.
* The output has **no severity**. Open `https://api.osv.dev/v1/vulns/<GO-id>`, take the GHSA id from `aliases`, and look that up (SKILL.md, Section 2).
* govulncheck separates vulnerabilities your code **calls** from those only present in imported packages or required modules. Fix the called ones first. The rest are still in scope if their severity is. Use `-show verbose` to list them.
* The code must compile, or the scan fails.
* `go mod why -m <module>` and `go mod graph` show which parents bring a module in.

## Direct fix

```bash
go get <module>@v<secure-version>
go mod tidy
```

A new major version (v2 and above) has a **different module path**, such as `example.com/mod/v2`. Get the new path and update every import. The old one stays vulnerable until nothing imports it.

## Transitive fix

Use the same commands. Go picks the highest version that any module requires, so requiring the secure version yourself is enough. It is recorded in `go.mod` with an `// indirect` comment, and no override is needed.

* If `go mod tidy` removes the requirement, nothing in the build needs that module. Audit again before doing more.
* Use `replace` only for a fork with a backported fix, and propose it instead of applying it. It applies only in the main module, so it does not protect users of a library.

## Standard library findings

A finding in `stdlib` or the `go` command is fixed by a newer Go release, not by `go get <module>`. Raise the `go` or `toolchain` line in `go.mod` to the patched release, and match it in CI and Docker images. A patch release within the same minor version is fine. For a new minor version, ask first.

## Verify

`go mod verify`, `go build ./...`, `go vet ./...`, `go test ./...`, then `govulncheck ./...`. If the project vendors its dependencies, run `go mod vendor` before building.

## Gotchas

* Avoid `go get -u ./...`: it upgrades every dependency.
* `go get` can also raise the `go` line in `go.mod`. Check the diff for it.
* Scans depend on build tags and `GOOS`. If the project uses them, pass the same `-tags`.
