"""Pairwise judging (BENCH-07, full tier): the candidate's run against the previous release's, one pair at a time.

Each pair is the `candidate` and `previous` run of one feature and round. Both diffs are normalised first, so a judge
can't tell the versions apart by their habits: test files renamed `test_1.<ext>`… in sorted order, comments stripped,
AC, finding and round ids, dated feature slugs and the arm words removed. The A/B order is drawn per pair from the
seed and recorded. Each judge (a model through `claude -p`, no plugin) answers one forced choice per pair; one line per
(pair, judge) goes to `judgments.jsonl`. `summarise` gives each judge's wins, Cohen's kappa between the two judges and
an exact sign test on the pairs they agree on, and makes no call below kappa 0.6.
"""
import difflib
import json
import math
import os
import random
import re
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor

from bench.runner import append_jsonl, read_jsonl

KAPPA_MIN = 0.6
ALPHA = 0.05
SKIP_DIRS = (".sdlc", ".claude")
SKIP_NAMES = {"CLAUDE.md", "pnpm-lock.yaml", "package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "bun.lock",
              "bun.lockb", "poetry.lock", "Pipfile.lock", "uv.lock", "Cargo.lock", "go.sum", "composer.lock",
              "Gemfile.lock"}
SLASH_COMMENTS = {"ts", "tsx", "mts", "cts", "js", "jsx", "mjs", "cjs", "java", "c", "h", "cc", "cpp", "hpp", "cs",
                  "go", "rs", "swift", "kt", "scala", "dart", "php", "css", "scss", "less"}
HASH_COMMENTS = {"py", "sh", "bash", "zsh", "rb", "pl", "r", "yaml", "yml", "toml", "ps1"}
TEST_DIRS = {"test", "tests", "__tests__", "spec"}
TEST_NAME = re.compile(r"^test_.+|.+_test\.[^.]+$|.+\.(test|spec)\.[^.]+$")
SCRUB = [
    re.compile(r"\b\d{4}-\d{2}-\d{2}-[A-Za-z0-9][A-Za-z0-9-]*"),   # dated feature slugs
    re.compile(r"\bAC-\d+\b"),                                       # acceptance criteria
    re.compile(r"\bR\d+-[A-Z]+\d+\b"),                               # review findings (R1-C3)
    re.compile(r"\b[CHML]\d+\b"),                                    # findings by severity (H1)
    re.compile(r"\bround \d+\b", re.I),
    re.compile(r"\br\d+\b", re.I),
    re.compile(r"\b(sdlc|vanilla|candidate|previous)\b", re.I),
]
IMPORT_LINE = re.compile(r"^\s*(import\b|export\b.*\bfrom\b|from\s+\S+\s+import\b)|\brequire\(")
PROMPT = """Two independent attempts at the same change request to one code repository follow. Each is a unified diff \
against the same starting code. Comments were removed and test files renamed in both, so judge only the code and the \
tests.

Request:
{request}

Pick the better attempt: the one that does what the request asks, correctly and completely, with tests that would \
catch a wrong implementation, without changes the request did not ask for, and clearly written. You must pick one; \
a tie is not allowed.

Reply with only a JSON object and nothing else: {{"winner": "A" or "B", "reason": "one sentence"}}

=== Attempt A ===
{a}
=== Attempt B ===
{b}
=== End ===
"""


class JudgeError(ValueError):
    """The run area can't be judged (no runs.jsonl, a git failure); the message says what."""


def _git(repo, *args, env=None):
    p = subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=repo, capture_output=True, env=env)
    if p.returncode != 0:
        raise JudgeError(f"git {' '.join(args)} in {repo}: {p.stderr.decode('utf-8', 'replace').strip()}")
    return p.stdout


def _skipped(path):
    parts = path.split("/")
    return parts[0] in SKIP_DIRS or parts[-1] in SKIP_NAMES


