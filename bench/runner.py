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
import subprocess
import sys
import tarfile
import threading
import time

from bench import outcome, procs, transcripts
from bench.schedule import arm_kind, safe

UNATTENDED = ("Unattended benchmark run: no human will answer. Wherever you would ask the user a question or open a "
              "dialog, choose the recommended option yourself and keep going until the flow is finished. Do not "
              "push or create remotes.")
SETUP_PROMPT = "/sdlc:setup"
BENCH_ID = {"user.name": "sdlc-bench", "user.email": "bench@example.invalid"}


class RunError(Exception):
    """Something the run can't go on without (a ref that doesn't exist, a git failure); the message says what."""


def _remove_folder(path):
    """_rmtree, with a failure turned into a RunError: on Windows a `claude` an earlier bench.py left running holds
    its run folder (open stdout, current directory) and the folder can't be removed until it ends."""
    try:
        _rmtree(path)
    except OSError as e:
        raise RunError(f"can't remove {path} ({e}): a process may still hold it (on Windows, a claude an earlier "
                       f"bench.py left running); let it finish or end it, then rerun") from None


def _rmtree(path):
    def writable(func, p, _):
        os.chmod(p, 0o700)
        func(p)
    if os.path.lexists(path):
        shutil.rmtree(path, onerror=writable)


def git(cwd, *args, check=True):
    p = procs.run(["git", "-c", "core.quotePath=false", *args], cwd=cwd, text=True)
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


