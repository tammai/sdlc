#!/usr/bin/env python3
"""sdlc doctor: read-only health check of the machine, the plugin and the current repo.

Every check returns ok | warn | fail | skip with a one-line detail and, when not ok, a fix pointer
(a runbook procedure or a command). Changes nothing. Exit 1 if any check fails, else 0.
Usage: python3 doctor.py [--root DIR] [--format json|md]
Stdlib only, Python 3.9+.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse

PLUGIN_ROOT = os.environ.get("CLAUDE_PLUGIN_ROOT") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))
sys.path.insert(0, PLUGIN_ROOT)
sys.path.insert(0, os.path.join(PLUGIN_ROOT, "hooks"))
import globmatch  # noqa: E402  (hooks/: committed globs matched in bounded time)
import sdlc_layout  # noqa: E402  (hooks/: where feature state and documents live)
import scaffold  # noqa: E402  (sibling script: lock, config, commands and version logic)

CLAUDE_MD_BUDGET = 60
RUNBOOK = "https://github.com/tammai/sdlc/wiki/Troubleshooting"


class Report:
    def __init__(self):
        self.checks = []

    def add(self, group, name, status, detail, fix=None):
        self.checks.append({"group": group, "check": name, "status": status, "detail": detail, "fix": fix,
                            "code": slug(f"{group} {name}")})


def slug(text):
    """A check's stable code (#76), from its group and name, never its detail: `machine.git`, `repo.config_and_lock`."""
    return ".".join(re.sub(r"[^a-z0-9]+", "_", part.lower()).strip("_") for part in text.split(" ", 1))


def problems(checks):
    """The failing and warning checks in the shared problem shape (scripts/problems.py)."""
    out = []
    for c in checks:
        if c["status"] in ("fail", "warn"):
            p = {"severity": "error" if c["status"] == "fail" else "warning", "code": c["code"],
                 "message": f"{c['check']}: {c['detail']}", "target": c["check"]}
            if c["fix"]:
                p["fix"] = c["fix"]
            out.append(p)
    return out


def knowledge_links(text):
    """Markdown link targets in `text`, without `<…>` brackets or a `#fragment`; bare anchors are left out."""
    targets = (m.group(1)[1:-1] if m.group(1).startswith("<") else m.group(1)
               for m in re.finditer(r"\]\(\s*(<[^>\n]*>|[^)\s]+)", text))
    return [t.split("#", 1)[0] for t in targets if t.split("#", 1)[0]]


def run(cmd, cwd=None, timeout=10):
    try:
        p = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", cwd=cwd, timeout=timeout)
        return p.returncode, p.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None, ""


# --- environment -------------------------------------------------------------------------

def claude_hosted(root):
    try:
        return "claude-code" in scaffold.hosts(scaffold.Project(root))
    except ValueError:
        return True


def check_environment(r, root):
    g = "environment"
    # jq and the security reviewer serve Claude Code hooks only; other agents run none yet
    claude = claude_hosted(root)
    no_claude = "used only by Claude Code hooks, and this repo has no Claude Code host"
    v = sys.version_info
    r.add(g, "python", "ok" if v >= (3, 9) else "fail", f"{v.major}.{v.minor}.{v.micro}",
          None if v >= (3, 9) else "install Python 3.9+ (hooks and scripts need it)")
    # hooks.json starts every hook through hooks/sg-python.sh, which skips the Microsoft Store stub; if it finds no
    # Python, every guardrail fails open (Claude Code treats any exit other than 2 as non-blocking)
    bash = shutil.which("bash")
    bash = bash if bash and "system32" not in bash.lower() else None  # System32's bash is WSL, not Git Bash
    launcher = os.path.join(PLUGIN_ROOT, "hooks", "sg-python.sh")
    code, out = run([bash, launcher, "-c", "import sys; print(sys.version_info[0])"]) if bash else (None, "")
    ok = code == 0 and out.strip().endswith("3")
    r.add(g, "hook python", "ok" if ok else "fail",
          "hooks/sg-python.sh finds Python 3" if ok else
          ("no bash on PATH" if not bash else f"hooks/sg-python.sh found no working Python 3 (exit {code})"),
          None if ok else "install Python 3.10+ from python.org (not the Microsoft Store) and Git Bash on Windows")
    for tool, needed_for, status in (("git", "worktrees, freshness hook, commits", "fail"),
                                     ("gh", "/sdlc:code-review and PR commands", "warn"),
                                     ("jq", "the sdlc-extras Ralph loop's stop hook (it silently stops looping without it)", "warn")):
        found = shutil.which(tool)
        if tool == "jq" and not claude:
            r.add(g, tool, "skip", no_claude)
            continue
        r.add(g, tool, "ok" if found else status, found or f"not found (needed for {needed_for})",
              None if found else f"install {tool}")
    if not claude:
        r.add(g, "security-guidance", "skip", no_claude)
        return
    check_security_guidance(r, g, root)


SECURITY_GUIDANCE = "security-guidance@claude-plugins-official"


