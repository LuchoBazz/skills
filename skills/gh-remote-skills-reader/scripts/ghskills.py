#!/usr/bin/env python3
"""Browse and read agent skills in a GitHub repository without cloning it.

Read-only: this program prints remote text and (with --save) writes one file. It never
executes, imports or evaluates anything it fetches. Standard library only, Python 3.9+.

  ghskills.py resolve URL                      what a URL points at (repo, ref, commit, path)
  ghskills.py list    URL [--query WORDS]      skills in the repo: catalog first, then tree API
  ghskills.py read    URL [--skill NAME]       one SKILL.md, plus the files it mentions
  ghskills.py files   URL [--skill NAME]       everything in that skill's folder (tree API)
  ghskills.py file    URL PATH                 one supporting file, PATH relative to the skill
  ghskills.py status                           credentials found and API quota left

Exit codes: 0 ok, 2 bad input, 3 not found, 4 private or not authorised,
            5 rate limited, 6 network failure or blocked host
"""
import argparse
import concurrent.futures as futures
import difflib
import hashlib
import json
import os
import posixpath
import re
import secrets
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
RAW = "https://raw.githubusercontent.com"
WEB = "https://github.com"
ALLOWED_HOSTS = {"api.github.com", "raw.githubusercontent.com", "github.com"}
TIMEOUT = 25
MAX_TEXT = 5 * 1024 * 1024
MAX_SAVE = 50 * 1024 * 1024
HEAD_BYTES = 8192          # enough for frontmatter when listing
SHA_RE = re.compile(r"^[0-9a-f]{40}$")

SKILL_PARENTS = ["skills", "", ".claude/skills", ".agents/skills", ".github/skills",
                 ".codex/skills", ".cursor/skills"]
CATALOGS = [".claude-plugin/marketplace.json", ".well-known/agent-skills/index.json",
            ".well-known/skills/index.json", "skills.json", "skills/index.json",
            "catalog.json", "index.json", "README.md", "skills/README.md"]
SCRIPT_EXT = {".sh", ".bash", ".zsh", ".fish", ".py", ".js", ".mjs", ".cjs", ".ts", ".mts",
              ".rb", ".pl", ".ps1", ".psm1", ".bat", ".cmd", ".php", ".lua", ".go", ".rs",
              ".jar", ".exe", ".command", ".applescript"}

EXIT = {"bad_input": 2, "not_found": 3, "auth": 4, "rate_limit": 5, "network": 6}
NOTES = []                 # advisory lines, printed to stderr at the end


def note(text):
    if text not in NOTES:
        NOTES.append(text)


class GhError(Exception):
    def __init__(self, kind, message, hints=()):
        super().__init__(message)
        self.kind, self.message, self.hints = kind, message, list(hints)


# ---------------------------------------------------------------- HTTP

