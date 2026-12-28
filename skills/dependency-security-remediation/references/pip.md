# pip

## Detect

`requirements*.txt`, `requirements*.in` (pip-tools), or a `pyproject.toml` / `setup.py` with **none** of `poetry.lock`, `uv.lock`, `pdm.lock`, `Pipfile` or `environment.yml` beside it. Also check for `[tool.poetry]`, `[tool.uv]` and `[tool.pdm]` in `pyproject.toml`: they show the manager even when no lockfile is committed.

## Audit

Auditing installs or resolves the packages, which can run their build code. Only do it for a repository you would `pip install`.

Install into a temporary virtual environment and audit the exact versions it resolved. That covers transitive packages, which a requirements file often leaves out:

```bash
python3 -m venv <tmp>/venv
<tmp>/venv/bin/pip install -r requirements.txt
<tmp>/venv/bin/pip freeze --exclude-editable > <tmp>/frozen.txt
pip-audit -r <tmp>/frozen.txt --no-deps --disable-pip -f json
```

* Use the Python version the project declares (`.python-version`, `requires-python`, Dockerfile).
* Tool missing: use `uvx pip-audit …` or `pipx run pip-audit …`. Otherwise install it in a **second** temporary environment, so its own dependencies are not audited as yours. pip-audit itself may run on a newer Python than the project's, because it only reads the frozen list.
* **Exit code 1 means either "vulnerabilities found" or "crashed".** Only valid JSON with a `dependencies` list counts as a result.
* The output has **no severity**. Take the `GHSA-…` id from `aliases` and look it up (SKILL.md, Section 2).
* The same vulnerability can be listed twice, under the same id or different ones. Match entries by `aliases` before counting.
* `pip-audit` lists direct and transitive packages alike. A package is direct only if the manifest names it. `pip show <package>` gives its parents under `Required-by`.
* Audit every requirements file that gets deployed or used in CI, including dev ones.

## Direct fix

* **Plain requirements:** edit the version in the file that declares it.
* **pip-tools:** edit the `.in` file only if its range blocks the fix, then recompile. Never edit the compiled `.txt` by hand:

  ```bash
  pip-compile --upgrade-package '<package>==<secure-version>' requirements.in
  ```

  The header of the compiled file shows the original command. Reuse its options, such as `--generate-hashes`.
* **pyproject.toml:** raise the lower bound in `[project].dependencies`.

## Transitive fix

1. Upgrade the parent, if a newer release requires the secure version.
2. Otherwise pin the package itself. Use the existing constraints file if there is one, or the requirements file with a comment saying why:

   ```text
   # Security: GHSA-xxxx-xxxx-xxxx. Transitive via <parent>; remove once <parent> requires it.
   <package>>=<secure-version>
   ```

pip has **no override that ignores a parent's upper bound**. If the parent forbids the secure version, pip reports a conflict and the parent has to move. Do not work around it with `--no-deps`.

## Verify

Rebuild the temporary environment from the edited files, then run `pip check`, the project's type check if it has one, the tests, and the same audit.

## Gotchas

* `pip-audit --fix` edits files in bulk and is not aware of pip-tools. Make the edits yourself.
* If the requirements use `--hash`, a new version needs new hashes. `pip-compile --generate-hashes` or `pip hash` produces them.
* Python has no compile step. Search for every import of an upgraded package.
