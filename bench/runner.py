"""Run the schedule: plugin versions exported, one set-up base repo per version, one headless claude run per cell.

Layout under the run area (`--out`):
  plugins/<ref>/            the plugin at that ref (git archive), loaded with --plugin-dir
  bases/<key>/repo          a feature repo, committed, and for sdlc arms set up once by that version
  runs/<id>/repo            the run's own copy of its base; result.json, stderr.txt beside it
  runs.jsonl, setups.jsonl  one line per finished run or setup, appended by this process only
"""
import hashlib
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tarfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from bench import outcome, transcripts
from bench.schedule import arm_kind, safe

UNATTENDED = ("Unattended benchmark run: no human will answer. Wherever you would ask the user a question or open a "
              "dialog, choose the recommended option yourself and keep going until the flow is finished. Do not "
              "push or create remotes.")
SETUP_PROMPT = "/sdlc:setup"
BENCH_ID = {"user.name": "sdlc-bench", "user.email": "bench@example.invalid"}


class RunError(Exception):
    """Something the run can't go on without (a ref that doesn't exist, a git failure); the message says what."""


def _rmtree(path):
    def writable(func, p, _):
        os.chmod(p, 0o700)
        func(p)
    if os.path.lexists(path):
        shutil.rmtree(path, onerror=writable)


def git(cwd, *args, check=True):
    p = subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=cwd, capture_output=True,
                       encoding="utf-8", errors="replace")
    if check and p.returncode != 0:
        raise RunError(f"git {' '.join(args)} in {cwd}: {p.stderr.strip() or p.stdout.strip()}")
    return p.stdout.strip()


def read_jsonl(path):
    rows = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue  # a line cut by a crash: that run is redone
                if isinstance(row, dict):
                    rows.append(row)
    return rows


def append_jsonl(path, row):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())


def export_plugin(plugin_repo, ref, out):
    """The plugin at `ref`, extracted once into out/plugins/<ref>."""
    dest = os.path.join(out, "plugins", safe(ref))
    if os.path.isfile(os.path.join(dest, ".bench-export")):
        return dest
    p = subprocess.run(["git", "archive", "--format=tar", ref], cwd=plugin_repo, capture_output=True)
    if p.returncode != 0:
        raise RunError(f"no plugin at ref {ref!r} in {plugin_repo}: "
                       f"{p.stderr.decode('utf-8', 'replace').strip()}")
    tmp = dest + ".tmp"
    _rmtree(tmp)
    os.makedirs(tmp)
    with tarfile.open(fileobj=io.BytesIO(p.stdout)) as tar:
        if hasattr(tarfile, "data_filter"):
            tar.extractall(tmp, filter="data")
        else:
            tar.extractall(tmp)  # git archive of our own repo: no absolute or .. members
    with open(os.path.join(tmp, ".bench-export"), "w", encoding="utf-8") as f:
        f.write(ref + "\n")
    _rmtree(dest)
    os.replace(tmp, dest)
    return dest


def tree_hash(path):
    h = hashlib.sha256()
    for dirpath, dirs, files in os.walk(path):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        for name in sorted(files):
            full = os.path.join(dirpath, name)
            h.update(os.path.relpath(full, path).replace(os.sep, "/").encode("utf-8") + b"\0")
            with open(full, "rb") as f:
                h.update(f.read())
    return h.hexdigest()[:12]


def call_claude(claude, cwd, prompt, plugin_dir, model, timeout, run_dir):
    """One headless run. Returns (result dict or None, exit code, timed_out, wall seconds)."""
    argv = [sys.executable, claude] if claude.endswith(".py") else [claude]
    argv += ["-p", prompt, "--model", model, "--permission-mode", "bypassPermissions", "--output-format", "json",
             "--append-system-prompt", UNATTENDED]
    if plugin_dir:
        argv += ["--plugin-dir", plugin_dir]
    out_path, err_path = os.path.join(run_dir, "result.json"), os.path.join(run_dir, "stderr.txt")
    start = time.time()
    timed_out = False
    with open(out_path, "wb") as out, open(err_path, "wb") as err:
        kw = {"start_new_session": True} if os.name == "posix" else {}
        proc = subprocess.Popen(argv, cwd=cwd, stdout=out, stderr=err, stdin=subprocess.DEVNULL, **kw)
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            if os.name == "posix":
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except OSError:
                    proc.kill()
            else:
                proc.kill()
            code = proc.wait()
    wall = time.time() - start
    try:
        with open(out_path, encoding="utf-8") as f:
            result = json.load(f)
        if not isinstance(result, dict):
            result = None
    except (OSError, ValueError):
        result = None
    return result, code, timed_out, wall