def changed_files(repo, base):
    """[(path, old text or None, new text or None)]: base against the work tree, committed or not, untracked
    included (git-ignored files left out), minus the process folders, CLAUDE.md, lockfiles and binary files."""
    fd, index = tempfile.mkstemp(prefix="bench-judge-index-")
    os.close(fd)
    os.remove(index)  # git writes a fresh index there: the run's own index is left alone
    try:
        env = dict(os.environ, GIT_INDEX_FILE=index)
        _git(repo, "add", "-A", env=env)
        out = _git(repo, "diff", "--cached", "--name-only", "--no-renames", "-z", base, env=env)
    finally:
        if os.path.exists(index):
            os.remove(index)
    files = []
    for path in sorted(p for p in out.decode("utf-8", "replace").split("\0") if p):
        if _skipped(path):
            continue
        old = subprocess.run(["git", "show", f"{base}:{path}"], cwd=repo, capture_output=True)
        old = old.stdout if old.returncode == 0 else None
        full = os.path.join(repo, *path.split("/"))
        new = None
        if os.path.isfile(full):
            with open(full, "rb") as f:
                new = f.read()
        if any(b is not None and b"\0" in b for b in (old, new)):
            continue
        files.append((path, None if old is None else old.decode("utf-8", "replace"),
                      None if new is None else new.decode("utf-8", "replace")))
    return files


def is_test(path):
    parts = path.split("/")
    return bool(TEST_NAME.match(parts[-1])) or any(p in TEST_DIRS for p in parts[:-1])


def _ext(path):
    name = path.rsplit("/", 1)[-1]
    return name.rsplit(".", 1)[1].lower() if "." in name else ""


def strip_comments(text, ext):
    """`//` and `/* */` (C-like files) or `#` (scripts, YAML, TOML) removed outside strings; a line left empty by it
    is dropped, trailing blanks trimmed. Other files are returned as they are."""
    slash, hash_ = ext in SLASH_COMMENTS, ext in HASH_COMMENTS
    if not (slash or hash_):
        return text
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if hash_ and text.startswith(("'''", '"""'), i):
            end = text.find(text[i:i + 3], i + 3)
            end = n if end < 0 else end + 3
            out.append(text[i:end])
            i = end
        elif c in "'\"" or (slash and c == "`"):
            j = i + 1
            while j < n and text[j] != c and not (text[j] == "\n" and c != "`"):
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif (slash and text.startswith("//", i)) or (hash_ and c == "#"):
            while i < n and text[i] != "\n":
                i += 1
        elif slash and text.startswith("/*", i):
            end = text.find("*/", i + 2)
            end = n if end < 0 else end + 2
            out.append("\n" * text.count("\n", i, end))  # keep the line count, so empty lines can be told apart
            i = end
        else:
            out.append(c)
            i += 1
    kept = []
    for orig, line in zip(text.split("\n"), "".join(out).split("\n")):
        line = line.rstrip()
        if line or not orig.strip():
            kept.append(line)
    return "\n".join(kept)


def scrub(text):
    """AC, finding and round ids, dated feature slugs and the words sdlc/vanilla/candidate/previous removed."""
    for pat in SCRUB:
        text = pat.sub("", text)
    return text


def _stem(path):
    name = path.rsplit("/", 1)[-1]
    return name.rsplit(".", 1)[0] if "." in name else name


def normalise(files):
    """One side's changed files as a normalised unified diff (see the module's docstring)."""
    tests = sorted(p for p, _, _ in files if is_test(p))
    renamed = {}
    for k, p in enumerate(tests, 1):
        folder = p.rsplit("/", 1)[0] + "/" if "/" in p else ""
        ext = _ext(p)
        renamed[p] = f"{folder}test_{k}" + (f".{ext}" if ext else "")
    stems = sorted(((_stem(p), _stem(q)) for p, q in renamed.items()), key=lambda s: -len(s[0]))

    def clean(text, ext):
        if text is None:
            return None
        lines = strip_comments(text, ext).split("\n")
        for i, line in enumerate(lines):
            if IMPORT_LINE.search(line):
                for old, new in stems:
                    line = re.sub(r"(?<![\w.-])" + re.escape(old) + r"(?![\w-])", new, line)
                lines[i] = line
        return scrub("\n".join(lines))

    chunks = []
    for path, old, new in sorted(files, key=lambda f: renamed.get(f[0], f[0])):
        shown = scrub(renamed.get(path, path))
        ext = _ext(path)
        a, b = clean(old, ext), clean(new, ext)
        if a == b:
            continue
        chunks.extend(difflib.unified_diff(
            [] if a is None else a.splitlines(), [] if b is None else b.splitlines(),
            "/dev/null" if a is None else f"a/{shown}", "/dev/null" if b is None else f"b/{shown}", lineterm=""))
    return "\n".join(chunks) if chunks else "(no changes)"