def resolve_commit(plugin_repo, ref):
    """The commit a ref names right now (a branch, a tag, HEAD...), as its full hash."""
    p = procs.run(["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], cwd=plugin_repo, text=True)
    if p.returncode != 0 or not p.stdout.strip():
        raise RunError(f"no commit for ref {ref!r} in {plugin_repo}: {p.stderr.strip() or 'not found'}")
    return p.stdout.strip()


def export_plugin(plugin_repo, ref, out, commit=None):
    """The plugin at `ref`, extracted once into out/plugins/<commit>. Keyed by the commit the ref named when the plan
    was made (a moved branch, or `a/b` and `a_b`, never share a folder); `ref` alone keys it when no commit is given."""
    dest = os.path.join(out, "plugins", safe(commit or ref))
    if os.path.isfile(os.path.join(dest, ".bench-export")):
        return dest
    p = procs.run(["git", "archive", "--format=tar", commit or ref], cwd=plugin_repo)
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
        f.write(f"{ref} {commit or ''}\n")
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


CMD_META = frozenset('"%^&|<>!\n')  # what cmd.exe reads as quoting, expansion, a pipe or a redirect, or the end of a line


def _is_cmd_script(claude):
    return os.name != "posix" and procs.resolve([claude])[0].lower().endswith((".cmd", ".bat"))


def _cmd_unsafe(text):
    return any(ch in CMD_META for ch in text)


def call_claude(claude, cwd, prompt, plugin_dir, model, timeout, run_dir):
    """One headless run. A prompt that starts with `/` (the sdlc arms' `/sdlc:start ...`, the setup's `/sdlc:setup`) is
    the `-p` argument, the one form the CLI is known to expand as a slash command; any other prompt goes on stdin (as
    `judge.ask` sends it), so a request with quotes or `%` never meets cmd.exe's quoting. On Windows with a `claude.cmd`
    or `.bat`, an argv prompt or `--plugin-dir` path holding a cmd metacharacter is refused (RunError) rather than
    mangled. Returns (result dict or None, exit code, timed_out, wall seconds).

    The child's process group is recorded in `run_dir` while it runs (see `procs.reap`). Raises procs.Cancelled when
    the batch was interrupted: the run is killed and leaves no result."""
    in_argv = prompt.startswith("/")
    if _is_cmd_script(claude):
        for what, text in (("the prompt", prompt if in_argv else ""), ("the --plugin-dir path", plugin_dir or "")):
            if _cmd_unsafe(text):
                raise RunError(f"{what} {text!r} holds a character cmd.exe would reinterpret (one of \" % ^ & | < > ! "
                               f"or a newline) and {claude!r} is a .cmd/.bat: use a claude.exe, or change the path "
                               f"({what} can't go through cmd.exe)")
    argv = [sys.executable, claude] if claude.endswith(".py") else [claude]
    argv += ["-p"] + ([prompt] if in_argv else [])
    argv += ["--model", model, "--permission-mode", "bypassPermissions", "--output-format", "json",
             "--append-system-prompt", UNATTENDED]
    if plugin_dir:
        argv += ["--plugin-dir", plugin_dir]
    out_path, err_path = os.path.join(run_dir, "result.json"), os.path.join(run_dir, "stderr.txt")
    pidfile = os.path.join(run_dir, procs.PIDFILE)
    start = time.time()
    with open(out_path, "wb") as out, open(err_path, "wb") as err:
        try:
            proc = procs.popen(argv, pidfile=pidfile, cwd=cwd, stdout=out, stderr=err,
                               stdin=subprocess.DEVNULL if in_argv else subprocess.PIPE)
        except OSError as e:
            raise RunError(f"can't start {claude!r}: {e}") from None
        try:
            if not in_argv:
                try:
                    proc.stdin.write(prompt.encode("utf-8"))
                    proc.stdin.close()
                except OSError:  # it exited before reading (a broken pipe): its exit code says why
                    try:
                        proc.stdin.close()  # the failed close may have left our end open
                    except OSError:
                        pass
            code, timed_out = procs.wait(proc, timeout)
        finally:
            try:
                os.remove(pidfile)
            except OSError:
                pass
    wall = time.time() - start
    try:
        with open(out_path, encoding="utf-8") as f:
            result = json.load(f)
        if not isinstance(result, dict):
            result = None
    except (OSError, ValueError):
        result = None
    return result, code, timed_out, wall


def setup_problem(result, code, timed_out, repo=None):
    """Why a /sdlc:setup run can't be trusted as a base, or None when it finished. With `repo`, a setup that left no
    `.sdlc/` folder in it didn't set it up (a slash command that wasn't expanded ends 'successfully' with nothing done)."""
    if timed_out:
        return "timed out"
    if result is None:
        return f"no result (exit {code})"
    if result.get("is_error") or result.get("subtype") not in (None, "success"):
        return f"ended in error ({result.get('subtype') or 'is_error'}): {str(result.get('result'))[:200]}"
    if code != 0:
        return f"exit {code}"
    if repo is not None and not os.path.isdir(os.path.join(repo, ".sdlc")):
        return "/sdlc:setup left no .sdlc/"
    return None


def user_plugins(config_dir=None, name="sdlc"):
    """The enabled plugins named `name` (`name@marketplace`) in the user's Claude settings, as 'key (file)' strings."""
    base = config_dir or os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    found = []
    for fname in ("settings.json", "settings.local.json"):
        path = os.path.join(base, fname)
        try:
            with open(path, encoding="utf-8") as f:
                enabled = json.load(f).get("enabledPlugins")
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(enabled, dict):
            found += [f"{key} ({path})" for key, on in sorted(enabled.items())
                      if on is True and str(key).split("@")[0] == name]
    return found


def plugin_warning(config_dir=None):
    """One `bench:` warning line when the user's own settings enable an sdlc plugin, else None."""
    found = user_plugins(config_dir)
    if not found:
        return None
    return (f"bench: warning: your Claude settings enable the sdlc plugin ({'; '.join(found)}): the vanilla arm and "
            f"the judges load it too and an sdlc arm may load two copies, so the comparison is skewed; disable it "
            f"for the benchmark")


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
        """USD spent so far. A run or setup with no cost (a hung one has no result JSON and often no transcript) counts
        the estimate its line carries, so --max-cost doesn't undercount."""
        total = 0.0
        for r in read_jsonl(self.runs_path) + read_jsonl(self.setups_path):
            cost = r.get("cost")
            total += cost if cost is not None else (r.get("estimate_usd") or 0)
        return total

    def over_budget(self):
        return self.max_cost is not None and self.spent() >= self.max_cost

    def base(self, feature, arm, ref, commit=None):
        """The committed (and for sdlc arms, set-up) repo every run of this feature and version copies."""
        kind = arm_kind(arm)
        key = f"{kind}-{safe(commit[:12] if commit else ref) if ref else 'none'}-{tree_hash(feature['repo_dir'])}"
        dest = os.path.join(self.out, "bases", key)
        if os.path.isfile(os.path.join(dest, ".bench-base")):
            return os.path.join(dest, "repo")
        tmp = dest + ".tmp"
        procs.reap(os.path.join(tmp, procs.PIDFILE))  # a setup an earlier, killed bench.py left running
        _remove_folder(tmp)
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
                p = procs.run(install, cwd=repo, text=True)
            except OSError as e:
                raise RunError(f"install {' '.join(install)} in {repo}: {e}") from None
            if p.returncode != 0:
                raise RunError(f"install {' '.join(install)} in {repo} exited {p.returncode}: "
                               f"{(p.stdout + p.stderr).strip()[-400:]}")
        if kind == "sdlc":
            plugin = export_plugin(self.plugin_repo, ref, self.out, commit)
            self.log(f"setup {key}: /sdlc:setup with {ref}")
            since = time.time()
            result, code, timed_out, wall = call_claude(self.claude, repo, SETUP_PROMPT, plugin, self.model,
                                                        self.timeout, tmp)
            cost = transcripts.run_cost(self.root, repo, (result or {}).get("session_id"), result, self.prices,
                                        since=since)
            problem = setup_problem(result, code, timed_out, repo)
            with self.lock:  # its cost counts toward --max-cost whatever its outcome
                append_jsonl(self.setups_path, {"key": key, "ref": ref, "commit": commit, "exit": code,
                                                "timed_out": timed_out, "ok": problem is None,
                                                "problem": problem, "wall_s": round(wall, 1),
                                                "cost": cost["cost"], "cost_source": cost["cost_source"],
                                                "estimate_usd": feature["estimate_usd"]["sdlc"]})
            if problem:  # never cached as a base: the rerun does the setup again
                raise RunError(f"/sdlc:setup with {ref} failed ({problem}); nothing was cached for it, see "
                               f"{os.path.join(tmp, 'stderr.txt')} and rerun to redo it")
            git(repo, "add", "-A")
            if git(repo, "status", "--porcelain"):
                git(repo, "commit", "-qm", "bench: what setup left uncommitted")
        with open(os.path.join(tmp, ".bench-base"), "w", encoding="utf-8") as f:
            f.write(key + "\n")
        _rmtree(dest)
        os.replace(tmp, dest)
        return os.path.join(dest, "repo")

    def run_one(self, cell, base_repo):
        f = self.features[cell["feature"]]
        run_dir = os.path.join(self.out, "runs", safe(cell["id"]))
        procs.reap(os.path.join(run_dir, procs.PIDFILE))  # ... and its claude, if that parent was killed outright
        _remove_folder(run_dir)  # a folder without a record is a run an interruption cut short
        os.makedirs(run_dir)
        repo = os.path.join(run_dir, "repo")
        shutil.copytree(base_repo, repo, symlinks=True)
        base = git(repo, "rev-parse", "HEAD")
        plugin = None if cell["arm"] == "vanilla" else export_plugin(self.plugin_repo, cell["ref"], self.out,
                                                                    cell.get("commit"))
        prompt = f["request"] if cell["arm"] == "vanilla" else f"/sdlc:start {f['request']}"
        since = time.time()
        started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(since))
        result, code, timed_out, wall = call_claude(self.claude, repo, prompt, plugin, self.model, self.timeout,
                                                    run_dir)
        cost = transcripts.run_cost(self.root, repo, (result or {}).get("session_id"), result, self.prices,
                                    since=since)
        kind, detail = outcome.classify(result, timed_out, repo, base)
        return dict(cell, repo=repo, base=base, started=started, wall_s=round(wall, 1), exit=code,
                    timed_out=timed_out, session_id=(result or {}).get("session_id"),
                    num_turns=(result or {}).get("num_turns"), outcome=kind, outcome_detail=detail,
                    **{k: cost[k] for k in ("cost", "cost_source", "by_model", "segments", "api_calls",
                                            "unpriced_models", "result_cost")})

    def run(self, plan):
        done = {(r.get("id"), r.get("commit")) for r in read_jsonl(self.runs_path)}
        pending = [c for c in plan["runs"] if (c["id"], c.get("commit")) not in done]
        self.log(f"{len(plan['runs']) - len(pending)} of {len(plan['runs'])} runs already recorded; "
                 f"{len(pending)} to go")

        def key(c):
            return (c["feature"], arm_kind(c["arm"]), c.get("commit") or c["ref"])
        bases, stopped = {}, False
        for c in pending:  # bases first, one at a time: each setup is a run of its own
            if key(c) not in bases:
                if self.over_budget():
                    stopped = True
                    break
                bases[key(c)] = self.base(self.features[c["feature"]], c["arm"], c["ref"], c.get("commit"))
        queue = [c for c in pending if key(c) in bases]
        state = {"stop": stopped}

        def worker(_):
            while True:
                with self.lock:
                    if state["stop"] or not queue or procs.CANCEL.is_set():
                        return
                    if self.over_budget():
                        state["stop"] = True
                        return
                    cell = queue.pop(0)
                try:
                    rec = self.run_one(cell, bases[key(cell)])
                except procs.Cancelled:
                    raise
                except Exception:
                    state["stop"] = True  # a failure no run can recover from: start nothing more
                    raise
                with self.lock:
                    append_jsonl(self.runs_path, rec)
                cost = rec["cost"] if rec["cost"] is not None else float("nan")
                self.log(f"{rec['id']}: {rec['outcome']}{(' ' + rec['outcome_detail']) if rec['outcome_detail'] else ''}"
                         f" ${cost:.3f} {rec['wall_s']}s")

        for _, _, error in procs.pool_results(worker, range(self.jobs), self.jobs):
            if error is not None:
                raise error
        if state["stop"]:
            self.log(f"max-cost reached: ${self.spent():.2f} spent of ${self.max_cost:.2f}; no new run started")
        return read_jsonl(self.runs_path)