class Runner:
    def __init__(self, features, out, plugin_repo, claude="claude", model="sonnet", timeout=1800, jobs=2,
                 max_cost=None, log=print, transcripts_root=None, prices=None):
        self.features = {f["name"]: f for f in features}
        self.out = os.path.abspath(out)
        self.plugin_repo = plugin_repo
        self.claude, self.model, self.timeout = claude, model, timeout
        self.jobs = max(1, jobs)
        self.max_cost = max_cost
        self.log = log
        self.root = transcripts_root or transcripts.default_root()
        self.prices = prices or transcripts.load_prices()
        self.lock = threading.Lock()
        self.runs_path = os.path.join(self.out, "runs.jsonl")
        self.setups_path = os.path.join(self.out, "setups.jsonl")
        os.makedirs(self.out, exist_ok=True)

    def spent(self):
        rows = read_jsonl(self.runs_path) + read_jsonl(self.setups_path)
        return sum(r.get("cost") or 0 for r in rows)

    def over_budget(self):
        return self.max_cost is not None and self.spent() >= self.max_cost

    def base(self, feature, arm, ref):
        """The committed (and for sdlc arms, set-up) repo every run of this feature and version copies."""
        kind = arm_kind(arm)
        key = f"{kind}-{safe(ref) if ref else 'none'}-{tree_hash(feature['repo_dir'])}"
        dest = os.path.join(self.out, "bases", key)
        if os.path.isfile(os.path.join(dest, ".bench-base")):
            return os.path.join(dest, "repo")
        tmp = dest + ".tmp"
        _rmtree(tmp)
        repo = os.path.join(tmp, "repo")
        shutil.copytree(feature["repo_dir"], repo, symlinks=True)
        git(repo, "init", "-q")
        for k, v in BENCH_ID.items():
            git(repo, "config", k, v)
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "seeded repo")
        install = feature.get("install")
        if install:  # every run starts installed; the seeded repo's .gitignore keeps the output out of git
            self.log(f"install {key}: {' '.join(install)}")
            try:
                p = subprocess.run([shutil.which(install[0]) or install[0], *install[1:]], cwd=repo,
                                   capture_output=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
            except OSError as e:
                raise RunError(f"install {' '.join(install)} in {repo}: {e}") from None
            if p.returncode != 0:
                raise RunError(f"install {' '.join(install)} in {repo} exited {p.returncode}: "
                               f"{(p.stdout + p.stderr).strip()[-400:]}")
        if kind == "sdlc":
            plugin = export_plugin(self.plugin_repo, ref, self.out)
            self.log(f"setup {key}: /sdlc:setup with {ref}")
            result, code, timed_out, wall = call_claude(self.claude, repo, SETUP_PROMPT, plugin, self.model,
                                                        self.timeout, tmp)
            cost = transcripts.run_cost(self.root, repo, (result or {}).get("session_id"), result, self.prices)
            git(repo, "add", "-A")
            if git(repo, "status", "--porcelain"):
                git(repo, "commit", "-qm", "bench: what setup left uncommitted")
            with self.lock:
                append_jsonl(self.setups_path, {"key": key, "ref": ref, "exit": code, "timed_out": timed_out,
                                                "wall_s": round(wall, 1), "cost": cost["cost"],
                                                "cost_source": cost["cost_source"]})
        with open(os.path.join(tmp, ".bench-base"), "w", encoding="utf-8") as f:
            f.write(key + "\n")
        _rmtree(dest)
        os.replace(tmp, dest)
        return os.path.join(dest, "repo")

    def run_one(self, cell, base_repo):
        f = self.features[cell["feature"]]
        run_dir = os.path.join(self.out, "runs", safe(cell["id"]))
        _rmtree(run_dir)  # a folder without a record is a run an interruption cut short
        os.makedirs(run_dir)
        repo = os.path.join(run_dir, "repo")
        shutil.copytree(base_repo, repo, symlinks=True)
        base = git(repo, "rev-parse", "HEAD")
        plugin = None if cell["arm"] == "vanilla" else export_plugin(self.plugin_repo, cell["ref"], self.out)
        prompt = f["request"] if cell["arm"] == "vanilla" else f"/sdlc:start {f['request']}"
        started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        result, code, timed_out, wall = call_claude(self.claude, repo, prompt, plugin, self.model, self.timeout,
                                                    run_dir)
        cost = transcripts.run_cost(self.root, repo, (result or {}).get("session_id"), result, self.prices)
        kind, detail = outcome.classify(result, timed_out, repo, base)
        return dict(cell, repo=repo, base=base, started=started, wall_s=round(wall, 1), exit=code,
                    timed_out=timed_out, session_id=(result or {}).get("session_id"),
                    num_turns=(result or {}).get("num_turns"), outcome=kind, outcome_detail=detail,
                    **{k: cost[k] for k in ("cost", "cost_source", "by_model", "segments", "api_calls",
                                            "unpriced_models", "result_cost")})

    def run(self, plan):
        done = {r.get("id") for r in read_jsonl(self.runs_path)}
        pending = [c for c in plan["runs"] if c["id"] not in done]
        self.log(f"{len(done & {c['id'] for c in plan['runs']})} of {len(plan['runs'])} runs already recorded; "
                 f"{len(pending)} to go")
        bases, stopped = {}, False
        for c in pending:  # bases first, one at a time: each setup is a run of its own
            k = (c["feature"], arm_kind(c["arm"]), c["ref"])
            if k not in bases:
                if self.over_budget():
                    stopped = True
                    break
                bases[k] = self.base(self.features[c["feature"]], c["arm"], c["ref"])
        queue = [c for c in pending if (c["feature"], arm_kind(c["arm"]), c["ref"]) in bases]
        state = {"stop": stopped}

        def worker():
            while True:
                with self.lock:
                    if state["stop"] or not queue:
                        return
                    if self.over_budget():
                        state["stop"] = True
                        return
                    cell = queue.pop(0)
                rec = self.run_one(cell, bases[(cell["feature"], arm_kind(cell["arm"]), cell["ref"])])
                with self.lock:
                    append_jsonl(self.runs_path, rec)
                cost = rec["cost"] if rec["cost"] is not None else float("nan")
                self.log(f"{rec['id']}: {rec['outcome']}{(' ' + rec['outcome_detail']) if rec['outcome_detail'] else ''}"
                         f" ${cost:.3f} {rec['wall_s']}s")

        with ThreadPoolExecutor(self.jobs) as ex:
            for fut in [ex.submit(worker) for _ in range(self.jobs)]:
                fut.result()
        if state["stop"]:
            self.log(f"max-cost reached: ${self.spent():.2f} spent of ${self.max_cost:.2f}; no new run started")
        return read_jsonl(self.runs_path)