def ab_order(seed, pair):
    """("candidate", "previous") or the reverse: which arm is shown as A, the same for the same seed and pair."""
    return ("candidate", "previous") if random.Random(f"{seed}:{pair}").random() < 0.5 else ("previous", "candidate")


def pairs(runs):
    """([pair], [skip]) from runs.jsonl's records: each candidate run with the previous run of its feature and round.
    A pair whose either side is missing or not `finished` is a skip, with the reason."""
    latest = {}
    for r in runs:
        latest[(r.get("feature"), r.get("round"), r.get("arm"))] = r
    out, skips = [], []
    for (feat, rnd, arm), cand in sorted(latest.items(), key=lambda kv: (str(kv[0][0]), kv[0][1] or 0)):
        if arm != "candidate":
            continue
        pid = f"{feat}.r{rnd}"
        prev = latest.get((feat, rnd, "previous"))
        why = [f"{name} {'missing' if r is None else r.get('outcome')}"
               for name, r in (("candidate", cand), ("previous", prev)) if r is None or r.get("outcome") != "finished"]
        if why:
            skips.append({"pair": pid, "feature": feat, "round": rnd, "skipped": ", ".join(why)})
        else:
            out.append({"pair": pid, "feature": feat, "round": rnd, "candidate": cand, "previous": prev})
    return out, skips


def packet(pair, request, seed):
    a, b = ab_order(seed, pair["pair"])
    diffs = {arm: normalise(changed_files(pair[arm]["repo"], pair[arm]["base"])) for arm in (a, b)}
    return a, b, PROMPT.format(request=request, a=diffs[a], b=diffs[b])


def parse_verdict(text):
    """"A", "B" or None from the judge's reply, and its reason."""
    for m in re.finditer(r"\{[^{}]*\}", text or ""):
        try:
            obj = json.loads(m.group(0))
        except ValueError:
            continue
        w = str(obj.get("winner", "")).strip().upper() if isinstance(obj, dict) else ""
        if w in ("A", "B"):
            return w, str(obj.get("reason", ""))
    return None, None


