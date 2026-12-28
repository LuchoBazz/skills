# Bundler / RubyGems

## Detect

`Gemfile` with `Gemfile.lock`, or `gems.rb` with `gems.locked`. A gem library has a `.gemspec`, and its runtime dependencies are declared there.

## Audit

```bash
bundle-audit check --update
```

* `--update` refreshes the **advisory database**, not your gems. bundler-audit only reports and never fixes.
* Add `--format json` for machine-readable output. Each result has `gem.version`, `advisory.criticality` and `advisory.patched_versions`.
* Tool missing: install it outside the project, `GEM_HOME=<tmp>/gems gem install bundler-audit`, then run it with the same `GEM_HOME` and `<tmp>/gems/bin` on `PATH`. Do not add it to the `Gemfile`.
* No lockfile: run `bundle lock` first.
* `criticality` is often empty ("Unknown"). Look up the advisory's `ghsa` id, adding the `GHSA-` prefix that the JSON leaves out (SKILL.md, Section 2).
* It exits 1 when it finds vulnerabilities.
* It also flags insecure gem sources (`http://`, `git://`). Report them, and switch to `https://` where the host supports it.
* A gem is direct if it is under `DEPENDENCIES` in the lockfile. The `specs` section shows which gem requires which.

## Direct fix

```bash
bundle update --conservative <gem>
```

If the `Gemfile` requirement blocks the secure version, change it first and keep its style (`~>` or exact).

`patched_versions` often lists one range per release line, such as `~> 2.2.8, >= 2.2.8.1`. Stay on the current line if it has a patch.

## Transitive fix

1. The same command works for gems that are not in the `Gemfile`: `bundle update --conservative <gem>`. `--conservative` keeps shared dependencies where they are.
2. If a parent's requirement blocks it, upgrade the parent the same way.
3. If you need a guaranteed minimum, add the gem to the `Gemfile` with a comment:

   ```ruby
   # Security: GHSA-xxxx-xxxx-xxxx. Transitive via <parent>; remove once <parent> requires it.
   gem "<gem>", ">= <secure-version>"
   ```

Bundler has **no override that ignores a parent's requirement**. If the parent forbids the secure version, the parent has to move.

## Verify

`bundle install`, the test suite (`bundle exec rspec`, `bundle exec rake test` or `bin/rails test`), then `bundle-audit check`. For Rails, also boot the app: `bundle exec rails runner 'puts :ok'`.

## Gotchas

* `bundle update` with no gem name updates everything. Always name the gem.
* Rails gems are released together. Update `rails`, not only `actionpack` or `activerecord`.
* Bundler takes the **newest** version the ranges allow, not the lowest secure one. If that jumps too far, tighten the requirement.
* Keep the `BUNDLED WITH`, `PLATFORMS` and `RUBY VERSION` lines as they were, unless the fix needs them to change.