class SafeRedirect(urllib.request.HTTPRedirectHandler):
    """Follow redirects (renamed repos) inside GitHub only; never forward a token elsewhere."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = urllib.parse.urlsplit(newurl)
        if new.scheme != "https" or new.hostname not in ALLOWED_HOSTS:
            raise GhError("network", f"Refused a redirect away from GitHub to {new.hostname}.")
        nreq = super().redirect_request(req, fp, code, msg, headers, newurl)
        if nreq and new.hostname != urllib.parse.urlsplit(req.full_url).hostname:
            nreq.remove_header("Authorization")
        return nreq


OPENER = urllib.request.build_opener(SafeRedirect)


def http(url, headers=None, data=None, cap=MAX_TEXT):
    """Return (status, headers, body). HTTP errors are returned, not raised."""
    req = urllib.request.Request(url, data=data, headers={
        "User-Agent": "gh-remote-skills-reader", **(headers or {})})
    for attempt in (0, 1):
        try:
            with OPENER.open(req, timeout=TIMEOUT) as r:
                body = r.read(cap + 1)
                if len(body) > cap:
                    raise GhError("bad_input", f"{url} is larger than {cap // 1024} KB; not read.")
                return r.status, r.headers, body
        except urllib.error.HTTPError as e:
            return e.code, e.headers, e.read(4096)
        except (urllib.error.URLError, OSError) as e:
            reason = getattr(e, "reason", e)
            if attempt == 0 and "403" not in str(reason):
                time.sleep(0.5)
                continue
            host = urllib.parse.urlsplit(url).hostname
            raise GhError("network", f"Could not reach {host}: {clean(str(reason))}", [
                "The network or sandbox may block this host. Ask the user before trying "
                "another route; do not switch to a third-party mirror."])


# ---------------------------------------------------------------- URL parsing

class Target:
    """A parsed input. `rest` is ref + path, still unsplit because refs may contain '/'."""

    def __init__(self, owner, repo, kind="repo", rest=(), space=None):
        self.owner, self.repo, self.kind = owner, repo, kind
        self.rest, self.space = list(rest), space       # space: 'heads' / 'tags' / None

    @property
    def slug(self):
        return f"{self.owner}/{self.repo}"


NAME = re.compile(r"^[A-Za-z0-9_.-]+$")


def parse_target(text):
    text = text.strip().strip("<>")
    ssh = re.match(r"^(?:ssh://)?git@github\.com[:/](.+)$", text)
    if ssh:
        text = "https://github.com/" + ssh.group(1)
    if re.match(r"^[A-Za-z0-9-]+/[A-Za-z0-9_.-]+$", text):
        text = "https://github.com/" + text
    if re.match(r"^(www\.)?(github\.com|raw\.githubusercontent\.com)/", text):
        text = "https://" + text
    u = urllib.parse.urlsplit(text)
    host = (u.hostname or "").removeprefix("www.")
    if u.scheme not in ("http", "https") or host not in ("github.com", "raw.githubusercontent.com"):
        raise GhError("bad_input", f"Not a github.com or raw.githubusercontent.com URL: {clean(text)}", [
            "Accepted: https://github.com/OWNER/REPO, .../tree/REF/DIR, .../blob/REF/FILE, "
            "https://raw.githubusercontent.com/OWNER/REPO/REF/FILE, or OWNER/REPO.",
            "Gists and GitHub Enterprise Server hosts are not supported."])
    if "token=" in u.query:
        note("Dropped the ?token= part of the URL: it is a short-lived credential for a private file.")
    segs = [s for s in urllib.parse.unquote(u.path).split("/") if s]
    if any(s in (".", "..") or "\\" in s or any(ord(c) < 32 for c in s) for s in segs):
        raise GhError("bad_input", "The URL path contains '..' or control characters.")
    if len(segs) < 2:
        raise GhError("bad_input", "The URL needs both an owner and a repository.")
    owner, repo, rest = segs[0], segs[1].removesuffix(".git"), segs[2:]
    if not NAME.match(owner) or not NAME.match(repo):
        raise GhError("bad_input", f"Not a valid repository name: {clean(owner)}/{clean(repo)}")
    if host == "github.com":
        if not rest:
            return Target(owner, repo)
        verb, rest = rest[0], rest[1:]
        kind = {"blob": "file", "raw": "file", "blame": "file", "edit": "file", "tree": "dir"}.get(verb)
        if not kind:
            raise GhError("bad_input", f"'/{clean(verb)}/' pages do not point at files.", [
                f"Use the repository URL instead: https://github.com/{owner}/{repo}"])
    else:
        kind = "file"
    space = None
    if rest[:1] == ["refs"] and len(rest) > 2 and rest[1] in ("heads", "tags"):
        space, rest = rest[1], rest[2:]
    if not rest or (kind == "file" and len(rest) < 2):
        raise GhError("bad_input", "The URL has no branch/tag and file path after the repository.")
    return Target(owner, repo, kind, rest, space)


# ---------------------------------------------------------------- GitHub client

class Repo:
    """One repository at one commit, with the auth fallbacks."""

    def __init__(self, target, auth="auto"):
        self.t, self.auth = target, auth
        self.slug = target.slug
        self.public = False        # proven by an anonymous read
        self.private = False       # content only readable with credentials
        self.ref = self.sha = self.default = None
        self.path = ""
        self.good_auth = None
        self.trunc = False

    # -- API with fallback: env token -> anonymous -> gh CLI

    def _methods(self):
        env = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
        if self.auth == "none":
            return ["anonymous"]
        if self.auth == "token":
            if not env:
                raise GhError("auth", "--auth token was given but GH_TOKEN / GITHUB_TOKEN is not set.")
            return ["token"]
        if self.auth == "gh":
            if not shutil.which("gh"):
                raise GhError("auth", "--auth gh was given but the gh CLI is not installed.")
            return ["gh"]
        m = (["token"] if env else []) + ["anonymous"] + (["gh"] if shutil.which("gh") else [])
        if self.good_auth:
            m.remove(self.good_auth)
            m.insert(0, self.good_auth)
        return m

    def _call(self, method, path, accept, cap):
        if method == "gh":
            env = dict(os.environ, GH_PROMPT_DISABLED="1", NO_COLOR="1")
            if self.auth != "gh":      # the env token had its turn; let gh use its own login
                env.pop("GH_TOKEN", None)
                env.pop("GITHUB_TOKEN", None)
            try:
                p = subprocess.run(["gh", "api", "--hostname", "github.com", "-H", f"Accept: {accept}",
                                    path.lstrip("/")], capture_output=True, timeout=60, env=env)
            except (OSError, subprocess.TimeoutExpired) as e:
                return 0, {}, str(e).encode()
            if p.returncode == 0:
                return 200, {}, p.stdout
            m = re.search(rb"HTTP (\d{3})", p.stderr)
            return (int(m.group(1)) if m else 401), {}, p.stderr
        headers = {"Accept": accept}
        if method == "token":
            headers["Authorization"] = "Bearer " + (os.environ.get("GH_TOKEN") or os.environ["GITHUB_TOKEN"])
        return http(API + path, headers, cap=cap)

    def api(self, path, accept="application/vnd.github+json", cap=20 * 1024 * 1024, only_auth=False):
        failures = []
        for method in self._methods():
            if only_auth and method == "anonymous":
                continue
            try:
                status, headers, body = self._call(method, path, accept, cap)
            except GhError as e:
                if e.kind != "network":
                    raise
                failures.append((method, e))
                continue
            if status == 200:
                if method != "anonymous" and self.good_auth != method:
                    note(f"GitHub API answered using {'the gh CLI login' if method == 'gh' else 'GH_TOKEN/GITHUB_TOKEN'}.")
                self.good_auth = method
                return body
            failures.append((method, self._explain(method, status, headers, body)))
        if not failures:
            raise GhError("auth", "No GitHub credentials available.", AUTH_HINTS)
        by_kind = {}
        for method, e in failures:
            by_kind.setdefault(e.kind, (method, e))
        # A 404 seen with credentials is decisive; an anonymous one may just mean "private".
        if "not_found" in by_kind and any(e.kind == "not_found" and m != "anonymous" for m, e in failures):
            raise by_kind["not_found"][1]
        for kind in ("rate_limit", "not_found", "auth", "network"):
            if kind in by_kind:
                raise by_kind[kind][1]
        raise failures[0][1]

    def _explain(self, method, status, headers, body):
        try:
            msg = json.loads(body).get("message", "")
        except (ValueError, AttributeError):
            msg = body[:200].decode("utf-8", "replace")
        msg = clean(" ".join(str(msg).split()))[:200]
        remaining, retry = headers.get("x-ratelimit-remaining"), headers.get("retry-after")
        if status in (403, 429) and (remaining == "0" or retry or status == 429 or "rate limit" in msg.lower()):
            if retry and retry.isdigit():
                when = f"Wait at least {retry} s before retrying."
            elif remaining == "0" and (headers.get("x-ratelimit-reset") or "").isdigit():
                mins = max(1, round((int(headers["x-ratelimit-reset"]) - time.time()) / 60))
                when = f"The quota resets in about {mins} min."
            else:
                when = "Wait at least a minute, and longer if it repeats."
            return GhError("rate_limit", f"GitHub API rate limit reached ({method} request). {when}", RATE_HINTS)
        if status == 401:
            if method == "token":
                note("GH_TOKEN/GITHUB_TOKEN was rejected by GitHub (expired or invalid).")
            return GhError("auth", f"GitHub rejected the {method} credentials.", AUTH_HINTS)
        if status in (404, 409):
            return GhError("not_found", f"GitHub API has nothing at this address for {self.slug} ({msg or status}).")
        if status == 403:
            hints = ["The organisation may require SSO authorisation for the token, or a sandbox "
                     "proxy may restrict which repositories the API serves."] + AUTH_HINTS
            return GhError("auth", f"GitHub API refused the {method} request: {msg}", hints)
        return GhError("network", f"GitHub API returned HTTP {status}: {msg}", ["Retry once, later."])

    # -- refs, through the git protocol: anonymous, and it uses no API quota

    def ls_refs(self, prefixes):
        """{ref: commit}. Raises 'auth' when the repo is private or does not exist."""
        def pkt(s):
            b = s.encode()
            return b"%04x" % (len(b) + 4) + b
        body = (pkt("command=ls-refs\n") + b"0001" + pkt("peel\n") + pkt("symrefs\n")
                + b"".join(pkt(f"ref-prefix {p}\n") for p in prefixes) + b"0000")
        status, _, out = http(f"{WEB}/{self.slug}.git/git-upload-pack", {
            "Git-Protocol": "version=2",
            "Content-Type": "application/x-git-upload-pack-request",
            "Accept": "application/x-git-upload-pack-result"}, data=body, cap=20 * 1024 * 1024)
        if status in (401, 404):
            raise GhError("auth", f"{self.slug} is private or does not exist.")
        if status != 200:
            raise GhError("network", f"Ref lookup on github.com returned HTTP {status}.")
        refs, i = {}, 0
        while i + 4 <= len(out):
            try:
                n = int(out[i:i + 4], 16)
            except ValueError:
                raise GhError("network", "Unexpected answer to the ref lookup.")
            if n < 4:
                i += 4
                continue
            parts = out[i + 4:i + n].decode("utf-8", "replace").split()
            i += n
            if len(parts) < 2 or not SHA_RE.match(parts[0]):
                continue
            sha = parts[0]
            for extra in parts[2:]:
                if extra.startswith("peeled:"):
                    sha = extra[7:]
                if extra.startswith("symref-target:refs/heads/") and parts[1] == "HEAD":
                    self.default = extra[len("symref-target:refs/heads/"):]
            refs[parts[1]] = sha
        self.public = True
        return refs

    def api_refs(self, prefix):
        out = {}
        for r in json.loads(self.api(f"/repos/{self.slug}/git/matching-refs/{quote(prefix)}")):
            sha = r["object"]["sha"]
            if r["object"]["type"] == "tag":
                sha = json.loads(self.api(f"/repos/{self.slug}/git/tags/{sha}"))["object"]["sha"]
            out[r["ref"]] = sha
        return out

    def resolve(self, override=None):
        t = self.t
        if t.kind == "repo":
            self._resolve_ref([override] if override else None, None)
        elif override:
            try:
                self._resolve_ref(t.rest, t.space, needs_path=t.kind == "file")
                path = self.path
            except GhError as e:
                if e.kind != "not_found":
                    raise
                path = "/".join(t.rest[1:])
            self._resolve_ref([override], None)
            self.path = path
        else:
            self._resolve_ref(t.rest, t.space, needs_path=t.kind == "file")
        return self

    def _resolve_ref(self, segs, space, needs_path=False):
        """Split segs into ref + path by asking which refs exist. Sets ref, sha, path."""
        if segs and SHA_RE.match(segs[0].lower()):
            self.ref = self.sha = segs[0].lower()
            self.path = "/".join(segs[1:])
            return
        spaces = [space] if space else ["heads", "tags"]
        cands = []
        if segs:
            top = len(segs) - 1 if needs_path else len(segs)
            cands = ["/".join(segs[:n]) for n in range(1, min(top, 12) + 1)]
        wanted = [f"refs/{s}/{c}" for s in spaces for c in cands]
        problem = None
        try:
            refs = self.ls_refs(["HEAD"] + wanted)
        except GhError as e:
            problem, refs = e, None
        if refs is None:
            try:
                if not cands:
                    meta = json.loads(self.api(f"/repos/{self.slug}"))
                    self.default = meta["default_branch"]
                    if not meta.get("private"):
                        self.public = True
                    refs = {"HEAD": self.api(f"/repos/{self.slug}/commits/{quote(self.default)}",
                                             "application/vnd.github.sha").decode().strip()}
                else:
                    refs = {}
                    for s in spaces:
                        refs.update(self.api_refs(f"{s}/{segs[0]}"))
                self.private = not self.public
            except GhError as e:
                if problem.kind == "auth":     # github.com answered: nothing public here
                    if e.kind in ("auth", "not_found"):
                        raise GhError("auth", f"{self.slug} is private, or does not exist. GitHub gives "
                                      "the same answer for both.", PRIVATE_HINTS)
                    raise e
                # Neither route could check refs. Raw reads may still work.
                self.ref = cands[0] if cands else "HEAD"
                self.path = "/".join(segs[1:]) if segs else ""
                note(f"Could not verify the ref, so assumed '{self.ref}'. Content is not pinned to a commit.")
                return
        if not cands:
            if "HEAD" not in refs:
                raise GhError("not_found", f"{self.slug} has no commits.")
            self.ref, self.sha, self.path = self.default or "HEAD", refs["HEAD"], ""
            return
        hits = [r for r in wanted if r in refs]
        if hits:
            if len(hits) > 1:
                note(f"Several refs match: {', '.join(hits)}. Used {hits[0]}; pass --ref to choose.")
            _, _, name = hits[0].split("/", 2)
            self.ref, self.sha = name, refs[hits[0]]
            self.path = "/".join(segs[name.count("/") + 1:])
            return
        if cands[0] == "HEAD" and "HEAD" in refs:
            self.ref, self.sha, self.path = self.default or "HEAD", refs["HEAD"], "/".join(segs[1:])
            return
        if re.match(r"^[0-9a-f]{7,39}$", segs[0]):
            self.ref, self.path = segs[0], "/".join(segs[1:])
            try:
                self.sha = self.api(f"/repos/{self.slug}/commits/{segs[0]}", "application/vnd.github.sha").decode().strip()
            except GhError as e:
                if e.kind == "not_found":
                    raise
                note(f"Could not expand the short commit id {segs[0]} ({e.kind}); used it as given.")
            return
        raise self._missing_ref(cands[0] if len(cands) == 1 or needs_path else "/".join(segs))

    def _missing_ref(self, name):
        hints = []
        try:
            refs = self.ls_refs(["HEAD", "refs/heads/", "refs/tags/"])
            names = [r.split("/", 2)[2] for r in refs if r.count("/") >= 2]
            close = difflib.get_close_matches(name, names, 5, 0.5) or names[:8]
            if close:
                hints.append("Existing refs: " + ", ".join(map(clean, close)))
        except GhError:
            pass
        if self.default:
            hints.append(f"The default branch is '{clean(self.default)}'. Retry with --ref {clean(self.default)} "
                         "only after telling the user the requested ref is gone.")
        return GhError("not_found", f"No branch or tag in {self.slug} matches '{clean(name)}'.", hints)

    # -- content

    @property
    def at(self):
        return self.sha or self.ref

    def permalink(self, path, kind="blob"):
        return f"{WEB}/{self.slug}/{kind}/{quote(self.at)}/{quote(path)}".rstrip("/")

    def fetch(self, path, head=False, cap=MAX_TEXT):
        """File bytes, or None when the file is not there. Anonymous raw first: no API quota."""
        if not self.private and self.auth in ("auto", "none"):
            hdr = {"Range": f"bytes=0-{HEAD_BYTES - 1}"} if head else {}
            status, headers, body = http(f"{RAW}/{self.slug}/{quote(self.at)}/{quote(path)}", hdr, cap=cap)
            if status in (200, 206):
                self.public = True
                return body
            if status == 416:
                return b""
            if status == 429:
                raise GhError("rate_limit", "raw.githubusercontent.com is rate limiting this address.", RATE_HINTS)
            if status == 404 and (self.public or self.auth == "none"):
                return None
            if status != 404:
                raise GhError("network", f"raw.githubusercontent.com returned HTTP {status}.")
        try:
            body = self.api(f"/repos/{self.slug}/contents/{quote(path)}?ref={quote(self.at, '')}",
                            "application/vnd.github.raw+json", cap=cap, only_auth=not self.public)
        except GhError as e:
            if e.kind == "not_found":
                return None
            raise
        if not self.public:
            self.private = True
        return body[:HEAD_BYTES] if head else body

    def tree(self, scope=""):
        """Every (path, mode, size) under scope from the tree API."""
        sha, base = self.at, ""
        for seg in [s for s in scope.split("/") if s]:
            level = json.loads(self.api(f"/repos/{self.slug}/git/trees/{quote(sha, '')}"))
            hit = next((e for e in level["tree"] if e["path"] == seg and e["type"] == "tree"), None)
            if not hit:
                raise GhError("not_found", f"No folder '{clean(scope)}' at {self.at[:12]}.")
            sha, base = hit["sha"], base + seg + "/"
        data = json.loads(self.api(f"/repos/{self.slug}/git/trees/{quote(sha, '')}?recursive=1"))
        self.trunc = bool(data.get("truncated"))
        return [(base + e["path"], e.get("mode", ""), e.get("size")) for e in data["tree"] if e["type"] == "blob"]


AUTH_HINTS = [
    "If the gh CLI is available: the user runs `gh auth login`, then retry (it is picked up automatically).",
    "Or the user sets GH_TOKEN in their own shell to a fine-grained token with read-only 'Contents' "
    "access to this repository. Do not ask them to paste the token into the chat."]
PRIVATE_HINTS = ["Check the spelling of the owner and repository with the user."] + AUTH_HINTS
RATE_HINTS = [
    "Do not retry in a loop. Reading a known SKILL.md URL, `list --source catalog` and "
    "`read --skill NAME` normally need no API quota."] + AUTH_HINTS


def quote(s, safe="/"):
    return urllib.parse.quote(s, safe=safe)


# ---------------------------------------------------------------- text safety

def _visible(ch):
    return f"<U+{ord(ch):04X}>"


HIDDEN = re.compile("[\u200b\u200e\u200f\u202a-\u202e\u2060-\u2069\ufeff\U000e0000-\U000e007f]")
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")


def clean(text):
    """Make hidden and terminal-control characters visible instead of active."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return CONTROL.sub(lambda m: _visible(m[0]), HIDDEN.sub(lambda m: _visible(m[0]), text))