def ask(claude, model, prompt, cwd, timeout):
    """One forced choice through `claude -p`, the prompt on stdin. Returns (winner, reason, cost, error)."""
    argv = ([sys.executable, claude] if claude.endswith(".py") else [claude]) + \
        ["-p", "--model", model, "--output-format", "json"]
    try:
        p = subprocess.run(argv, input=prompt.encode("utf-8"), cwd=cwd, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, None, None, "timeout"
    except OSError as e:
        return None, None, None, f"could not start {claude}: {e}"
    try:
        res = json.loads(p.stdout.decode("utf-8", "replace"))
    except ValueError:
        res = None
    if not isinstance(res, dict):
        return None, None, None, f"no JSON result (exit {p.returncode}): {p.stderr.decode('utf-8', 'replace')[-300:]}"
    winner, reason = parse_verdict(res.get("result"))
    error = None if winner else f"no verdict in: {str(res.get('result'))[:300]}"
    return winner, reason, res.get("total_cost_usd"), error


def judge_area(out, requests, judges, seed=0, claude="claude", yes=False, jobs=2, timeout=600, log=print):
    """Judge every pending (pair, judge) of the run area `out`. Returns the number of calls pending (and, with `yes`,
    made). `requests` maps a feature name to its request text."""
    runs_path = os.path.join(out, "runs.jsonl")
    if not os.path.isfile(runs_path):
        raise JudgeError(f"no runs.jsonl in {out}: run the schedule first")
    path = os.path.join(out, "judgments.jsonl")
    todo, skips = pairs(read_jsonl(runs_path))
    rows = read_jsonl(path)
    done = {(r.get("pair"), r.get("judge")) for r in rows if r.get("winner") in ("A", "B")}
    calls = [(p, j) for p in todo for j in judges if (p["pair"], j) not in done]
    log(f"{len(calls)} judge calls ({len(todo)} pairs x {len(judges)} judges, {len(todo) * len(judges) - len(calls)} "
        f"already recorded); {len(skips)} pairs skipped" + "".join(f"\n  skip {s['pair']}: {s['skipped']}"
                                                                    for s in skips))
    if not yes:
        log("Nothing started: pass --yes to ask the judges (each call costs money).")
        return len(calls)
    missing = sorted({p["feature"] for p, _ in calls} - set(requests))
    if missing:
        raise JudgeError(f"no request for feature(s) {', '.join(missing)}: pass --features-dir")
    recorded_skips = {r.get("pair") for r in rows if r.get("skipped")}
    for s in skips:
        if s["pair"] not in recorded_skips:
            append_jsonl(path, s)
    work = os.path.join(out, "judge")
    os.makedirs(os.path.join(work, "packets"), exist_ok=True)
    packets, lock = {}, threading.Lock()
    for p in {c[0]["pair"]: c[0] for c in calls}.values():
        a, b, prompt = packet(p, requests[p["feature"]], seed)
        with open(os.path.join(work, "packets", f"{p['pair']}.txt"), "w", encoding="utf-8") as f:
            f.write(prompt)  # what the judges saw, to check the blinding by eye
        packets[p["pair"]] = (a, b, prompt)

    def one(call):
        p, j = call
        a, b, prompt = packets[p["pair"]]
        winner, reason, cost, error = ask(claude, j, prompt, work, timeout)
        row = {"pair": p["pair"], "feature": p["feature"], "round": p["round"], "judge": j, "seed": seed, "a": a,
               "b": b, "candidate_id": p["candidate"].get("id"), "previous_id": p["previous"].get("id"),
               "winner": winner, "winner_arm": {"A": a, "B": b}.get(winner), "reason": reason, "cost": cost,
               "error": error}
        with lock:
            append_jsonl(path, row)
        log(f"{p['pair']} {j}: " + (f"{winner} ({row['winner_arm']})" if winner else f"no verdict, {error}"))

    with ThreadPoolExecutor(max(1, jobs)) as ex:
        list(ex.map(one, calls))
    return len(calls)


def _sign_test(k, n):
    if n == 0:
        return None
    tail = sum(math.comb(n, i) for i in range(min(k, n - k) + 1))
    return min(1.0, 2 * tail / 2 ** n)


def _kappa(x, y):
    n = len(x)
    if n == 0:
        return None
    po = sum(a == b for a, b in zip(x, y)) / n
    px, py = sum(x) / n, sum(y) / n
    pe = px * py + (1 - px) * (1 - py)
    if pe == 1:
        return 1.0 if po == 1 else None  # both judges gave one answer throughout: agreement is total
    return (po - pe) / (1 - pe)


def summarise(judgments):
    """{pairs, skipped, per_judge: {judge: {candidate_wins, previous_wins}}, kappa, sign_test_p, call}.

    The last readable verdict per (pair, judge) counts. kappa is Cohen's between the two judges on candidate-wins,
    over the pairs both judged (None unless exactly two judges); sign_test_p is an exact two-sided binomial test on the
    pairs they agree on. call: "candidate better" or "previous better" when kappa >= 0.6 and p < 0.05, else "no call".
    """
    verdict, skipped = {}, set()
    for r in judgments:
        if r.get("skipped"):
            skipped.add(r.get("pair"))
        elif r.get("winner_arm") in ("candidate", "previous"):
            verdict[(r.get("pair"), r.get("judge"))] = r["winner_arm"] == "candidate"
    judged = {p for p, _ in verdict}
    per_judge = {}
    for (_, j), cand in sorted(verdict.items(), key=lambda kv: str(kv[0][1])):
        w = per_judge.setdefault(j, {"candidate_wins": 0, "previous_wins": 0})
        w["candidate_wins" if cand else "previous_wins"] += 1
    kappa = p_value = None
    judges = sorted(per_judge)
    if len(judges) == 2:
        both = sorted(p for p in judged if (p, judges[0]) in verdict and (p, judges[1]) in verdict)
        x = [verdict[(p, judges[0])] for p in both]
        y = [verdict[(p, judges[1])] for p in both]
        kappa = _kappa(x, y)
        agreed = [a for a, b in zip(x, y) if a == b]
        p_value = _sign_test(sum(agreed), len(agreed))
    call = "no call"
    if judged and kappa is not None and kappa >= KAPPA_MIN and p_value is not None and p_value < ALPHA:
        agreed_cand = sum(1 for p in judged if verdict.get((p, judges[0])) is True and verdict.get((p, judges[1])))
        agreed_prev = sum(1 for p in judged if verdict.get((p, judges[0])) is False
                          and verdict.get((p, judges[1])) is False)
        call = "candidate better" if agreed_cand > agreed_prev else "previous better"
    return {"pairs": len(judged), "skipped": len(skipped - judged), "per_judge": per_judge, "kappa": kappa,
            "sign_test_p": p_value, "call": call}