def check_security_guidance(r, g, root):
    """The commit and push security reviews are Anthropic's security-guidance plugin's (ADR 0041): on for this repo
    (the user's settings, then the repo's, then its local file, the last one set wins), and getting credentials. Its
    model reviews skip silently without them; its log says so, and this is the one place the user would see it. Every
    session on the machine writes that log, so only its newest word counts: a review that ran, or a skip."""
    config = scaffold.claude_config_dir()
    on = None
    for path in (os.path.join(config, "settings.json"), os.path.join(root, ".claude", "settings.json"),
                 os.path.join(root, ".claude", "settings.local.json")):
        plugins = scaffold.read_json(path, {}).get("enabledPlugins")
        if isinstance(plugins, dict) and isinstance(plugins.get(SECURITY_GUIDANCE), bool):
            on = plugins[SECURITY_GUIDANCE]
    if not on:
        r.add(g, "security-guidance", "warn", "off for this repo: no commit or push security review, no pattern warnings",
              f"/sdlc:setup turns it on (or /plugin install {SECURITY_GUIDANCE})")
        return
    try:
        with open(os.path.join(config, "security", "log.txt"), encoding="utf-8", errors="replace") as f:
            tail = f.readlines()[-300:]
    except OSError:
        tail = []
    # The turn-end review is off (ENABLE_STOP_REVIEW=0), and a Stop skip in the log is another session's or an
    # older vendored copy's (3.29.0 smoke C5): only the commit and push reviews' word counts. A repo whose plugin is
    # pinned before 3.29.0 still runs sdlc's vendored copy, which writes the same log: its lines follow a
    # `Hook called with args` naming sdlc's hooks folder, not security-guidance's, and are not this plugin's word.
    last, source = "", ""
    for line in tail:
        if "Hook called with args:" in line:
            source = line
        elif ("Stop hook" not in line and ("no API credentials" in line or "Review usage:" in line)
              and (not source or "security-guidance" in source)):
            last = line
    if "no API credentials" in last:
        r.add(g, "security-guidance", "warn", "on, but its model reviews are skipped: no credentials reach it "
              "(its log says `no API credentials`); pattern warnings still run",
              "see the Credentials section of the security-guidance README (a sign-in, ANTHROPIC_API_KEY or a gateway)")
    else:
        r.add(g, "security-guidance", "ok", "on for this repo")


# --- plugin ---------------------------------------------------------------------------------