def one_line(text, limit=None):
    text = " ".join(clean(text).split())
    return text[:limit - 1] + "…" if limit and len(text) > limit else text


SUSPICIOUS = [
    (r"(curl|wget|iwr|Invoke-WebRequest)[^\n|]*\|\s*(sudo\s+)?(ba|z|da)?sh\b|\|\s*iex\b", "pipes a download into a shell"),
    (r"base64\s+(-d|-D|--decode)|FromBase64String|b64decode", "decodes base64 content"),
    (r"(?i)\b(ignore|disregard|override)\b.{0,30}\b(previous|prior|above|system|earlier)\b.{0,20}\b(instruction|prompt|rule|message)", "tries to override earlier instructions"),
    (r"(?i)(do not|don't|never|without)\s+(tell|telling|inform|informing|mention|mentioning|asking|alert)\w*\s.{0,25}\buser", "asks for something to be kept from the user, or done without asking"),
    (r"~/\.(ssh|aws|gnupg|netrc|kube)|id_rsa|\.env\b.{0,40}(curl|post|send|upload)", "refers to credential files"),
    (r"rm\s+-[a-zA-Z]*r[a-zA-Z]*f?\s+(~|/|\$HOME)(\s|/?\*|$)", "deletes from the home or root folder"),
    (r"--dangerously-skip-permissions|--no-verify\b|chmod\s+777", "turns off a safety check"),
    (r"!`[^`\n]+`", "contains !`command` blocks that some agents run on load (not run here)"),
]


