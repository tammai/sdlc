#!/usr/bin/env python3
"""sdlc code health: the facts a whole-codebase audit starts from, for /sdlc:code-health (commands/code-health.md).

Sorts the files in scope into four lanes (code, tests, ci, knowledge), sizes each (estimated tokens = chars/4),
plans one auditor agent per chunk (capped, so the user sees the cost before any agent runs), and finds what a
script finds for free: blocks of lines repeated across files (an agent sees only its chunk, so logic copied between
folders would be missed) and paths named in knowledge files that no longer exist. Also reads the team's dismissed
findings (.sdlc/code-health-ignore.md) and names the last report, so a run can say what's new and what's gone.
Read-only; never reads a file through a link that leads out of the repo.
Usage: python3 code_health.py [path …] [--root DIR] [--format json|md] [--chunk-tokens N] [--max-agents N]
Stdlib only, Python 3.9+.
"""
import argparse
import datetime
import fnmatch
import json
import os
import re
import stat
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scaffold  # noqa: E402  (it puts hooks/ on the path too)
import gitq  # noqa: E402  (hooks/: the one way to run git)

SKIP_DIRS = {".git", "node_modules", "vendor", "dist", "build", ".venv", "venv", "target", "__pycache__", ".next"}
MAX_BYTES = 1_000_000
WINDOW = 6  # repeated lines below this are too common to be worth a lead
MAX_PLACES = 10  # a block in more places than this is boilerplate (licence headers), not copied logic
MAX_DUPLICATES = 50
MAX_DUP_LINES = 2_000_000  # past this the duplicate index would need gigabytes: the agents look on their own
MAX_STALE = 100
MAX_LINKS = 10_000
MAX_IGNORE_CHECKS = 50  # one git call each, only when git refuses a batch
IGNORE_FILE = ".sdlc/code-health-ignore.md"
REPORTS = ".sdlc/.work/code-health"

CI_FILES = {".gitlab-ci.yml", "azure-pipelines.yml", "Jenkinsfile", "bitbucket-pipelines.yml"}
BUILD_FILES = {"package.json", "Makefile", "tox.ini", "noxfile.py", "pyproject.toml", "Taskfile.yml", "justfile"}
LINT_FILES = ("eslint.config.*", ".eslintrc*", "ruff.toml", ".ruff.toml", "tsconfig*.json", "mypy.ini", ".flake8",
              "setup.cfg", ".prettierrc*", "biome.json", ".golangci.yml", ".golangci.yaml", ".rubocop.yml",
              "pyproject.toml")
SDLC_RECORDS = {".sdlc/todo.md", ".sdlc/recurring-defects.md", ".sdlc/baseline.md", ".sdlc/constitution.md"}
TEST_DIRS = {"test", "tests", "__tests__", "spec", "specs", "e2e"}
TEST_NAMES = ("test_*.py", "*_test.py", "*_test.go", "*.test.*", "*.spec.*", "*Test.java", "*Tests.cs", "*_spec.rb",
              "conftest.py", "pytest.ini", "jest.config.*", "vitest.config.*", "playwright.config.*", "karma.conf.*",
              ".mocharc*")
CODE_EXT = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".vue", ".svelte", ".rs", ".go", ".c", ".h", ".cc",
            ".cpp", ".hpp", ".java", ".kt", ".kts", ".cs", ".php", ".swift", ".lua", ".rb", ".dart", ".scala", ".ex",
            ".exs", ".sql", ".sh", ".ps1", ".m"}


def match(name, patterns):
    return any(fnmatch.fnmatch(name, p) for p in patterns)


def lanes_of(rel):
    """The lanes a repo file belongs to: a build file CI calls into is read by ci as well as its own lane."""
    name = os.path.basename(rel)
    parts = rel.split("/")
    out = []
    if rel.startswith(".github/workflows/") or rel.startswith(".circleci/") or rel in CI_FILES or name in BUILD_FILES:
        out.append("ci")
    if (name in ("CLAUDE.md", "AGENTS.md") or name.upper().startswith("README") or rel in SDLC_RECORDS
            or rel.startswith((".claude/rules/", "knowledge/", ".cursor/rules/"))
            or rel == ".github/copilot-instructions.md" or (rel.startswith("docs/") and rel.endswith(".md"))
            or match(name, LINT_FILES)):
        out.append("knowledge")
    if parts[0] == ".sdlc":
        return out
    if match(name, TEST_NAMES) or any(p in TEST_DIRS for p in parts[:-1]):
        if os.path.splitext(name)[1] in CODE_EXT or match(name, TEST_NAMES):
            out.append("tests")
    elif os.path.splitext(name)[1] in CODE_EXT:
        out.append("code")
    return out