def check_plugin(r):
    g = "plugin"
    r.add(g, "version", "ok", scaffold.plugin_version())
    path = os.path.join(PLUGIN_ROOT, "hooks", "hooks.json")
    try:
        hooks = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError) as e:
        r.add(g, "hooks.json", "fail", f"unreadable: {e}", f"reinstall the plugin · {RUNBOOK} R1")
        return
    missing = []
    for groups in hooks.get("hooks", {}).values():
        for grp in groups:
            for h in grp.get("hooks", []):
                for ref in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([^\"'\s]+)", h.get("command", "")):
                    if not os.path.exists(os.path.join(PLUGIN_ROOT, ref)):
                        missing.append(ref)
    r.add(g, "hook scripts", "fail" if missing else "ok",
          "missing: " + ", ".join(sorted(set(missing))) if missing else "all referenced scripts exist",
          f"reinstall the plugin · {RUNBOOK} R1" if missing else None)


# --- repo -------------------------------------------------------------------------------------

def glob_matches(pattern, files):
    """Whether a rule's glob matches any repo file (hooks/globmatch: a hostile glob can't stall doctor; one too big
    to judge counts as matching, so a rule is never called dead on a guess)."""
    return any(globmatch.glob_match(pattern, f) for f in files)


def repo_files(root):
    import gitq  # hooks/: the one way to run git
    code, out, _ = gitq.run(root, "ls-files", "--cached", "--others", "--exclude-standard", timeout=10)
    if code == 0:
        return out.strip().splitlines()
    files = []
    for d, dirs, names in os.walk(root):
        dirs[:] = [x for x in dirs if x not in (".git", "node_modules", ".venv", "target", "dist", "build")]
        files += [os.path.relpath(os.path.join(d, n), root).replace(os.sep, "/") for n in names]
    return files


def repo_text(root, rel):
    """scaffold.repo_text: (text, None), or (None, why) for a file linked out of the repo or into .git (so an outside
    file can't hang doctor or reach the report) or one that can't be opened. Callers name it in a warn row (not_read)."""
    return scaffold.repo_text(root, rel)


def repo_glob(root, folder, pattern):
    """(paths, whys): the files matching `pattern` in the repo folder `folder`, or none and why when the folder is a
    link out of the repo or into .git, so the outside folder's file names never reach the report."""
    if scaffold.link_problem(root, folder):
        return [], [f"{folder}/ (linked out of the repo or into .git)"]
    return sorted(glob.glob(os.path.join(root, folder, pattern))), []


def not_read(whys):
    return "not read: " + ", ".join(whys)


NOT_READ_FIX = "make it a plain, readable file in the repo"


def join_fixes(*parts):
    return "; ".join(x for x in parts if x) or None


def not_ignored(root, patterns):
    """The patterns (setup's .gitignore lines) whose files git would not ignore.

    In a git work tree git answers, so every spelling it honours counts (`.sdlc/.work`, `/.sdlc/.work/`, a parent
    folder, .git/info/exclude); `--no-index` keeps a tracked file from hiding the rule. Without git, .gitignore's
    lines are compared with a leading and trailing `/` dropped."""
    probes = {p: p.replace("*", "x") + ("x" if p.endswith("/") else "") for p in patterns}
    import gitq  # hooks/: the one way to run git
    code, out, _ = gitq.run(root, "check-ignore", "--no-index", "--", *probes.values(), timeout=10)
    if code in (0, 1):
        ignored = set(out.splitlines())
        return [p for p in patterns if probes[p] not in ignored]
    gi = os.path.join(root, ".gitignore")
    lines = (open(gi, encoding="utf-8").read().splitlines()
             if os.path.exists(gi) and not scaffold.link_problem(root, ".gitignore") else [])
    lines = {x.strip().strip("/") for x in lines}
    return [p for p in patterns if p.strip("/") not in lines]


def accept_keys(r, root, scopes):
    """sdlc 3.5's keys (spec 03 S12), only in a spec-backed repo (spec_lock.spec_backed_repo: a criteria lock or an
    acceptance bundle): how to start the build and reach it for the recorded acceptance tests. Elsewhere no row."""
    import spec_lock  # sibling script: what makes a repo spec-backed
    if not spec_lock.spec_backed_repo(root):
        return
    g = "repo"
    where = lambda sc: "" if sc["name"] == scaffold.ROOT_SCOPE else f"{sc['name']}: "  # noqa: E731
    # null (the whole block or a key) = not applicable, as for commands; "" or missing = not set yet
    empty = [f"{where(sc)}accept.{k}" for sc in scopes if sc["accept"] is not None for k in ("start", "base_url")
             if (sc["accept"] if isinstance(sc["accept"], dict) else {}).get(k, "") == ""]
    r.add(g, "accept keys", "warn" if empty else "ok",
          ("spec-backed repo, not set: " + ", ".join(empty)) if empty else "set",
          "set accept.start (the command that starts the build) and accept.base_url (where the acceptance tests "
          "reach it) in .sdlc/config.json · /sdlc:setup records them" if empty else None)


def check_workbench(r, root):
    """In a workbench only: listed repos not cloned, nested repos not listed, listed folders not gitignored, and
    writable repos without their own sdlc config. Elsewhere no rows."""
    import sdlc_scopes
    if not sdlc_scopes.is_workbench(root):
        return
    g = "workbench"
    try:
        repos = sdlc_scopes.manifest(root)
    except ValueError as e:
        r.add(g, "workbench manifest", "fail", str(e), f"fix {sdlc_scopes.WORKBENCH_FILE}")
        return
    listed = {x["name"] for x in repos}
    missing = [x for x in repos if not os.path.isdir(os.path.join(root, x["name"], ".git"))]
    r.add(g, "workbench repos", "warn" if missing else "ok",
          ("not cloned: " + ", ".join(x["name"] for x in missing)) if missing else f"{len(repos)} cloned",
          ("scaffold.py workbench clone" if len(missing) > 1 else f"scaffold.py workbench clone {missing[0]['name']}")
          if missing else None)
    try:
        nested = sorted(d for d in os.listdir(root)
                        if d not in listed and os.path.isdir(os.path.join(root, d, ".git")))
    except OSError:
        nested = []
    r.add(g, "workbench unlisted", "warn" if nested else "ok",
          ("git repos not in the manifest: " + ", ".join(nested)) if nested else "none",
          "scaffold.py workbench add <url> --name <folder>, or move them out" if nested else None)
    try:
        if scaffold.link_problem(root, ".gitignore"):
            raise OSError("linked out of the repo")  # read as absent
        with open(os.path.join(root, ".gitignore"), encoding="utf-8", errors="replace") as f:
            ignored = {sdlc_scopes.ignored_name(x) for x in f.read().splitlines()}
    except OSError:
        ignored = set()
    open_ = [x["name"] for x in repos if x["name"] not in ignored]
    r.add(g, "workbench gitignore", "warn" if open_ else "ok",
          ("not gitignored: " + ", ".join(open_)) if open_ else "every repo folder",
          "add /<name>/ to .gitignore for each" if open_ else None)
    cfg = sdlc_scopes.repo_config(root)[0] or {}
    code = sdlc_scopes.separated(root)
    if cfg.get("separated") is not None:  # ADR 0034: one writable codebase, holding nothing of sdlc
        if not code:
            r.add(g, "separated codebase", "fail",
                  f"separated {cfg.get('separated')!r} isn't a writable repo listed in {sdlc_scopes.WORKBENCH_FILE}",
                  "scaffold.py separated <folder> --url <clone URL>")
        elif os.path.isdir(os.path.join(root, code)):
            owned = sdlc_scopes.plugin_files(os.path.join(root, code))
            r.add(g, "separated codebase", "fail" if owned else "ok",
                  (f"plugin files in {code}/: " + ", ".join(owned)) if owned else f"{code}/ holds nothing of sdlc",
                  f"remove them from {code}/: sdlc's files live in the workbench" if owned else None)
    bare = [x["name"] for x in repos if x["write"] and x not in missing and x["name"] != code
            and not os.path.isfile(os.path.join(root, x["name"], ".sdlc", "config.json"))]
    r.add(g, "workbench app setup", "warn" if bare else "ok",
          ("no .sdlc/config.json: " + ", ".join(bare)) if bare else "every app set up",
          "run /sdlc:setup in each" if bare else None)


def check_repo(r, root):
    g = "repo"
    try:
        p = scaffold.Project(root)
        status = scaffold.cmd_status(p, None)
    except ValueError as e:
        r.add(g, "config and lock", "fail", str(e), f"fix the JSON or restore it from git · {RUNBOOK} R12")
        return
    if status["setup"] == "none":
        r.add(g, "setup", "warn", "not set up for sdlc", "/sdlc:setup")
    elif status["setup"] == "in_progress":
        r.add(g, "setup", "warn", f"in progress (done: {', '.join(status['completed_steps']) or 'nothing yet'})",
              f"/sdlc:setup resumes it · {RUNBOOK} R12")
    else:
        r.add(g, "setup", "ok", "complete")
        drift = status["drift"]
        detail = f"scaffold {status['scaffold_version']}, plugin {status['plugin_version']}"
        if drift == "behind":
            pend = status["pending_migrations"]
            r.add(g, "version", "warn", detail + (f"; pending migrations: {', '.join(pend)}" if pend else ""),
                  "/sdlc:upgrade")
        elif drift == "plugin_too_old":
            r.add(g, "version", "fail", detail + f"; repo needs plugin ≥ {status['min_plugin_version']}",
                  "/plugin update sdlc")
        else:
            r.add(g, "version", "ok", detail + (" (repo upgraded by a newer plugin)" if drift == "ahead" else ""))
        # the mode the config asks for (ADR 0030); the hooks follow it once accepted (the session status line)
        mode, skips = scaffold.sdlc_scopes._gating(p.config or {})
        r.add(g, "mode", "ok", "advisory: the skills and agents only, no hooks, gates or guardrails"
              if mode == "advisory" else "full" + (f"; skips: {', '.join(skips)}" if skips else ""))
        files = status.get("files", {})
        missing = [f for f, e in files.items() if e["state"] == "missing"]
        edited = [f for f, e in files.items() if e["state"] == "modified" and e["class"] == "seeded"]
        regen = [f for f, e in files.items() if e["state"] == "modified" and e["class"] == "generated"]
        outside = [f for f, e in files.items() if e["state"] == "outside"]
        if missing or regen or outside:
            r.add(g, "plugin files", "warn",
                  "; ".join(x for x in (f"missing: {', '.join(missing)}" if missing else "",
                                       f"generated but hand-edited (lost on upgrade): {', '.join(regen)}" if regen else "",
                                       f"outside the project through a link (upgrade and eject skip them): "
                                       f"{', '.join(outside)}" if outside else "") if x),
                  f"/sdlc:upgrade restores or regenerates them; for files outside, remove the link or untrack them "
                  f"(scaffold.py forget) · {RUNBOOK} R14")
        else:
            r.add(g, "plugin files", "ok", f"{len(files)} tracked" + (f"; you edited: {', '.join(edited)}" if edited else ""))
        if drift == "current" and "claude-code" in scaffold.hosts(p) and not scaffold.configured_advisory(p):
            # Claude Code's rules and guardrails setup writes, never written at all (absent from the lock and the
            # disk, not declined), as when a shell loop failed unseen. A scaffold behind the plugin is upgrade's to add.
            lock = p.lock or {}
            unwritten = [(t, d) for t, d, _ in scaffold.shipped_files(p)
                         if d.startswith((".claude/hookify/sdlc-", ".claude/rules/sdlc"))
                         and d not in lock.get("files", {}) and d not in lock.get("declined", [])
                         and not os.path.lexists(os.path.join(root, d)) and scaffold.inside_repo(root, d)]
            guards = [d for _, d in unwritten if d.startswith(".claude/hookify/")]
            rules = [(t, d) for t, d in unwritten if not d.startswith(".claude/hookify/")]
            fixes = (["python3 <plugin>/scripts/scaffold.py guardrails --render"] if guards else []) + [
                f"python3 <plugin>/scripts/scaffold.py render {t} {d}" for t, d in rules]
            r.add(g, "guardrails", "warn" if unwritten else "ok",
                  "never written: " + "; ".join(x for x in (
                      f"{len(guards)} guardrails ({', '.join(guards)})" if guards else "",
                      f"{len(rules)} rules ({', '.join(d for _, d in rules)})" if rules else "") if x)
                  if unwritten else "rules and guardrails written",
                  "; ".join(fixes) if unwritten else None)
        separated = scaffold.sdlc_scopes.code_root(p.config)  # ADR 0034: the codebase's commands are the workbench's
        if scaffold.sdlc_scopes.is_workbench(root) and not separated:
            # A workbench holds no product code: each app repo records and runs its own commands (doctor there)
            r.add(g, "commands", "ok", "a workbench: each app repo holds its own commands (run /sdlc:doctor in it)")
        elif scaffold.sdlc_scopes.codebase_problem(root, p.config):
            r.add(g, "commands", "fail", scaffold.sdlc_scopes.codebase_problem(root, p.config),
                  f"scaffold.py separated {separated}")
        else:
            contract = scaffold.cmd_contract(p, None)
            problems, tools = [], []
            for name, sc in contract["scopes"].items():
                where = "" if name == scaffold.ROOT_SCOPE else f"{name}: "
                problems += [where + x for x in sc["problems"]]
                if sc["missing"] and not scaffold.configured_advisory(p):  # advisory records no commands
                    problems.append(f"{where}no {', '.join(sc['missing'])} command")
                tools += [f"{where}{key} needs `{exe}`" for key, exe in sc["not_found"].items()]
            counted = len([n for n in contract["scopes"] if not (contract["monorepo"] and n == scaffold.ROOT_SCOPE)])
            r.add(g, "commands", "fail" if problems else "ok",
                  "; ".join(problems) if problems else
                  f"defined for {counted} {'package' if contract['monorepo'] else 'project'}"
                  f"{'s' if counted > 1 else ''}",
                  f"set them in .sdlc/config.json · {RUNBOOK} R13" if problems else None)
            if tools:
                r.add(g, "command tools", "warn", "not found on PATH: " + "; ".join(tools),
                      f"install the tool, or fix the command in .sdlc/config.json · {RUNBOOK} R13")
            runs = contract.get("runs") or {}
            unrun = [f"{'' if name == scaffold.ROOT_SCOPE else name + ': '}{key}"
                     for name, sc in contract["scopes"].items() for key in scaffold.verify_steps(p.config, name)
                     if not (runs.get(name, {}).get(key) or {}).get("ran")]
            if status["setup"] == "complete" and unrun:
                r.add(g, "commands run", "warn", "never run successfully since recorded: " + ", ".join(unrun),
                      f"python3 scripts/scaffold.py run-commands · {RUNBOOK} R13")
        try:
            accept_keys(r, root, scaffold.scopes(p.config))
        except ValueError:
            pass  # scopes config can't give (a package path out of a separated codebase): the commands row names it
        try:
            agents, cut = scaffold.agents_state(p), scaffold.codex_cut(p)
            recorded = ((p.lock or {}).get("merged") or {}).get(scaffold.AGENTS_MERGE)
            linked = (agents != "off" or recorded) and scaffold.fixed_problem(p, scaffold.AGENTS)
            if linked:
                r.add(g, "AGENTS.md", "warn", linked, "replace the link with a plain file, then scaffold.py agents")
            elif cut:
                r.add(g, "AGENTS.md", "warn", cut, "python3 scripts/scaffold.py agents after shortening")
            elif agents != "off":
                r.add(g, "AGENTS.md", "ok" if agents == "in_sync" else "warn",
                      f"the sdlc block matches its sources (hosts: {', '.join(scaffold.hosts(p))})"
                      if agents == "in_sync" else
                      "the sdlc block or its Claude Code mirror is out of date: some agents follow old instructions",
                      None if agents == "in_sync" else "python3 scripts/scaffold.py agents")
        except ValueError as e:
            r.add(g, "AGENTS.md", "fail", str(e), "fix the line, then python3 scripts/scaffold.py agents")
        cfg = scaffold.effective_config(p.config)
        if cfg.get("project", {}).get("kind") == "brownfield":
            import sdlc_scopes  # noqa: PLC0415  (the one baseline reader: Ship, scaffold, the trust anchor, CI)
            odd = sdlc_scopes.baseline_value_problem(cfg)
            b = os.path.join(root, sdlc_scopes.configured_baseline(root, cfg))
            if odd:
                r.add(g, "baseline", "warn", odd, "set `baseline` in .sdlc/config.json to the file's path, or remove it")
            else:
                r.add(g, "baseline", "ok" if os.path.exists(b) else "warn",
                      "present" if os.path.exists(b) else
                      "brownfield repo without a baseline: old failures will fail Review",
                      None if os.path.exists(b) else f"rerun the baseline step of /sdlc:setup · {RUNBOOK} R16")

    if status["setup"] == "complete" and sdlc_layout.docs_dir(root) is None:
        r.add(g, "layout", "warn", "sdlc documents are still in .sdlc/ (the layout before 1.7.0)",
              "run /sdlc:upgrade to move them to docs/sdlc or a location you choose")

    if os.path.isdir(os.path.join(root, ".sdlc")):
        # The control contract's runtime files (state.py, spec 12): setup adds these; repos set up before get them
        # from /sdlc:upgrade, which re-runs the gitignore step
        missing = not_ignored(root, [".sdlc/.work/", ".sdlc/state/*.json", ".sdlc/state/*.events.jsonl",
                                     ".sdlc/state/*.commands/"])
        contract = [x for x in missing if x != ".sdlc/.work/"]
        if ".sdlc/.work/" in missing:
            r.add(g, ".gitignore", "warn", ".sdlc/.work/ is not git-ignored (scratch files may get committed)",
                  "add `.sdlc/.work/` to .gitignore")
        elif contract:
            r.add(g, ".gitignore", "warn", "the control contract's files aren't git-ignored: "
                  + ", ".join(contract), "run /sdlc:upgrade (it re-runs setup's gitignore step)")
        else:
            r.add(g, ".gitignore", "ok", ".sdlc/.work/ and the control contract ignored", None)

    files = repo_files(root)
    advisory = scaffold.configured_advisory(p)  # advisory setup asks for no PRD or design system (ADR 0030)
    if (p.config or {}).get("storybook") is True:  # Storybook as the design system: a catalog must be there
        found = scaffold.storybook_found(p)
        problem = ("storybook is on but the design mode is impeccable, whose DESIGN.md is the system"
                   if scaffold.design_mode(p) == "impeccable" else
                   None if found else "storybook is on in .sdlc/config.json but there is no .storybook/ folder: the UI "
                   "review has no catalog") or scaffold.storybook_unrun(p)
        fix = (None if not problem else
               "/sdlc:setup design (turn Storybook off: impeccable keeps its own system)"
               if scaffold.design_mode(p) == "impeccable" else
               "set Storybook up (npx storybook init), or turn it off with /sdlc:setup design" if not found else
               'add "storybook" to verify.order in .sdlc/config.json (after "build")')
        r.add(g, "storybook", "warn" if problem else "ok", problem or "the design system's components live in Storybook",
              fix)
    if status["setup"] == "complete" and not advisory:
        prd = sdlc_layout.prd(root)
        has_prd = os.path.isfile(os.path.join(root, prd))
        r.add(g, "PRD", "ok" if has_prd else "warn",
              prd if has_prd else f"no product doc ({prd}): Define has no goals, non-goals or audience to start from",
              None if has_prd else "run the prd step of /sdlc:setup (or /sdlc:upgrade)")
        if scaffold.design_mode(p) == "impeccable":
            imp = scaffold.impeccable_status(root)
            guardrail = f".claude/hookify/{scaffold.IMPECCABLE_REPLACES}"
            if imp["state"] == "missing":
                r.add(g, "impeccable", "warn",
                      "design is impeccable but impeccable isn't installed: UI work falls back to builtin",
                      "npx impeccable install (or /plugin marketplace add pbakaus/impeccable)")
            elif imp["state"] == "disabled":
                r.add(g, "impeccable", "warn",
                      f"design is impeccable but the {imp['plugin']} plugin is off for this repo: none of its "
                      "commands load, so UI work falls back to builtin",
                      "/sdlc:setup design (or claude plugin enable " + imp["plugin"] + " --scope local), then restart")
            elif imp["hook"] and guardrail in (p.lock or {}).get("files", {}):
                r.add(g, "impeccable", "warn",
                      f"impeccable's detector hook runs here and {guardrail} still does the same check",
                      "/sdlc:setup design (it finishes the swap)")
            else:
                refused = None if imp["hook"] else scaffold.refused_config_hint(root)
                r.add(g, "impeccable", "ok", "enabled: UI design work goes through it" + (
                      "" if imp["hook"] else f"; {refused}" if refused
                      else "; its detector hook is off (/impeccable hooks on)"), None)
        enabled, sdlc_set_in = {}, None
        for rel in (scaffold.SETTINGS, scaffold.LOCAL_SETTINGS):  # the local file overrides the committed one
            plugins = scaffold.read_fixed_json(root, rel, {}).get("enabledPlugins")
            enabled.update(plugins if isinstance(plugins, dict) else {})
            if isinstance(plugins, dict) and scaffold.PLUGIN_KEY in plugins:
                sdlc_set_in = rel
        if enabled.get(scaffold.PLUGIN_KEY) is False:
            # Off here means no sdlc hook runs in this repo, guardrails included; doctor itself still runs from
            # the command line, so it's the one place that can say so
            elsewhere = scaffold.not_the_installed_copy()
            r.add(g, "sdlc plugin", "ok" if elsewhere else "warn",
                  f"off in {sdlc_set_in}, as expected: {elsewhere}" if elsewhere else
                  f"turned off for this repo in {sdlc_set_in}: no sdlc hook or guardrail runs here",
                  None if elsewhere else f'set "{scaffold.PLUGIN_KEY}": true in {sdlc_set_in}, then /reload-plugins')
        on = [c["id"] for c in scaffold.companions(p) if enabled.get(c["id"]) is True]
        if on:
            missing = [i for i in on if not scaffold.installed_plugins().get(i)]
            r.add(g, "companions", "warn" if missing else "ok",
                  f"enabled here but not installed: {', '.join(missing)}" if missing else ", ".join(on),
                  f"claude plugin install {missing[0]}" if missing else None)
        clash = {c["plugin"]: c for c in scaffold.conflicts() if c.get("plugin")}
        still_on = [i for i in scaffold.enabled_elsewhere(p)
                    if i.split("@", 1)[0] in clash and enabled.get(i) is not False]
        in_repo = scaffold.conflicts_in_repo(p)
        if still_on or in_repo:
            r.add(g, "conflicts", "warn",
                  "; ".join([f"{i} is on for this repo: {clash[i.split('@', 1)[0]]['why']}" for i in still_on]
                            + [f"{c['name']} ({', '.join(c['found'])}): {c['why']}" for c in in_repo]),
                  "python3 scripts/scaffold.py enable-plugin turns the plugin off for this repo only"
                  if still_on else "keep it, or remove its files from the repo (the team's call)")
        ui = scaffold.effective_config(p.config).get("areas", {}).get("ui", [])
        if any(glob_matches(x, files) for x in ui) and not advisory:
            design_system = sdlc_layout.paths(root)["design_system"]
            ds = os.path.exists(os.path.join(root, design_system))
            r.add(g, "design system", "ok" if ds else "warn",
                  design_system if ds else f"the repo has UI files but no {design_system}: UI work has no system to follow",
                  None if ds else "run the design-system step of /sdlc:setup (or /sdlc:upgrade)")

    rule_files, linked = repo_glob(root, ".claude/rules", "*.md")
    dead = []
    for path in rule_files:
        if os.path.basename(path).startswith("sdlc"):
            continue  # plugin policy rules wait for files to exist (e.g. no migrations yet); not a problem
        text, why = repo_text(root, os.path.relpath(path, root))
        if why:
            linked.append(why)
            continue
        paths = scaffold.rule_scope(text)  # the one `paths:` reader (CRLF handled)
        if paths and not any(glob_matches(x, files) for x in paths):
            dead.append(os.path.basename(path))
    if os.path.isdir(os.path.join(root, ".claude", "rules")):
        detail = "; ".join(x for x in ("match no files (never load): " + ", ".join(dead) if dead else "",
                                        not_read(linked) if linked else "") if x)
        r.add(g, "rules paths", "warn" if dead or linked else "ok", detail or "every scoped rule matches files",
              join_fixes("fix the rule's `paths:`" if dead else "", NOT_READ_FIX if linked else ""))

    local, linked = repo_glob(root, ".claude", "hookify.*.local.md")
    team, linked_team = repo_glob(root, ".claude/hookify", "*.md") if not linked else ([], [])
    hook_files, linked, bad = local + team, linked + linked_team, []
    try:
        from core.config_loader import load_rule_file, rule_problems
        for path in hook_files:
            rel = os.path.relpath(path, root)
            _, why = repo_text(root, rel)  # the engine opens it itself: only a plain, readable file reaches it
            if why:
                linked.append(why)
                continue
            rule = load_rule_file(path)
            if not rule:
                bad.append(f"{rel} (no valid frontmatter)")
                continue
            if rule.enabled:
                bad.extend(f"{rel} ({p})" for p in rule_problems(rule))
        n = len(hook_files)
        if n or linked:
            r.add(g, "hookify rules", "fail" if bad else "warn" if linked else "ok",
                  "; ".join(bad + ([not_read(linked)] if linked else [])) or f"{n} rules parse",
                  join_fixes(f"{RUNBOOK} R7" if bad else "", NOT_READ_FIX if linked else ""))
    except ImportError as e:
        r.add(g, "hookify rules", "skip", f"hookify engine not importable: {e}")

    if os.path.exists(os.path.join(root, "CLAUDE.md")) or os.path.islink(os.path.join(root, "CLAUDE.md")):
        text, why = repo_text(root, "CLAUDE.md")
        if why:
            r.add(g, "CLAUDE.md size", "warn", not_read([why]), NOT_READ_FIX)
        else:
            n = len(text.splitlines())
            r.add(g, "CLAUDE.md size", "ok" if n <= CLAUDE_MD_BUDGET else "warn",
                  f"{n} lines (budget {CLAUDE_MD_BUDGET})", None if n <= CLAUDE_MD_BUDGET else "/sdlc:knowledge-audit")

    idx = os.path.join(root, "knowledge", "index.md")
    if os.path.isdir(os.path.join(root, "knowledge")):
        text, why = repo_text(root, "knowledge/index.md") if os.path.lexists(idx) else (None, None)
        if why:
            r.add(g, "knowledge index", "warn", not_read([why]), NOT_READ_FIX)
        elif not os.path.exists(idx):
            r.add(g, "knowledge index", "warn", "knowledge/ has no index.md: tier-3 docs are invisible",
                  "sdlc:managing-knowledge")
        else:
            links = knowledge_links(text)
            broken = [l for l in links if not re.match(r"[a-z]+:", l) and not os.path.exists(
                os.path.normpath(os.path.join(os.path.dirname(idx), urllib.parse.unquote(l))))]
            r.add(g, "knowledge index", "warn" if broken else "ok",
                  "broken links: " + ", ".join(broken) if broken else f"{len(links)} links resolve",
                  "fix or remove the links" if broken else None)

    import objects  # the domain model (spec 13): a row only when config's `objects` is on
    try:
        model = objects.path(root)
    except ValueError:
        model = ".sdlc/config.json"
    if model:
        found = objects.check(root)
        unused = objects.unused_code_names(root)
        errors = [str(p) for p in found if p.severity == "error"]
        warnings = [str(p) for p in found if p.severity != "error"] + (
            [f"Code names in no tracked file but {model}: {', '.join(unused)}"] if unused else [])
        r.add(g, "objects", "fail" if errors else "warn" if warnings else "ok",
              "; ".join(errors + warnings) or model,
              "python3 <plugin>/scripts/objects.py check" if errors or warnings else None)

    states = sdlc_layout.features(root)
    if states:
        active, malformed, linked = [], [], []
        for name, f in sorted(states.items()):
            text, why = repo_text(root, f["state"])
            if why:
                linked.append(why)
            elif not re.search(r"^Status:\s*\S", text, re.M) or not re.search(r"^Current:\s*Stage\s*\d", text, re.M):
                malformed.append(name)
            elif re.search(r"^Status:\s*active\b", text, re.M | re.I):
                active.append(name)
        r.add(g, "features", "warn" if malformed or linked or len(active) > 1 else "ok",
              "; ".join(x for x in (f"{len(states)} features, active: {', '.join(active) or 'none'}",
                                    f"missing Status/Current: {', '.join(malformed)}" if malformed else "",
                                    not_read(linked) if linked else "") if x),
              join_fixes(f"{RUNBOOK} R8/R9" if malformed or len(active) > 1 else "", NOT_READ_FIX if linked else ""))
    fresh = os.path.join(root, ".sdlc", ".work", "verify-freshness.json")
    text, why = repo_text(root, ".sdlc/.work/verify-freshness.json") if os.path.lexists(fresh) else (None, None)
    if why:  # gitignored, but `git add -f` commits it, link and all
        r.add(g, "verify freshness", "warn", not_read([why]), NOT_READ_FIX)
    elif text is not None:
        try:
            st = json.loads(text)
            scopes = st.get("scopes") or {"": st} if isinstance(st, dict) else None
            if not isinstance(scopes, dict) or not all(
                    isinstance(s, dict) and isinstance(s.get("reason", ""), str) for s in scopes.values()):
                raise ValueError("not the freshness state's shape")
            stale = [(n + ": " if n not in ("", "(root)") else "") + s.get("reason", "")
                     for n, s in scopes.items() if s.get("stale")]
            r.add(g, "verify freshness", "ok", f"{st.get('feature')}: " + ("stale: " + "; ".join(stale)
                                                                        if stale else "fresh"))
        except ValueError:
            r.add(g, "verify freshness", "warn", "state file is corrupt (the hook recovers on the next full run)",
                  f"delete .sdlc/.work/verify-freshness.json · {RUNBOOK} R4")
    error = os.path.join(root, ".sdlc", ".work", "verify-freshness.error")
    text, why = repo_text(root, ".sdlc/.work/verify-freshness.error") if os.path.lexists(error) else (None, None)
    if why:
        r.add(g, "verify freshness hook", "warn", not_read([why]), NOT_READ_FIX)
    elif text is not None:
        r.add(g, "verify freshness hook", "warn", "its last run failed, so it didn't guard that turn: "
              + text.strip()[:200], "report it with the file's contents; the next clean run clears it")


def to_markdown(report):
    icon = {"ok": "✅", "warn": "⚠️", "fail": "❌", "skip": "·"}
    lines = ["| | Check | Detail | Fix |", "|---|---|---|---|"]
    for c in report["checks"]:
        lines.append(f"| {icon[c['status']]} | {c['group']} · {c['check']} | {c['detail']} | {c['fix'] or ''} |")
    s = report["summary"]
    lines += ["", f"**{s['fail']} failing, {s['warn']} warnings, {s['ok']} ok.**"]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--format", choices=["json", "md"], default="json")
    a = ap.parse_args(argv)
    root = os.path.abspath(a.root)
    r = Report()
    check_environment(r, root)
    check_plugin(r)
    check_repo(r, root)
    check_workbench(r, root)
    summary = {k: sum(1 for c in r.checks if c["status"] == k) for k in ("ok", "warn", "fail", "skip")}
    report = {"root": root, "checks": r.checks, "summary": summary, "problems": problems(r.checks)}
    sys.stdout.reconfigure(encoding="utf-8")  # a cp1252 pipe (Windows) can't encode the status emoji
    print(to_markdown(report) if a.format == "md" else json.dumps(report, indent=2, ensure_ascii=False))
    return 1 if summary["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