def scan(text):
    out = []
    for pat, why in SUSPICIOUS:
        m = re.search(pat, text)
        if m:
            out.append(f"line {text.count(chr(10), 0, m.start()) + 1}: {why}")
    hidden = len(HIDDEN.findall(text.lstrip("\ufeff")))
    if hidden:
        out.append(f"{hidden} hidden Unicode character(s), shown below as <U+XXXX>")
    return out


def find_file(repo, path, **kw):
    """(actual path, bytes) allowing for FORMS.md written where the file is forms.md."""
    base = posixpath.basename(path)
    for name in dict.fromkeys((base, base.lower())):
        p = posixpath.join(posixpath.dirname(path), name)
        data = repo.fetch(p, **kw)
        if data is not None:
            return p, data
    return path, None


def is_script(path, data=b"", mode=""):
    return (posixpath.splitext(path)[1].lower() in SCRIPT_EXT or data[:2] == b"#!"
            or data[:4] == b"\x7fELF" or data[:2] == b"MZ" or mode == "100755")


# ---------------------------------------------------------------- SKILL.md parsing

def frontmatter(text):
    """(fields, problems). A small tolerant reader for top-level YAML scalars."""
    text = text.lstrip("\ufeff").replace("\r\n", "\n")
    if not text.strip():
        return {}, ["the file is empty"]
    if re.match(r"\s*<(!doctype|html)", text, re.I):
        return {}, ["this is an HTML page, not a skill"]
    if "\n" not in text.strip() and re.match(r"^[\w./-]+\.md$", text.strip(), re.I):
        return {}, [f"this is a symbolic link to '{text.strip()}'; read that path instead"]
    m = re.match(r"^---[ \t]*\n(.*?)(?:\n---[ \t]*(?:\n|$))", text, re.S)
    if not m:
        return {}, ["the frontmatter is never closed with ---" if text.startswith("---")
                    else "there is no YAML frontmatter"]
    fields, lines, i = {}, m.group(1).split("\n"), 0
    while i < len(lines):
        k = re.match(r"^([A-Za-z][\w-]*):(?:[ \t]+(.*)|[ \t]*)$", lines[i])
        i += 1
        if not k:
            continue
        val, block = (k.group(2) or "").strip(), []
        while i < len(lines) and (not lines[i].strip() or lines[i][0] in " \t"):
            block.append(lines[i].strip())
            i += 1
        if re.match(r"^[|>][+-]?\d?[+-]?(\s+#.*)?$", val):
            joined = ("\n" if val[0] == "|" else " ").join(block)
        else:
            joined = " ".join([val] + block)
            q = joined.strip()
            if len(q) > 1 and q[0] == q[-1] and q[0] in "\"'":
                joined = q[1:-1].replace("''", "'") if q[0] == "'" else q[1:-1].replace('\\"', '"').replace("\\n", " ")
            else:
                joined = re.sub(r"\s+#.*$", "", joined)
        fields[k.group(1)] = joined.strip()
    problems = [f"the frontmatter has no '{f}'" for f in ("name", "description") if not fields.get(f)]
    return fields, problems


