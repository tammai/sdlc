"""Shared helpers: run a plugin hook the way Claude Code does (JSON on stdin, in the project dir)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOKS = os.path.join(PLUGIN_ROOT, "hooks")
# Bare "bash" on Windows resolves to System32\bash.exe (WSL) before PATH; shutil.which follows PATH, so it finds Git Bash.
BASH = shutil.which("bash") or "bash"
def rmtree(path):
    """shutil.rmtree that also removes git's read-only object files (Windows refuses to delete them)."""
    import stat

    def writable(func, p, _):
        os.chmod(p, stat.S_IWRITE)
        func(p)
    shutil.rmtree(path, onerror=writable)


AGENT_MARKERS = ("CLAUDE", "CODEX_", "CURSOR_", "ANTIGRAVITY_", "AI_AGENT")


def run_hook(argv, payload, cwd, env_extra=None):
    """Run a hook command with `payload` on stdin. Returns (exit_code, parsed_stdout_or_None, raw_stdout, stderr)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(AGENT_MARKERS)}
    # Claude Code marks the commands it runs; other agents' markers would make host detection depend on the shell
    env.update(CLAUDE_PLUGIN_ROOT=PLUGIN_ROOT, CLAUDE_PROJECT_DIR=cwd, CLAUDECODE="1")
    env.update(env_extra or {})
    stdin = payload if isinstance(payload, str) else json.dumps(payload)
    p = subprocess.run(argv, input=stdin, capture_output=True, text=True, encoding="utf-8", cwd=cwd, env=env,
                       timeout=30)
    out = p.stdout.strip()
    try:
        parsed = json.loads(out) if out else None
    except json.JSONDecodeError:
        parsed = None
    return p.returncode, parsed, out, p.stderr


class ProjectTestCase(unittest.TestCase):
    """Gives each test a fresh, empty project directory at self.root."""

    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp(prefix="sdlc-test-"))
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)

    def path(self, rel):
        return os.path.join(self.root, rel)

    def write(self, rel, text):
        full = self.path(rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(text)
        return full

    def read(self, rel):
        """The text of the project file at `rel`."""
        with open(self.path(rel), encoding="utf-8") as f:
            return f.read()

    def read_json(self, rel):
        """The project file at `rel`, parsed as JSON."""
        return json.loads(self.read(rel))

    def outside_dir(self, prefix="sdlc-outside-"):
        """A fresh folder outside the project (its real path), removed when the test ends."""
        made = os.path.realpath(tempfile.mkdtemp(prefix=prefix))
        self.addCleanup(rmtree, made)
        return made

    def git(self, *args, env=None):
        """git in the project, with a test identity; raises when it fails; its stdout, stripped."""
        return git(self.root, *args, env=env)

    def write_config(self, accept=True, root=None, **values):
        return write_config(root or self.root, accept=accept, **values)


SCAFFOLD = os.path.join(PLUGIN_ROOT, "scripts", "scaffold.py")


def anchor_asks(out):
    """True when a trust_anchor.py Stop said a new notice: it never blocks, it asks the user's OK in its systemMessage."""
    return "sdlc needs your OK" in (out or {}).get("systemMessage", "")


def anchor_reply(cwd, env_extra=None, prompt="ok"):
    """The user's reply to trust_anchor.py's notices, as run_hook returns it: the first prompt after a notice carries it
    to the agent and accepts nothing; the next prompt accepts it (with no notice waiting, one prompt does)."""
    hook = [sys.executable, os.path.join(HOOKS, "trust_anchor.py")]
    payload = {"hook_event_name": "UserPromptSubmit", "cwd": cwd, "prompt": prompt}
    result = run_hook(hook, payload, cwd, env_extra)
    if "sdlc trust anchor, from the last stop" in ((result[1] or {}).get("hookSpecificOutput") or {}).get(
            "additionalContext", ""):
        result = run_hook(hook, payload, cwd, env_extra)
    return result


def git(cwd, *args, env=None):
    """git in `cwd` as a test author (a fixed identity), raising when it fails; its stdout, stripped."""
    p = subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=cwd, check=True,
                       capture_output=True, encoding="utf-8", errors="replace",
                       env={**os.environ, **env} if env else None)
    return p.stdout.strip()


def git_out(cwd, *args):
    """git's stdout, stripped, whether or not it succeeded."""
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, encoding="utf-8",
                          errors="replace").stdout.strip()


def scaffold(root, *args, env=None, json=False):
    """(exit code, stdout + stderr) of scaffold.py on the project at `root`, run as Claude Code runs it: the plugin
    root set, Claude Code's marker on, and no other agent's markers from the shell running the suite (they would
    decide the host). `env` adds to or overrides that environment. With `json`, (exit code, stdout parsed as JSON
    or None, stdout + stderr)."""
    import json as _json
    base = {k: v for k, v in os.environ.items() if not k.startswith(AGENT_MARKERS)}
    p = subprocess.run([sys.executable, SCAFFOLD, "--root", root, *args], capture_output=True, encoding="utf-8",
                       errors="replace", env={**base, "CLAUDE_PLUGIN_ROOT": PLUGIN_ROOT, "CLAUDECODE": "1",
                                              **(env or {})})
    if not json:
        return p.returncode, p.stdout + p.stderr
    try:
        data = _json.loads(p.stdout)
    except ValueError:
        data = None
    return p.returncode, data, p.stdout + p.stderr


