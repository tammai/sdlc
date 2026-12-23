#!/usr/bin/env python3
"""What a diff's added code does that a security review should read (spec 05; profiles draft SH-08).

`areas.sensitive` knows a file by its path, and a route or a query lives wherever the project puts it
(`src/routes/orders.ts`, `middleware.ts`, a schema file matched nothing in the 2026-12-22 audit). This reads the
lines a change adds to code files and names four kinds:

- endpoint: a route or handler is registered
- query: SQL is written in code
- auth: a login, session, token, cookie, password or permission check is touched
- exec: a shell, an eval or an unsafe load is called

Tests, docs and `.sdlc/` are left out. A pattern is a hint to send a reviewer, never a finding: it reads one line.

    security_signals.py [--root R] <base>     prints `area  file` for each changed path in a sensitive or migration
                                              area, then `kind  file:line  text` per signal; exit 0
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hooks"))
import gitq  # noqa: E402  (hooks/: the one way to run git)

CODE = re.compile(r"\.(?:ts|tsx|js|jsx|mjs|cjs|py|go|rb|java|kt|cs|php|rs|swift|dart|ex|exs|scala|vue|svelte|sql)$", re.I)
TEST = re.compile(r"(?:^|/)(?:tests?|__tests__|spec|specs|e2e|fixtures|testdata|mocks?|__mocks__)/"
                  r"|(?:^|/)test_[^/]*$|[._-](?:test|spec)\.[a-z]+$|_test\.[a-z]+$|(?:^|/)conftest\.py$", re.I)
VERB = r"(?:get|post|put|patch|delete|all|route|handle|HandleFunc|Handle|GET|POST|PUT|PATCH|DELETE)"
SIGNALS = (
    ("endpoint", re.compile(
        r"\b(?:app|router|routes?|server|api|bp|blueprint|mux|fastify|hono|r|e|g|group)\." + VERB + r"\s*\(\s*['\"`]/"
        r"|@(?:\w+\.)?(?:get|post|put|patch|delete|route)\s*\(\s*['\"]/|@(?:api_view|action)\s*\("
        r"|@(?:Get|Post|Put|Patch|Delete|Request)Mapping\b|@(?:Rest)?Controller\b|@(?:Get|Post|Put|Patch|Delete)\s*\("
        r"|\bexport\s+(?:async\s+)?(?:function|const)\s+(?:GET|POST|PUT|PATCH|DELETE)\b"
        r"|\bhttp\.Handle(?:Func)?\s*\(|\bdefineEventHandler\s*\(|\bre_path\s*\(|\burlpatterns\b")),
    ("query", re.compile(
        r"\bSELECT\b.{1,200}\bFROM\b|\bINSERT\s+INTO\b|\bUPDATE\s+[\w.\"`]+\s+SET\b|\bDELETE\s+FROM\b"
        r"|\.select\(.{0,200}\.from\(|\$(?:query|execute)Raw(?:Unsafe)?\b|\bsql`"
        r"|\b(?:cursor|conn|connection|db|pool|client|tx|knex|sequelize)\.(?:execute|executemany|query|raw|exec|prepare)\s*\(")),
    ("auth", re.compile(
        r"\b(?:jwt|jsonwebtoken|bcrypt|argon2|scrypt|passport|oauth2?|set-cookie|setCookie|httpOnly|sameSite"
        r"|req(?:uest)?\.session|session\[|cookies\(\)|getServerSession|auth\(\)|currentUser|is_?admin|is_?superuser"
        r"|has_?(?:role|permission)|login_required|permission_classes|authenticate\w*|authorize\w*"
        r"|verify_?(?:token|password|signature)|check_?password|password_hash|hash_?password)\b", re.I)),
    ("exec", re.compile(
        r"\bshell\s*=\s*True\b|\bos\.(?:system|popen)\s*\(|\bchild_process\b|\bexecSync\s*\(|(?<![.\w])eval\s*\("
        r"|(?<![.\w])exec\s*\(|\bpickle\.loads?\s*\(|\byaml\.load\s*\((?![^)]*Loader)|\bdangerouslySetInnerHTML\b"
        r"|\.innerHTML\s*=|\bRuntime\.getRuntime\(\)\.exec\b|\bnew\s+Function\s*\(")),
)
COMMENT = re.compile(r"^\s*(?:#|//|\*|/\*|--|<!--)")
MAX = 40


def _scan(found, name, line, text):
    if not COMMENT.match(text):
        for kind, pattern in SIGNALS:
            if pattern.search(text):
                found.append((kind, name, line, text.strip()[:120]))
                break


def _code(name):
    return bool(name) and bool(CODE.search(name)) and not TEST.search(name)


def changed(root, base):
    """Files changed since `base`, committed or not, and the untracked ones git doesn't ignore; [] when git can't say."""
    code, out = gitq.run(root, "diff", "-z", "--name-only", base, "--", ".", ":!.sdlc")[:2]
    if code != 0:
        return [], []
    new = gitq.run(root, "ls-files", "-z", "--others", "--exclude-standard", "--", ".", ":!.sdlc")[1] or ""
    return [f for f in (out or "").split("\0") if f], [f for f in new.split("\0") if f]


def read(root, base):
    """[(kind, file, line number, text)] for the code lines added since `base`, a new untracked file included."""
    out = gitq.run(root, "diff", "--no-color", "--unified=0", "--no-ext-diff", base, "--", ".", ":!.sdlc")[1] or ""
    found, name, line = [], None, 0
    for row in out.split("\n"):
        if row.startswith("+++ "):
            name = row[6:] if row.startswith("+++ b/") and _code(row[6:]) else None
        elif row.startswith("@@"):
            m = re.search(r"\+(\d+)", row)
            line = int(m.group(1)) if m else 0
        elif row.startswith("+") and name:
            _scan(found, name, line, row[1:])
            line += 1
        if len(found) >= MAX:
            return found
    for name in changed(root, base)[1]:
        if not _code(name):
            continue
        try:
            with open(os.path.join(root, name), encoding="utf-8", errors="replace") as f:
                for line, text in enumerate(f.read(400000).split("\n"), 1):
                    _scan(found, name, line, text)
        except OSError:
            continue
        if len(found) >= MAX:
            break
    return found


AREAS = ("sensitive", "migrations")


def area_paths(root, base):
    """The changed paths in `areas.sensitive` or `areas.migrations`: the plugin's globs plus any the repo's config
    adds (config is agent-writable: it can add an area, never take one away)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import globmatch  # noqa: PLC0415  (hooks/: a committed glob can't stall it)
    import scaffold  # noqa: PLC0415
    import sdlc_scopes  # noqa: PLC0415
    plugin = scaffold.effective_config({}).get("areas", {})
    cfg, _ = sdlc_scopes.repo_config(root, missing=None)
    own = cfg.get("areas") if isinstance(cfg, dict) and isinstance(cfg.get("areas"), dict) else {}
    globs = [g for a in AREAS for src in (plugin, own) for g in (src.get(a) or []) if isinstance(g, str)]
    tracked, new = changed(root, base)
    return [f for f in tracked + new if any(globmatch.glob_match(g, f) for g in globs)]