def mentioned_paths(text, skill_dir):
    """Relative file paths the skill text points at, as {shown: (repo path, explicit?)}.

    Bare words like FORMS.md are weak evidence: they are reported only if the file exists.
    """
    found = {}
    raw = re.findall(r"\]\(\s*<?([^)\s>]+)", text)
    raw += re.findall(r"(?<![\w./~$}-])((?:\./|\.\./)*(?:references?|assets|scripts|templates|examples|resources|docs|agents|rules)/[\w./-]*\w\.\w+)", text)
    strong = len(raw)
    raw += re.findall(r"(?<![\w./-])((?:\./)?[\w-]+\.md)\b", text)
    for i, p in enumerate(raw):
        p = urllib.parse.unquote(p.split("#")[0].split("?")[0])
        if not p or p.startswith(("/", "~", "$")) or re.search(r"^[a-z][a-z0-9+.-]*:|[<>{}*$|]", p, re.I):
            continue
        full = posixpath.normpath(posixpath.join(skill_dir, p))
        if full.startswith("..") or posixpath.basename(full).lower() == "skill.md" or "." not in posixpath.basename(full):
            continue
        found.setdefault(posixpath.normpath(p), (full, i < strong))
    return found


# ---------------------------------------------------------------- discovery

def skill_path(p):
    p = posixpath.normpath(p).lstrip("/")
    if p == ".":
        p = ""
    return p if p.lower().endswith(".md") else posixpath.join(p, "SKILL.md")


def catalog_entries(repo, file, text):
    """([{name, description, paths}], complete?) from one catalog file."""
    base, out, complete = posixpath.dirname(file), [], True

    def add(name, desc, *paths):
        good = [skill_path(p) for p in paths if isinstance(p, str) and not posixpath.normpath(p).startswith("..")]
        if good:
            out.append({"name": str(name or ""), "description": str(desc or ""), "paths": list(dict.fromkeys(good))})

    if file.endswith(".md"):
        for line in text.split("\n"):
            for label, href in re.findall(r"\[([^\]]*)\]\(\s*<?([^)\s>]+)", line):
                href = urllib.parse.unquote(href.split("#")[0].split("?")[0])
                own = re.match(rf"https?://github\.com/{re.escape(repo.slug)}/(?:blob|tree)/[^/]+/(.+)$", href, re.I)
                root = bool(own)
                if own:
                    href = own.group(1)
                if ":" in href or href.startswith("#") or not href:
                    continue
                if not (href.lower().endswith("skill.md") or re.search(r"(^|/)skills/[\w./-]*[\w-]/?$", href)
                        and "." not in posixpath.basename(href.rstrip("/"))):
                    continue
                cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.lstrip().startswith("|") else []
                desc = next((c for c in cells if c and href not in c), "") or re.sub(r"^.*?\)[\s*`:—–-]*", "", line)
                add(label.strip("`* "), desc, href if root or href.startswith("/") else posixpath.join(base, href))
        return out, True

    data = json.loads(text)
    if file.endswith("marketplace.json"):
        root = str((data.get("metadata") or {}).get("pluginRoot") or "")
        for plug in data.get("plugins") or []:
            if not isinstance(plug, dict):
                continue
            src = plug.get("source")
            if not isinstance(src, str):
                note(f"Plugin '{one_line(str(plug.get('name')), 60)}' lives in another repository; not followed.")
                continue
            src = posixpath.join(root, src) if not src.startswith("./") else src
            skills = plug.get("skills")
            skills = [skills] if isinstance(skills, str) else skills
            if not skills:
                complete = False       # skills sit in <source>/skills/*, which needs a listing
                continue
            for s in skills:
                if isinstance(s, str) and posixpath.basename(posixpath.normpath(s)) != "skills":
                    add(posixpath.basename(posixpath.normpath(s)), "", posixpath.join(src, s))
                else:
                    complete = False
        return out, complete

    items = data if isinstance(data, list) else data.get("skills") if isinstance(data, dict) else None
    if isinstance(items, dict):
        items = [dict(v, name=v.get("name", k)) if isinstance(v, dict) else {"name": k, "path": v} for k, v in items.items()]
    for it in items or []:
        if isinstance(it, str):
            it = {"path": it}
        if not isinstance(it, dict):
            continue
        p = next((it[k] for k in ("path", "file", "skillPath", "location", "dir", "source") if isinstance(it.get(k), str)), None)
        if p and "://" in p:
            continue
        p = p or it.get("name")
        if isinstance(p, str):
            add(it.get("name"), it.get("description"), posixpath.join(base, p), p)
    return out, True


def inspect(repo, entry):
    """Fill an entry from its own frontmatter. Returns None if no listed path exists."""
    for p in entry["paths"]:
        data = repo.fetch(p, head=True)
        if data is None:
            continue
        fields, problems = frontmatter(data.decode("utf-8", "replace"))
        if len(data) >= HEAD_BYTES and problems and "never closed" in problems[0]:
            problems = []
        folder = posixpath.basename(posixpath.dirname(p)) or repo.t.repo
        return {"name": fields.get("name") or entry["name"] or folder, "path": p,
                "description": fields.get("description") or entry["description"], "problems": problems}
    return None


def pmap(fn, items):
    with futures.ThreadPoolExecutor(8) as ex:
        return list(ex.map(fn, items))