def write_config(root, accept=True, **values):
    """Merge `values` into the project's .sdlc/config.json; with `accept`, also record the user's acceptance of the
    resulting mode, skips, approval policy, Review budget and top tier in the trust anchor's record, as the anchor does on their reply (a
    relaxation counts only once accepted, ADR 0030)."""
    sys.path.insert(0, HOOKS)
    import sdlc_scopes
    path = os.path.join(root, ".sdlc", "config.json")
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except OSError:
        data = {}
    data.update(values)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)
    if accept:
        mode, skip = sdlc_scopes.configured(root)
        anchor = os.path.join(root, ".sdlc", ".work", "trust-anchor.json")
        try:
            with open(anchor, encoding="utf-8") as f:
                record = json.load(f)
        except (OSError, ValueError):
            record = {}
        record["_config"] = {"mode": mode, "skip": skip, "notices": [],
                             "approval": sdlc_scopes.approval_configured(root),
                             "review_budget": sdlc_scopes.budget_configured(root),
                             "models_top": sdlc_scopes.models_configured(root)["top"],
                             "control_app": sdlc_scopes.app_configured(root)}
        os.makedirs(os.path.dirname(anchor), exist_ok=True)
        with open(anchor, "w", encoding="utf-8") as f:
            json.dump(record, f)


FLOW_FILES = ("flow.md", "flow-define.md", "flow-build.md", "flow-review.md", "flow-ship.md")


def flow_text():
    """The M and L flow as one text: flow.md (Turns, Rules) and each phase's own file, in phase order (ADR 0040)."""
    parts = []
    for name in FLOW_FILES:
        with open(os.path.join(PLUGIN_ROOT, "skills", "orchestrator", "references", name), encoding="utf-8") as f:
            parts.append(f.read())
    return "\n".join(parts)


def hook_cmd(name):
    """A hook's command line, as hooks.json runs it."""
    return [sys.executable, os.path.join(HOOKS, name)]


def ask_user_question(cwd, hook, pairs, header, options, use_id, record=True, env=None):
    """One AskUserQuestion round trip as Claude Code makes it: user_answer.py records the questions (PreToolUse;
    skipped with `record` off, as when that hook never saw the call), then `hook` reads the answers (PostToolUse).
    `pairs`: [(question, answer)], one entry per question; `env`: more environment for both hooks."""
    qs = [{"question": q, "header": header, "options": [{"label": o} for o in options]} for q, _ in pairs]
    utf8 = {"PYTHONUTF8": "1", **(env or {})}
    if record:
        run_hook(hook_cmd("user_answer.py"), {"hook_event_name": "PreToolUse", "cwd": cwd,
                                              "tool_name": "AskUserQuestion", "tool_use_id": use_id,
                                              "tool_input": {"questions": qs}}, cwd, utf8)
    given = {q: a for q, a in pairs}
    run_hook(hook_cmd(hook), {"hook_event_name": "PostToolUse", "cwd": cwd, "tool_name": "AskUserQuestion",
                              "tool_use_id": use_id, "tool_input": {"questions": qs, "answers": given},
                              "tool_response": {"questions": qs, "answers": given}}, cwd, utf8)


def decision(hook, tool, tool_input, root, cwd=None, agent=None, env=None, reason=False, **extra):
    """A PreToolUse hook's permission decision ("deny", "allow", "ask" or None) on one tool call in the project at
    `root`, as Claude Code sends it: `hook` is a hook file's name (run as hooks.json runs it) or a command line,
    `cwd` the session's folder (the project by default), `agent` the calling subagent's type, `extra` more payload
    keys. With `reason`, (decision, its reason or ""). Fails when the hook exits non-zero."""
    payload = {"hook_event_name": "PreToolUse", "cwd": cwd or root, "tool_name": tool, "tool_input": tool_input,
               **extra}
    if agent:
        payload["agent_type"] = agent
    code, out, raw, err = run_hook(hook_cmd(hook) if isinstance(hook, str) else hook, payload, root, env)
    if code != 0:
        raise AssertionError(f"{hook} exited {code}: {raw}{err}")
    hso = (out or {}).get("hookSpecificOutput", {})
    got = hso.get("permissionDecision")
    return (got, hso.get("permissionDecisionReason") or "") if reason else got


def own_tests(*classes):
    """A load_tests that runs only the tests each of `classes` defines itself (`load_tests = own_tests(A, B)`): a
    class that extends another file's class for its fixture would otherwise run that file's tests again."""
    def load_tests(loader, tests, pattern):
        return unittest.TestSuite(cls(n) for cls in classes for n in loader.getTestCaseNames(cls) if n in vars(cls))
    return load_tests


def link(src, dst, directory=False):
    """os.symlink, or skip the test where symlinks can't be made (Windows without the privilege)."""
    try:
        os.symlink(src, dst, target_is_directory=directory)
    except (OSError, NotImplementedError) as e:
        raise unittest.SkipTest(f"can't make a symlink here: {e}")