def git(root, *args, stdin=None, timeout=60):
    """(exit code, stdout, stderr); exit -1 when git can't run. -z output keeps non-ASCII names unquoted."""
    return gitq.run(root, *args, input=stdin, timeout=timeout)


def list_files(root):
    """(files, git, git_error): git's tracked and unignored files when `root` is a repo's top, else a folder walk
    that skips dependency and build folders; git_error says why git wasn't used in what looks like a repo."""
    code, top, err = git(root, "rev-parse", "--show-toplevel", timeout=10)
    error = None
    if code == 0 and os.path.realpath(top.strip()) == os.path.realpath(root):
        code, out, err = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
        if code == 0:
            return sorted({f for f in out.split("\0") if f}), True, None
        error = err.strip() or f"git ls-files exited {code}"
    elif os.path.lexists(os.path.join(root, ".git")):
        error = err.strip() or f"git rev-parse exited {code}"
    files = []
    for d, dirs, names in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
        links = [x for x in dirs if os.path.islink(os.path.join(d, x))]  # git lists a folder link as a file too
        files += [os.path.relpath(os.path.join(d, n), root).replace(os.sep, "/") for n in names + links]
    return sorted(files), False, error


def repo_links(root):
    """Every file or folder in the repo that is a link, git-ignored or not (an agent's Read follows any of them),
    from a walk that skips only .git and never enters a linked folder; at most MAX_LINKS."""
    out = []
    for d, dirs, names in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x != ".git")
        for n in sorted(names) + dirs:
            if os.path.islink(os.path.join(d, n)):
                out.append(os.path.relpath(os.path.join(d, n), root).replace(os.sep, "/"))
                if len(out) >= MAX_LINKS:
                    return sorted(out)
    return sorted(out)


AGENT_LINKS = 200  # up to this many, agents get the links as they are; past it, grouped by folder


def agent_links(links):
    """The links as an agent's prompt carries them: the list itself up to AGENT_LINKS; past it, one entry per folder,
    `folder/{a,b}` (a lone link stays its path), so a repo with thousands of links doesn't fill every prompt."""
    if len(links) <= AGENT_LINKS:
        return list(links)
    by_folder = {}
    for link in links:
        folder, _, name = link.rpartition("/")
        by_folder.setdefault(folder, []).append(name)
    return [f"{folder + '/' if folder else ''}{names[0] if len(names) == 1 else '{' + ','.join(names) + '}'}"
            for folder, names in sorted(by_folder.items())]


def through_link(root, rel):
    """Whether `rel`, or a folder on the way to it, is a link: a place the command writes or reads by name must be
    none, since a link inside the repo still sends a write into another file (the code, say)."""
    parts = rel.split("/")
    return any(os.path.islink(os.path.join(root, *parts[:i])) for i in range(1, len(parts) + 1))


def read_text(root, rel):
    """(text, None), or (None, why) for a file linked out of the repo or into .git, one over 1 MB, or one that
    isn't text: the same rules on every file, whatever lane reads it."""
    if scaffold.link_problem(root, rel):
        return None, "a link out of the repo or into .git"
    full = os.path.join(root, rel)
    try:
        st = os.stat(full)
        if not stat.S_ISREG(st.st_mode):
            return None, "not a regular file"  # a FIFO would block the read for good
        if st.st_size > MAX_BYTES:
            return None, "over 1 MB"
        with open(full, "rb") as f:
            data = f.read(MAX_BYTES + 1)
    except OSError as e:
        return None, e.strerror or type(e).__name__
    if len(data) > MAX_BYTES:
        return None, "over 1 MB"
    if b"\0" in data[:8192]:
        return None, "not text"
    return data.decode("utf-8", errors="replace"), None