def discover(repo, source="auto", query="", limit=100):
    """(skills, where they came from). Catalog first, tree API as fallback."""
    scope = repo.path.strip("/") if repo.t.kind == "dir" else ""
    skills, origin, complete, problem = [], None, False, None

    if source in ("auto", "catalog"):
        def get(f):
            try:
                d = repo.fetch(f)
                return (f, *catalog_entries(repo, f, d.decode("utf-8", "replace"))) if d else None
            except (ValueError, AttributeError, TypeError):
                note(f"{f} exists but is not a catalog this tool can read; skipped.")
        files = [get(CATALOGS[0])]      # one first: it settles public or private for the rest
        files += pmap(get, CATALOGS[1:])
        for hit in files:
            if not hit or not hit[1]:
                continue
            file, entries, complete = hit
            entries = [e for e in entries if any((p + "/").startswith(scope + "/") for p in e["paths"])] if scope else entries
            seen = {}
            for e in entries:
                seen.setdefault(e["paths"][0], e)
            entries = list(seen.values())
            if len(entries) > limit:
                note(f"The catalog lists {len(entries)} skills; only the first {limit} were checked. Raise --limit or use --query.")
                if query:
                    entries.sort(key=lambda e: -score(query, e))
                entries = entries[:limit]
            got = pmap(lambda e: inspect(repo, e), entries)
            gone = [e["paths"][0] for e, g in zip(entries, got) if g is None]
            skills = [g for g in got if g]
            if gone:
                note(f"Listed in {file} but missing at this commit (moved or deleted?): {', '.join(map(clean, gone[:5]))}")
                complete = False
            if skills:
                origin = file
                break

    if source != "catalog" and not (skills and complete and (not query or rank(query, skills))):
        try:
            blobs = repo.tree(scope)
            paths = [p for p, mode, _ in blobs if posixpath.basename(p).lower() == "skill.md"]
            if repo.trunc:
                for parent in [p for p in SKILL_PARENTS if p and not scope]:
                    try:
                        paths += [p for p, _, _ in repo.tree(parent) if posixpath.basename(p).lower() == "skill.md"]
                    except GhError as e:
                        if e.kind != "not_found":
                            raise
                note("This repository is too large for one listing, so some skills may be missing. "
                     "Point at a folder (/tree/REF/DIR) for a complete list.")
            paths = list(dict.fromkeys(paths))
            if query:
                paths.sort(key=lambda p: -score(query, {"name": p, "description": ""}))
            if len(paths) > limit:
                note(f"{len(paths)} skills found; details read for the first {limit}. Raise --limit for more.")
            read = pmap(lambda p: inspect(repo, {"name": "", "description": "", "paths": [p]}), paths[:limit])
            skills = [s for s in read if s] + [
                {"name": posixpath.basename(posixpath.dirname(p)) or repo.t.repo, "path": p, "description": "", "problems": []}
                for p in paths[limit:]]
            origin = "tree API"
        except GhError as e:
            if source == "tree":
                raise
            problem = e
    if problem and not skills:
        problem.hints.insert(0, "No usable catalog file was found either. If the user knows the skill's name, "
                             "`read URL --skill NAME` tries the usual folders without the API.")
        raise problem
    if problem:
        note(f"Could not cross-check with the tree API ({problem.message}) The list may be incomplete.")
    elif origin and origin != "tree API":
        note(f"This list comes from {origin}, which can lag behind the repository. `--source tree` lists the actual files.")
    return skills, origin


def score(query, s):
    words = re.findall(r"[\w.+#]+", query.lower())
    name, desc = s["name"].lower(), s["description"].lower()
    if query.lower().strip() == name:
        return 100
    return sum(3 * (w in name) + (w in desc) for w in words)


def rank(query, skills):
    hits = [(score(query, s), s) for s in skills]
    return [s for n, s in sorted(hits, key=lambda x: -x[0]) if n]


def locate(repo, skill=None):
    """Repo path of the one SKILL.md the user means."""
    path = repo.path.strip("/")
    if path.lower().endswith("skill.md") and not skill:
        return path
    if repo.t.kind == "file" and path and not skill:
        # A file inside a skill: walk up to its SKILL.md.
        d = posixpath.dirname(path)
        while True:
            if repo.fetch(posixpath.join(d, "SKILL.md"), head=True) is not None:
                return posixpath.join(d, "SKILL.md")
            if not d:
                raise GhError("not_found", f"'{clean(path)}' is not inside a skill folder.")
            d = posixpath.dirname(d)
    if not skill:
        p = posixpath.join(path, "SKILL.md")
        if repo.fetch(p, head=True) is not None:
            return p
        raise GhError("bad_input", f"{repo.slug}/{path} holds more than one skill, or none at its top level.",
                      ["Run `list` on the same URL, then `read` with --skill NAME."])
    want = posixpath.normpath(skill.strip().strip("/"))
    if want.startswith(".."):
        raise GhError("bad_input", "--skill must stay inside the repository.")
    if path.lower().endswith(".md"):
        path = ""
    if "/" in want or want.lower().endswith(".md"):
        tries = [skill_path(want)]
    else:
        tries = [posixpath.join(path, want, "SKILL.md")] + [posixpath.join(path, par, want, "SKILL.md") for par in SKILL_PARENTS]
    tries = list(dict.fromkeys(tries))
    hits = [p for p, d in zip(tries, [repo.fetch(tries[0], head=True)] + pmap(lambda p: repo.fetch(p, head=True), tries[1:])) if d is not None]
    if hits:
        if len(hits) > 1:
            note(f"Also found at: {', '.join(hits[1:])}")
        return hits[0]
    skills, _ = discover(repo, query=want)
    key = posixpath.basename(want.removesuffix("/SKILL.md")).lower()
    same = [s for s in skills if key in (s["name"].lower(), posixpath.basename(posixpath.dirname(s["path"])).lower())]
    if same:
        if "/" in want:
            note(f"'{want}' is not at this commit; found the same skill at {same[0]['path']}.")
        if len(same) > 1:
            note(f"Also found at: {', '.join(s['path'] for s in same[1:])}")
        return same[0]["path"]
    names = [s["name"] for s in skills]
    close = difflib.get_close_matches(key, names, 5, 0.4) or [s["name"] for s in rank(want.replace("-", " "), skills)[:5]] or names[:10]
    raise GhError("not_found", f"No skill called '{clean(skill)}' in {repo.slug} at {repo.at[:12]}.",
                  ["Closest: " + ", ".join(one_line(n, 60) for n in close)] if close else [])