def fired(root, base, high=False):
    """Why a security review fires, from what a script can read, or None: `Risk: high`, a changed path in a
    sensitive or migration area, or added code of one of the four kinds."""
    # the rating is the agent's own, written at intake: say where it is, and what in the diff fires too, so a
    # refusal gives something to look at (3.35.0 smoke: "Risk: high" alone)
    rated = "`Risk: high` in the state file (rated when the change was sized)" if high else None
    base = (base or "").strip().strip("`").split()[0] if (base or "").strip() else ""
    if not re.fullmatch(r"[0-9a-fA-F]{7,40}", base) or gitq.run(root, "cat-file", "-e", base + "^{commit}")[0] != 0:
        return rated
    paths = area_paths(root, base)
    found = [] if paths else read(root, base)
    seen = f"a sensitive or migration area: {', '.join(paths[:3])}" if paths else \
        f"the change adds {summary(found)}" if found else None
    return f"{rated}; {seen}" if rated and seen else rated or seen


def summary(found):
    """One phrase for a gate's message: the kinds, each with its first place."""
    first = {}
    for kind, name, line, _ in found:
        first.setdefault(kind, f"{name}:{line}")
    return ", ".join(f"{kind} ({where})" for kind, where in first.items())


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--root", default=".")
    p.add_argument("base")
    a = p.parse_args()
    root = os.path.abspath(a.root)
    for name in area_paths(root, a.base):
        print(f"area  {name}")
    for kind, name, line, text in read(root, a.base):
        print(f"{kind}  {name}:{line}  {text}")


if __name__ == "__main__":
    main()