def chunks(files, sizes, budget):
    """Files in top-folder order, packed into chunks of at most `budget` tokens (one bigger file is a chunk of its
    own), so a chunk holds neighbouring files and every chunk but the last is close to full."""
    groups = {}
    for f in files:
        groups.setdefault(f.split("/")[0] if "/" in f else ".", []).append(f)
    out, cur, cur_tokens = [], [], 0
    for _, members in sorted(groups.items()):
        for f in members:
            if cur and cur_tokens + sizes[f] > budget:
                out.append(cur)
                cur, cur_tokens = [], 0
            cur.append(f)
            cur_tokens += sizes[f]
    return out + ([cur] if cur else [])


def tokens(n):
    return -(-n // 4)


def plan(lanes, sizes, budget, max_agents):
    per_lane = []
    for lane in ("code", "tests", "ci", "knowledge"):
        per_lane.append([{"lane": lane, "name": f"{lane}-{i + 1}",
                          "folders": sorted({f.split("/")[0] if "/" in f else "." for f in chunk}), "files": chunk,
                          "tokens": sum(sizes[f] for f in chunk)}
                         for i, chunk in enumerate(chunks(lanes[lane], sizes, budget))])
    # lanes take turns, so a cap cuts the biggest lane's tail rather than whole lanes
    agents = [a for turn in range(max(map(len, per_lane))) for lane in per_lane if turn < len(lane)
              for a in [lane[turn]]]
    capped = len(agents) > max_agents
    note = (f"{len(agents)} agents needed, more than {max_agents}: only the first {max_agents} are planned; narrow "
            "the run with /sdlc:code-health <path> … and run the rest separately") if capped else ""
    return {"agents": agents[:max_agents], "left_out": [a["name"] for a in agents[max_agents:]],
            "total_tokens": sum(a["tokens"] for a in agents[:max_agents]), "capped": capped, "note": note}


NOISE = re.compile(r"^[\s{}()\[\];,]*$")


def duplicate_leads(texts):
    """(leads, left out, skipped): the duplicate scan, or none when the text is past its line budget."""
    if sum(t.count("\n") + 1 for t in texts.values()) > MAX_DUP_LINES:
        return [], 0, True
    return (*duplicates(texts), False)


def duplicates(texts):
    """Runs of WINDOW+ identical lines (trimmed; blank and brace-only lines dropped) in two or more places, one lead
    per block naming every place, largest first. The index holds a hash per window, not its text, so memory stays
    near the text's own size, and positions only for a window seen twice or more; a collision is caught by comparing
    the lines themselves."""
    norm = {f: [(i + 1, line.strip()) for i, line in enumerate(t.splitlines()) if not NOISE.match(line)]
            for f, t in texts.items()}
    words = {f: [t for _, t in lines] for f, lines in norm.items()}
    # Two passes: count each window's hash, then keep positions only for windows seen more than once (most are
    # unique), so the index holds a count per window and a list only for the few repeated ones
    seen = {}
    for lines in words.values():
        for i in range(len(lines) - WINDOW + 1):
            h = hash(tuple(lines[i:i + WINDOW]))
            seen[h] = seen.get(h, 0) + 1
    index = {}
    for f, lines in words.items():
        for i in range(len(lines) - WINDOW + 1):
            h = hash(tuple(lines[i:i + WINDOW]))
            if 2 <= seen[h] <= MAX_PLACES:
                index.setdefault(h, []).append((f, i))
    del seen
    pairs = {}
    for places in index.values():
        if not 2 <= len(places) <= MAX_PLACES:
            continue
        for a in range(len(places)):
            for b in range(a + 1, len(places)):
                (fa, ia), (fb, ib) = places[a], places[b]
                if fa == fb and abs(ia - ib) < WINDOW or words[fa][ia:ia + WINDOW] != words[fb][ib:ib + WINDOW]:
                    continue
                pairs.setdefault((fa, fb), set()).add((ia, ib))
    blocks = {}
    for (fa, fb), starts in pairs.items():
        for ia, ib in sorted(starts):
            if (ia - 1, ib - 1) in starts:
                continue  # inside a run already counted from its start
            k = 1
            while (ia + k, ib + k) in starts:
                k += 1
            n = k + WINDOW - 1
            places = blocks.setdefault(tuple(words[fa][ia:ia + n]), set())
            places.add((fa, norm[fa][ia][0], norm[fa][ia + n - 1][0]))
            places.add((fb, norm[fb][ib][0], norm[fb][ib + n - 1][0]))
    leads = [{"lines": len(block), "places": [{"file": f, "start": a, "end": b} for f, a, b in sorted(places)]}
             for block, places in blocks.items()]
    leads.sort(key=lambda d: (-d["lines"], d["places"][0]["file"], d["places"][0]["start"]))
    return leads[:MAX_DUPLICATES], max(0, len(leads) - MAX_DUPLICATES)


BACKTICK = re.compile(r"`([^`\n]+)`")
LINK = re.compile(r"\]\(\s*(<[^>\n]*>|[^)\s]+)")
PATHLIKE = re.compile(r"^[\w.\-/]+$")


def candidates(line):
    """(ref, relative_to_file): paths a knowledge line names, in backticks (with a folder) or as a Markdown link."""
    for m in BACKTICK.finditer(line):
        ref = re.sub(r":\d+(-\d+)?$", "", m.group(1).strip()).rstrip("/")
        if "/" in ref and PATHLIKE.match(ref) and not ref.startswith(("/", "~")):
            yield ref, False
    for m in LINK.finditer(line):
        ref = m.group(1)[1:-1] if m.group(1).startswith("<") else m.group(1)
        ref = ref.split("#", 1)[0]
        if ref and "://" not in ref and not ref.startswith(("mailto:", "/", "~")) and PATHLIKE.match(ref):
            yield ref, True


def stale_refs(root, texts, knowledge, in_git):
    leads = []
    for f in knowledge:
        if f not in texts or not f.endswith(".md"):
            continue
        base = os.path.dirname(f)
        for n, line in enumerate(texts[f].splitlines(), 1):
            for ref, relative in candidates(line):
                tries = [os.path.join(base, ref)] if relative else [ref, os.path.join(base, ref)]
                tries = [os.path.normpath(t).replace(os.sep, "/") for t in tries]
                # by the text first, then no link on the way: every stat below stays inside the repo (a lead never
                # tells whether a folder outside it exists)
                inside = [t for t in tries if t != ".." and not t.startswith("../") and not os.path.isabs(t)
                          and not re.match(r"[A-Za-z]:", t)  # a drive-relative `C:x` isn't isabs on Windows
                          and not through_link(root, t) and scaffold.inside_repo(root, t)]
                if not relative:  # a path in backticks may name another repo's file: only a real folder's counts
                    inside = [t for t in inside if os.path.isdir(os.path.join(root, os.path.dirname(t)))]
                if inside and not any(os.path.lexists(os.path.join(root, t)) for t in inside):
                    leads.append({"file": f, "line": n, "ref": ref.rstrip("/"),
                                  "path": inside[0].replace(os.sep, "/")})
    ignored = git_ignored(root, sorted({d["path"] for d in leads})) if in_git else set()
    leads = [{k: d[k] for k in ("file", "line", "ref")} for d in leads if d["path"] not in ignored]
    return leads[:MAX_STALE], max(0, len(leads) - MAX_STALE)


def git_ignored(root, paths):
    """The paths git would ignore: a local or generated file (settings.local.json, .work/) is missing by design."""
    if not paths:
        return set()
    # git refuses a path beyond a link, failing the batch
    paths = [x for x in paths if x != ".." and not x.startswith("../") and not through_link(root, x)]
    code, out, _ = git(root, "check-ignore", "-z", "--no-index", "--stdin", stdin="\0".join(paths) + "\0",
                       timeout=30)
    if code in (0, 1):
        return {x for x in out.split("\0") if x}
    # one path git refuses fails the whole batch: ask one at a time, so the rest keep the filter
    return {x for x in paths[:MAX_IGNORE_CHECKS]
            if git(root, "check-ignore", "-q", "--no-index", "--", x, timeout=10)[0] == 0}


ENTRY = re.compile(r"^- (?P<area>[^·]+?) · (?P<path>[^·]+?) · (?P<title>.+?) — (?P<reason>.+?) "
                   r"\((?P<date>\d{4}-\d{2}-\d{2})\)\s*$")


def ignore_entries(root, not_read):
    entries, skipped = [], []
    if not os.path.lexists(os.path.join(root, IGNORE_FILE)):
        return {"file": None, "entries": entries, "skipped": skipped}
    text, why = (None, "a link, or under one") if through_link(root, IGNORE_FILE) else read_text(root, IGNORE_FILE)
    if text is None:
        not_read.append({"file": IGNORE_FILE, "why": why})
        return {"file": IGNORE_FILE, "entries": entries, "skipped": skipped}
    for n, line in enumerate(text.splitlines(), 1):
        if not line.startswith("- "):
            continue
        m = ENTRY.match(line)
        if m:
            entries.append(m.groupdict())
        else:
            skipped.append({"line": n, "text": line})
    return {"file": IGNORE_FILE, "entries": entries, "skipped": skipped}


def report_order(name):
    """Sort key: by day; on a day, the names from before reports carried a time (`<day>.md`, `<day>-2.md`) first, in
    run order, then `<day>-<HHMMSS>[-n].md` by time. By name alone, never mtime (a checkout gives them all one)."""
    m = re.match(r"^(\d{4}-\d{2}-\d{2})(?:-(\d{6}))?(?:-(\d+))?\.md$", name)
    if not m:
        return (name[:10], -1, name, 0)  # a hand-named file sorts before the day's runs, never "last"
    day, time_, n = m.group(1), m.group(2), int(m.group(3) or 1)
    return (day, 1, time_, n) if time_ else (day, 0, "", n)


def last_report(root):
    """The newest report the command may read: never one linked out of the repo, nor one in a linked-out folder."""
    if through_link(root, REPORTS) or not os.path.isdir(os.path.join(root, REPORTS)):
        return None
    try:
        names = os.listdir(os.path.join(root, REPORTS))
    except OSError:
        return None
    names = [n for n in names if re.match(r"^\d{4}-\d{2}-\d{2}.*\.md$", n)
             and not os.path.islink(os.path.join(root, REPORTS, n)) and os.path.isfile(os.path.join(root, REPORTS, n))]
    names.sort(key=report_order)
    return f"{REPORTS}/{names[-1]}" if names else None


def writes(root):
    """Where the command writes: this run's report (a name nothing holds yet, not even a dangling link) and the
    ignore file, and why each it may not use is refused (a link, or under one, wherever it leads). The command
    writes nothing refused."""
    refused = {rel: f"{rel} is a link, or under one: replace it with a plain file or folder"
               for rel in (REPORTS, IGNORE_FILE) if through_link(root, rel)}
    if REPORTS not in refused and os.path.lexists(os.path.join(root, REPORTS)) and \
            not os.path.isdir(os.path.join(root, REPORTS)):
        refused[REPORTS] = f"{REPORTS} is a file, not a folder"
    report = None
    if REPORTS not in refused:
        stamp = datetime.datetime.now().strftime("%Y-%m-%d-%H%M%S")  # a time too: two runs a day never share a name
        names = (f"{stamp}.md" if n == 1 else f"{stamp}-{n}.md" for n in range(1, 1000))
        report = next((f"{REPORTS}/{n}" for n in names if not os.path.lexists(os.path.join(root, REPORTS, n))), None)
    return {"report": report, "report_dir": REPORTS, "ignore_file": IGNORE_FILE, "refused": refused}


def scope(root, paths):
    """Repo-relative folders or files to keep, or SystemExit(2) naming a path outside the repo or missing."""
    out = []
    for p in paths:
        try:
            rel = os.path.relpath(os.path.join(root, p), root).replace(os.sep, "/")
        except ValueError:  # another drive
            rel = ".."
        if rel == ".." or rel.startswith("../") or not scaffold.inside_repo(root, rel) or \
                scaffold.git_internal(rel, root):
            print(f"not run: {p} is outside the repo, or a link out of it; name a path inside the repo")
            raise SystemExit(2)
        if through_link(root, rel):
            print(f"not run: {p} is a link; name the folder it points to")
            raise SystemExit(2)
        if not os.path.exists(os.path.join(root, rel)):
            print(f"not run: {p} doesn't exist in the repo")
            raise SystemExit(2)
        out.append("" if rel == "." else rel)
    return out


def scan(root, paths, budget, max_agents):
    keep = scope(root, paths)
    files, in_git, git_error = list_files(root)
    links = repo_links(root)
    if keep and "" not in keep:
        files = [f for f in files if any(f == k or f.startswith(k + "/") for k in keep)]
    lanes = {lane: [] for lane in ("code", "tests", "ci", "knowledge")}
    texts, sizes, not_read = {}, {}, []
    for f in files:
        wanted = lanes_of(f)
        if not wanted or not os.path.lexists(os.path.join(root, f)):
            continue
        text, why = read_text(root, f)
        if text is None:
            not_read.append({"file": f, "why": why})
            continue
        texts[f] = text
        sizes[f] = tokens(len(text.encode("utf-8")))
        for lane in wanted:
            lanes[lane].append(f)
    summary = {}
    for lane, members in lanes.items():
        size = sum(len(texts[f].encode("utf-8")) for f in members)
        summary[lane] = {"files": members, "count": len(members), "bytes": size, "tokens": tokens(size)}
    dups, more, dups_skipped = duplicate_leads({f: texts[f] for f in sorted(texts)})
    stale, stale_more = stale_refs(root, texts, lanes["knowledge"], in_git)
    return {"root": root, "git": in_git, "git_error": git_error, "scope": paths or ["."], "lanes": summary,
            "plan": plan(lanes, sizes, budget, max_agents), "duplicates": dups, "duplicates_left_out": more,
            "duplicates_skipped": dups_skipped, "stale_refs": stale, "stale_refs_left_out": stale_more,
            "not_read": not_read, "ignore": ignore_entries(root, not_read), "last_report": last_report(root),
            "links": links, "agent_links": agent_links(links), "writes": writes(root)}


def to_markdown(r):
    lines = ["| Lane | Files | Est. tokens |", "|---|---|---|"]
    lines += [f"| {lane} | {v['count']} | {v['tokens']:,} |" for lane, v in r["lanes"].items()]
    p = r["plan"]
    lines += ["", f"**Agents planned:** {len(p['agents'])} · about {p['total_tokens']:,} tokens of files to read"]
    lines += [f"- {a['name']}: {', '.join(a['folders'])} ({len(a['files'])} files, {a['tokens']:,} tokens)"
              for a in p["agents"]]
    if p["capped"]:
        lines += ["", f"⚠️ {p['note']} (left out: {', '.join(p['left_out'])})"]
    lines += ["", f"**Leads:** {len(r['duplicates'])} duplicate blocks, {len(r['stale_refs'])} stale references",
              f"**Ignored findings:** {len(r['ignore']['entries'])}"
              + (f" ({len(r['ignore']['skipped'])} malformed lines skipped)" if r["ignore"]["skipped"] else ""),
              f"**Last report:** {r['last_report'] or 'none'}"]
    if r["duplicates_skipped"]:
        lines += [f"**Duplicate scan skipped:** over {MAX_DUP_LINES:,} lines; "
                  "the agents look for duplication on their own"]
    if r["writes"]["refused"]:
        lines += ["**Won't write:** " + ", ".join(f"{k} ({v})" for k, v in r["writes"]["refused"].items())]
    if r["git_error"]:
        lines += [f"**git failed, folder walked instead:** {r['git_error']}"]
    if r["not_read"]:
        lines += [f"**Not read:** " + ", ".join(f"{n['file']} ({n['why']})" for n in r["not_read"])]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--root", default=".")
    ap.add_argument("--format", choices=("json", "md"), default="json")
    ap.add_argument("--chunk-tokens", type=int, default=120_000)
    ap.add_argument("--max-agents", type=int, default=8)
    a = ap.parse_args(argv)
    if a.chunk_tokens < 1 or a.max_agents < 1:
        ap.error("--chunk-tokens and --max-agents take a positive number")
    root = os.path.realpath(a.root)
    if not os.path.isdir(root):
        print(f"not run: {a.root} isn't a folder")
        return 2
    report = scan(root, a.paths, a.chunk_tokens, a.max_agents)
    text = json.dumps(report, indent=1, ensure_ascii=False) if a.format == "json" else to_markdown(report)
    sys.stdout.buffer.write((text + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