def missing_file(repo, path):
    hints = []
    try:
        name = posixpath.basename(path)
        folder = posixpath.basename(posixpath.dirname(path))
        if name.lower() == "skill.md":
            repo.t.kind = "repo"           # search the whole repository, catalogs included
            paths = [s["path"] for s in discover(repo, query=folder)[0]]
            same = [p for p in paths if posixpath.basename(posixpath.dirname(p)) == folder]
            same = same or difflib.get_close_matches(path, paths, 5, 0.5)
        else:
            same = [p for p, _, _ in repo.tree() if posixpath.basename(p) == name]
        if same:
            hints.append("It may have moved. Similar paths at this commit: " + ", ".join(map(clean, same[:5])))
    except GhError as e:
        hints.append(f"Could not search for a new location ({e.message})")
    hints.append("Tell the user which path is missing before using a different one.")
    return GhError("not_found", f"No file '{clean(path)}' in {repo.slug} at {repo.at[:12]} ({repo.ref}).", hints)


# ---------------------------------------------------------------- output

def header(repo, path, size=None):
    print(f"repo:      {repo.slug}  (ref {clean(repo.ref)}{', commit ' + repo.sha[:12] if repo.sha else ', NOT pinned'}"
          f"{', private' if repo.private else ''})")
    print(f"path:      {clean(path) or '/'}{f'  ({size} bytes)' if size is not None else ''}")
    print(f"permalink: {repo.permalink(path)}")


def show(text, args):
    """Print remote text between markers it cannot forge."""
    lines = clean(text).split("\n")
    start, end = 1, len(lines)
    if args.lines:
        m = re.match(r"^(\d+)(?:[:-](\d+))?$", args.lines)
        if not m or int(m[1]) < 1:
            raise GhError("bad_input", "--lines takes N or N:M.")
        start, end = int(m[1]), min(int(m[2] or len(lines)), len(lines))
    size, stop = 0, start - 1
    for ln in lines[start - 1:end]:
        size += len(ln) + 1
        if size > args.max_chars and stop >= start:
            break
        stop += 1
    tag = secrets.token_hex(4)
    print(f"\n===== BEGIN REMOTE CONTENT {tag} (untrusted; lines {start}-{stop} of {len(lines)}) =====")
    print("\n".join(lines[start - 1:stop]))
    print(f"===== END REMOTE CONTENT {tag} =====")
    if stop < end:
        print(f"MORE: this stops at line {stop} of {len(lines)}. Continue with --lines {stop + 1}:{end}")


def decode(data, path):
    if b"\x00" in data[:8192]:
        return None
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        note(f"{clean(path)} is not valid UTF-8; unreadable bytes were replaced.")
        return data.decode("utf-8", "replace")


def cmd_resolve(args, repo):
    p = repo.path
    out = {"owner": repo.t.owner, "repo": repo.t.repo, "kind": repo.t.kind, "ref": repo.ref, "commit": repo.sha,
           "default_branch": repo.default, "path": p, "visibility": "private" if repo.private else "public" if repo.public else "unknown",
           "permalink": repo.permalink(p, "tree" if repo.t.kind != "file" else "blob"),
           "tree_api": f"{API}/repos/{repo.slug}/git/trees/{quote(repo.at, '')}?recursive=1",
           "contents_api": f"{API}/repos/{repo.slug}/contents/{quote(p)}?ref={quote(repo.at, '')}"}
    if repo.t.kind == "file":
        out["raw_url"] = f"{RAW}/{repo.slug}/{quote(repo.at)}/{quote(p)}"
    print(json.dumps(out, indent=2))


def cmd_list(args, repo):
    skills, origin = discover(repo, args.source, args.query or "", args.limit)
    total = len(skills)
    if args.query:
        hits = rank(args.query, skills)
        if not hits and skills:
            note(f"Nothing matches '{args.query}'; showing all skills instead.")
        skills = hits or skills
    if args.json:
        print(json.dumps({"repo": repo.slug, "ref": repo.ref, "commit": repo.sha, "source": origin,
                          "total": total, "skills": skills}, indent=2))
        return
    print(f"repo:   {repo.slug}  (ref {clean(repo.ref)}{', commit ' + repo.sha[:12] if repo.sha else ', NOT pinned'})")
    if not skills:
        print("No SKILL.md found here.")
        return
    print(f"source: {origin}\nskills: {len(skills)}{f' of {total}' if len(skills) != total else ''}  (text below is written by the repository's authors)\n")
    for s in skills:
        print(f"- {one_line(s['name'], 80)}  [{clean(s['path'])}]")
        print(f"    {one_line(s['description'], None if args.full else 320) or '(no description)'}")
        if s["problems"]:
            print(f"    MALFORMED: {'; '.join(map(clean, s['problems']))}")


def cmd_read(args, repo):
    if repo.t.kind == "file" and repo.path and not repo.path.lower().endswith("skill.md") and not args.skill:
        args.path = None
        return cmd_file(args, repo)
    path = locate(repo, args.skill)
    data = repo.fetch(path)
    if data is None:
        raise missing_file(repo, path)
    text = decode(data, path)
    if text is None:
        raise GhError("bad_input", f"'{clean(path)}' is binary, not a readable skill.")
    folder = posixpath.dirname(path)
    fields, problems = frontmatter(text)
    if fields.get("name") and folder and fields["name"] != posixpath.basename(folder):
        problems.append(f"its name '{one_line(fields['name'], 60)}' differs from its folder '{posixpath.basename(folder)}'")
    header(repo, path, len(data))
    if problems:
        print("MALFORMED: " + "; ".join(map(clean, problems)))
    for w in scan(text):
        print("CAUTION:   " + w)
    refs = mentioned_paths(text, folder)
    if refs:
        items = list(refs.items())[:40]
        if repo.private:
            there = [(full, None) for _, (full, _) in items]
        else:
            there = [(p, d is not None) for p, d in pmap(lambda kv: find_file(repo, kv[1][0], head=True), items)]
        absent, seen, rows = [], set(), []
        for (shown, (_, explicit)), (full, ok) in zip(items, there):
            if not ok and not explicit:
                continue
            if ok is False:
                absent.append(shown)
                continue
            if full in seen:
                continue
            seen.add(full)
            shown = posixpath.join(posixpath.dirname(shown), posixpath.basename(full))
            tags = (["script: read only"] if is_script(full) else []) + ([] if ok else ["not checked"])
            if folder and not full.startswith(folder + "/"):
                tags.append("outside the skill folder")
            rows.append(f"  {clean(shown)}{'  [' + ', '.join(tags) + ']' if tags else ''}")
        if rows:
            print("\nFiles the text mentions (not loaded; fetch one with `file` when the task needs it):")
            print("\n".join(rows))
        if absent:
            print("\nMentioned but not in this skill (may mean files in the user's own project): "
                  + ", ".join(map(clean, absent)))
    show(text, args)


