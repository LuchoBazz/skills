# Adding a language

The workflow and policies in `SKILL.md` do not depend on the language. A new language is one new file, one table row, and one entry in a script if its registry is new.

## Steps

1. **Copy the template.** Copy `assets/language-template.md` to `references/languages/<language>.md`. Keep its headings: the workflow and the checker rely on them.

2. **Fill it in, from primary sources.** Use the official documentation, the registry and each project's repository. For every library, check:
   - the exact package name on the registry;
   - the last release, and any deprecation, archive notice or unmaintained advisory;
   - which part of the standard library already covers the need, and from which version.

   Libraries the user asks for go in first. If one of them fails the maintenance check, tell the user instead of listing it silently.

3. **Classify each need.**
   - One entry: use it.
   - Several entries that do the same job: list them as `a` / `b`, mark the row `Contested`, and add a comparison under "Contested choices" with the condition that favours each.
   - Several entries that do different jobs: give each its own row and say when it applies.

4. **Register it.** Add a row to the "Languages" table in `SKILL.md`, and add the language and its package manager to the `description` there. Without that, the skill may not load for it.

5. **Connect the registry**, if `scripts/utils/registry.py` does not support it. Add one entry to `ECOSYSTEMS`, and set `registry` in the new file's header to its key. The policy code reads only that entry, so it does not change. The entry needs:

   | Part | What to write |
   | --- | --- |
   | `fetch` | A function that returns every version as a `Release`. If a release has several files, `published` is the date of the newest one. |
   | `Release.parsed` | `parse_semver(version)` if the registry uses SemVer. Many do not: PyPI has `25.0` and `2.9.0.post0`. Then write a parser that returns `(numbers, is_prerelease)`, with the same count of numbers for every version. |
   | `advisories` | `advisories_osv("<name>")`, if [OSV](https://ossf.github.io/osv-schema/#defined-ecosystems) covers the registry. Otherwise a function that returns `Advisory` objects. |
   | `satisfies` | Leave it out if runtime ranges look like npm's (`>=3.10,<4`, `^20 \|\| >=22`). Otherwise write one, for example for Python's `!=3.0.*` and `~=3.8`. It returns `None` for a range it cannot read. |

   Then compare the script's answer with the registry's website for five packages, including one with an unusual version. If you skip this step, set `registry: none` and explain how to resolve versions by hand.

6. **Check it.**

   ```bash
   cd scripts
   uv run python -m catalog.check_catalog            # structure and links
   uv run python -m catalog.check_catalog --online   # also every package on its registry
   uv run mypy .                                     # if you changed any script
   ```

## Keeping a catalog current

Run `uv run python -m catalog.check_catalog --online` from `scripts/` every few months. It reports packages that are missing, deprecated, unmaintained or without a release in 18 months. Review each report by hand, since a finished library can be quiet and healthy. Then update "Known traps" and the `verified` date.

Do not write current versions in a catalog. They are out of date within days, and the script looks them up. Do record the versions where something changed, such as when a built-in became stable.