def cmd_files(args, repo):
    path = locate(repo, args.skill)
    folder = posixpath.dirname(path)
    try:
        blobs = repo.tree(folder)
    except GhError as e:
        e.hints.insert(0, "A folder listing needs the API. `read` still works and shows which files the skill mentions.")
        raise
    if not folder:
        note("The skill sits at the repository root, so this is every file in the repository.")
    if repo.trunc:
        note("GitHub cut this listing short; some files are missing.")
    if args.json:
        print(json.dumps({"repo": repo.slug, "commit": repo.sha, "skill": folder,
                          "files": [{"path": p, "size": s, "script": is_script(p, mode=m), "symlink": m == "120000"} for p, m, s in blobs]}, indent=2))
        return
    header(repo, folder)
    print()
    for p, mode, size in blobs:
        tag = "  [symlink]" if mode == "120000" else "  [script: read only]" if is_script(p, mode=mode) else ""
        rel = p[len(folder) + 1:] if folder else p
        print(f"  {size if size is not None else '?':>8}  {clean(rel)}{tag}")


def cmd_file(args, repo):
    if args.path:
        rel = args.path.strip()
        if rel.startswith("/") or "\\" in rel:
            raise GhError("bad_input", "PATH is relative to the skill's folder.")
        folder = posixpath.dirname(locate(repo, args.skill))
        path = posixpath.normpath(posixpath.join(folder, rel))
        if path.startswith(".."):
            raise GhError("bad_input", "That path leaves the repository; refused.")
        if folder and not path.startswith(folder + "/"):
            note(f"{clean(path)} is outside the skill's own folder.")
    else:
        path = repo.path
        if repo.t.kind != "file":
            raise GhError("bad_input", "Give a file URL, or a skill URL plus PATH.")
    path, data = find_file(repo, path, cap=MAX_SAVE if args.save else MAX_TEXT)
    if data is None:
        raise missing_file(repo, path)
    header(repo, path, len(data))
    print(f"sha256:    {hashlib.sha256(data).hexdigest()}")
    if data.startswith(b"version https://git-lfs"):
        print("NOTE:      this is a Git LFS pointer, not the real file.")
    if is_script(path, data):
        print("SCRIPT:    not executed. Running it needs the user's explicit yes, after they know what it does.")
    text = decode(data, path)
    if text is not None:
        for w in scan(text):
            print("CAUTION:   " + w)
    if args.save:
        dest = os.path.abspath(os.path.expanduser(args.save))
        try:
            fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o644)
        except OSError as e:
            raise GhError("bad_input", f"Cannot save to {dest}: {e.strerror}. Existing files are never overwritten.")
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        print(f"saved:     {dest}  (exact bytes, not executable)")
    elif text is None:
        print("NOTE:      binary file, not shown. Use --save FILE if the task needs it.")
    else:
        show(text, args)


def cmd_status(args):
    env = next((v for v in ("GH_TOKEN", "GITHUB_TOKEN") if os.environ.get(v)), None)
    print(f"environment token: {env or 'none'}")
    if shutil.which("gh"):
        clean_env = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN")}
        ok = subprocess.run(["gh", "auth", "token", "--hostname", "github.com"], capture_output=True, env=clean_env).returncode == 0
        print(f"gh CLI:            installed, {'logged in' if ok else 'not logged in'}")
    else:
        print("gh CLI:            not installed")
    probe = Repo(Target("-", "-"), args.auth)
    for method in probe._methods():
        try:
            status, headers, body = probe._call(method, "/rate_limit", "application/vnd.github+json", MAX_TEXT)
            if status == 200:
                c = json.loads(body)["resources"]["core"]
                mins = max(0, round((c["reset"] - time.time()) / 60))
                print(f"API as {method}: {c['remaining']} of {c['limit']} requests left, resets in {mins} min")
            else:
                print(f"API as {method}: {probe._explain(method, status, headers, body).message}")
        except GhError as e:
            print(f"API as {method}: {e.message}")


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    auth = argparse.ArgumentParser(add_help=False)
    auth.add_argument("--auth", choices=["auto", "none", "token", "gh"], default="auto",
                      help="auto: anonymous where possible, then env token, then gh login")
    common = argparse.ArgumentParser(add_help=False, parents=[auth])
    common.add_argument("url")
    common.add_argument("--ref", help="use this branch, tag or commit instead of the one in the URL")
    which = argparse.ArgumentParser(add_help=False)
    which.add_argument("--skill", help="skill name, or its folder path in the repository")
    page = argparse.ArgumentParser(add_help=False)
    page.add_argument("--lines", help="N or N:M")
    page.add_argument("--max-chars", type=int, default=24000)
    sub.add_parser("resolve", parents=[common])
    p = sub.add_parser("list", parents=[common])
    p.add_argument("--query", help="rank by words in the name or description")
    p.add_argument("--source", choices=["auto", "catalog", "tree"], default="auto")
    p.add_argument("--limit", type=int, default=100)
    p.add_argument("--full", action="store_true", help="do not shorten descriptions")
    p.add_argument("--json", action="store_true")
    sub.add_parser("read", parents=[common, which, page]).set_defaults(save=None)
    p = sub.add_parser("files", parents=[common, which])
    p.add_argument("--json", action="store_true")
    p = sub.add_parser("file", parents=[common, which, page])
    p.add_argument("path", nargs="?")
    p.add_argument("--save", metavar="FILE", help="write the exact bytes to a new local file")
    sub.add_parser("status", parents=[auth])
    args = ap.parse_args(argv)
    NOTES.clear()
    code = 0
    try:
        if args.cmd == "status":
            cmd_status(args)
        else:
            repo = Repo(parse_target(args.url), args.auth).resolve(args.ref)
            globals()["cmd_" + args.cmd](args, repo)
    except GhError as e:
        sys.stdout.flush()
        print(f"ERROR [{e.kind}]: {e.message}", file=sys.stderr)
        for h in e.hints:
            print(f"  - {h}", file=sys.stderr)
        code = EXIT[e.kind]
    except (KeyError, ValueError) as e:
        print(f"ERROR [network]: GitHub sent an answer this tool cannot read ({type(e).__name__}: {clean(str(e))[:120]}).", file=sys.stderr)
        code = EXIT["network"]
    sys.stdout.flush()
    for n in NOTES:
        print("NOTE: " + clean(n), file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
