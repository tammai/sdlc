#!/usr/bin/env python3
"""sdlc review budget (file name kept: hooks.json and the host adapters name it): Review's command budget (ADR 0012).

PreToolUse on Bash, PowerShell and Monitor, active only while an sdlc feature is in Stage 3 (Review), for every
caller (session, reviewers). A command that isn't one of the project's own (`commands` and
`packages[].commands` in .sdlc/config.json: install, build, lint, typecheck, test; extra arguments, builtins like
`cd <dir> &&` or quick reads beside them, `time` or `NAME=value` in front and a pipe into a filter like `tail` allowed,
nothing else chained):
  - Bash: is killed at 120 s (config `review_budget`, 30 to 590 s; a longer one only once the user accepted it). At its own `timeout` Claude Code moves a command to the background instead of killing
    it, which an agent can then poll, so the hook rewrites the command: `timeout -k 5 120 <command>` for one step
    (each stage of a pipe; leading `cd`, `export`, bare `VAR=value` steps, quick reads like `git log`, `git remote`
    or `tail -5` and the like stay as they are, so reads chain freely, on one line or several; `time` and `NAME=value`
    stay in front of the timeout), which the user's permission rules still match through the wrapper. The tool `timeout` becomes the budget plus 10 s, past the kill. Returned as `updatedInput` with
    no permission decision. Without a `timeout` binary (macOS without coreutils) only the tool `timeout` is lowered,
    to 120 s.
  - Bash that can't take the prefix (two timed steps, a loop that isn't `for NAME in <words>` over quick reads,
    subshells, `$(...)`, `&`), Bash with
    `run_in_background`, PowerShell and Monitor: denied with the reason. Wrapping the first in `bash -c` would hide
    it from the user's deny rules.
The project's own commands are left alone, and so is Ship's one call: the plugin's ship.py followed only by
`git commit`, `git push` and `gh pr create`, each after `&&`. Any error: no output.
"""
import json
import os
import re
import shlex
import shutil
import sys

import sdlc_layout  # sibling module: where feature state and sdlc documents live
import verify_freshness as vf  # sibling hook: project root

CAP_S = 120  # the default; config `review_budget` sets it per repo (sdlc_scopes.review_budget, ADR 0040)
GRACE_S = 10  # the tool's own timeout sits past the kill (cap + 5 s grace), so Claude Code never backgrounds it
# Git Bash ships coreutils' timeout; Python on Windows would find System32's timeout.exe (a pause command) instead
TIMEOUT_BIN = "timeout" if os.name == "nt" else next((t for t in ("timeout", "gtimeout") if shutil.which(t)), None)
# Builtins (which timeout can't run) and commands that need no limit: left as they are
UNTIMED = {"cd", "pushd", "popd", "export", "unset", "set", "shopt", "alias", "source", ".", ":", "true", "false",
           "echo", "printf", "exit"}
COMPOUND = {"if", "then", "else", "elif", "fi", "for", "while", "until", "do", "done", "case", "esac", "select",
            "function", "time", "{", "}", "(", ")", "[[", "!"}
# What a project command's output may be piped into and still count as the project's run (`npm test | tail -5`)
FILTERS = {"tail", "head", "grep", "tee", "cat", "sort", "uniq", "wc", "cut"}
CHAINABLE = UNTIMED - {"source", "."}  # beside a project command: `cd app && npm test; echo done`
# Quick reads that need no limit, so several can chain in one call (`git remote -v; tail -5 change.md`)
QUICK = {"tail", "head", "cat", "wc", "ls", "grep", "sort", "uniq", "cut", "tr", "diff", "cmp", "stat", "file", "pwd", "date",
         "basename", "dirname", "realpath", "readlink", "which", "mkdir", "shasum", "sha1sum", "sha256sum", "md5", "md5sum"}
QUICK_GIT = {"status", "log", "diff", "show", "branch", "remote", "rev-parse", "ls-files", "describe", "ls-tree",
             "hash-object", "cat-file", "merge-base", "rev-list", "diff-tree", "show-ref", "blame", "check-ignore"}
VERSION_OF = re.compile(r"^(python[\d.]*|node|npm|pnpm|yarn|go|cargo|ruby|git)$")  # `python3 --version`
FOLLOW = {"-f", "-F", "--follow", "--retry"}
BOOKKEEPING = re.compile(r"[/\\]((state|review_report|diff_stats)\.py)$")
SED_RANGE = re.compile(r"^(\d+|\$)(,(\d+|\$))?p$")
SHIP_STEP = re.compile(r"^(git[ \t]+(commit|push)|gh[ \t]+pr[ \t]+create)(\s|$)")
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
# `time` and `NAME=value` in front of a command stay in front of the kill: neither is a program `timeout` can run, and
# Claude Code's deny rules look past them
PREFIX = re.compile(r"""\s*(?:(?:time(?:\s+-p)?|[A-Za-z_]\w*=(?:[^\s'"\\$`()|&;<>]|'[^']*'|"[^"\\$`]*"|\$\w+|\$\{\w+\})*)\s+)*""")
VARIABLE = re.compile(r"\$(?:(\w+)|\{(\w+)\})")
# `for NAME in <words>`: a loop over a list ends; `while`, `until` and `for ((…))` need not
FOR = re.compile(r"^for\s+[A-Za-z_]\w*\s+in\s+[^;&|<>]+$")
PLUGIN_VERIFY = re.compile(r"""^python3?(?:\.exe)?[ \t]+(?:"([^"]+)"|([^ \t"]+))(?:[ \t]+[\w.=-]+)*\Z""")


def in_prove(root):
    return any(sdlc_layout.active_at(root, sdlc_layout.REVIEW))


def project_commands(root):
    """The project's own commands, a workbench's app repos' included (run as `cd <repo> && <command>`)."""
    import sdlc_scopes
    return [c.strip() for s in sdlc_scopes.command_sets(root) for c in s.values() if isinstance(c, str) and c.strip()]


def is_plugin_verify(command):
    """The plugin's own scripts/verify.py, alone: it runs only the project's commands and each acceptance test's own
    Run command, so it counts as the project's (ADR 0013). A lookalike path or anything chained after it doesn't."""
    if "\n" in command or "\r" in command:
        return False
    m = PLUGIN_VERIFY.match(command.strip())
    if not m:
        return False
    return vf.is_plugin_verify(m.group(1) or m.group(2))


def is_plugin_ship(step):
    """The plugin's own scripts/ship.py, spelled exactly as verify.py would be (it runs verify.py and state.py)."""
    try:
        words = shlex.split(step)
    except ValueError:
        return False
    if len(words) < 2 or not re.match(r"^python3?(?:\.exe)?$", words[0]) or not re.search(r"[/\\]ship\.py$", words[1]):
        return False
    return vf.is_plugin_verify(words[1][:-len("ship.py")] + "verify.py")


def is_ship_call(parts):
    """Ship's one call: the plugin's ship.py, then only the commit, push and PR it readies and quick reads, each after `&&`."""
    return (bool(parts) and is_plugin_ship(parts[0][0]) and all(sep == "&&" for _, sep in parts[:-1])
            and all(SHIP_STEP.match(step) or reads_only(step) for step, _ in parts[1:]))


def reads_only(step):
    try:
        words = shlex.split(step)
    except ValueError:
        return False
    return bool(words) and is_quick(words)


def is_project_command(command, commands):
    """Every step chained with &&, || or ; is a project command or a builtin like `cd`, piped only into a filter:
    anything else chained after one (`npm test && sleep 900`) would run unbounded under its name."""
    if is_plugin_verify(command):
        return True
    parts = [(step.strip(), sep) for step, sep in split_top_level(command) or []]
    if is_ship_call(parts):
        return True
    if not parts or any(sep == "&" for _, sep in parts):
        return False
    # A configured command may itself be a chain (`npm run build && npm test`): matched as a run of steps
    configured = [[(st.strip(), sep) for st, sep in split_top_level(c) or [(c, "")]] for c in commands]
    i, piped = 0, False
    while i < len(parts):
        step, sep = parts[i]
        if piped:
            if step.split(" ", 1)[0] not in FILTERS:
                return False
            i += 1
        elif step.split(" ", 1)[0] in CHAINABLE or runs_nothing_slow(step):
            i += 1
        else:
            bare = [(step[PREFIX.match(step).end():], sep)]  # `time npm test`, `CI=1 npm test`
            run = next((c for c in configured
                        if matches(parts[i:i + len(c)], c) or matches(bare + parts[i + 1:i + len(c)], c)), None)
            if not run:
                return False
            i += len(run)
            sep = parts[i - 1][1]
        piped = sep == "|"
    return True


def runs_nothing_slow(step):
    """A quick read, a comment or a bare `NAME=value` beside the project's command."""
    wrapped = wrap_step(step)
    return bool(wrapped) and not wrapped[1] and step.split(None, 1)[:1] not in (["."], ["source"])


def matches(steps, configured):
    """The steps are the configured chain, its last step with extra arguments allowed."""
    if len(steps) != len(configured):
        return False
    for k, ((step, sep), (want, want_sep)) in enumerate(zip(steps, configured)):
        last = k == len(configured) - 1
        if not (step == want or last and step.startswith(want) and step[len(want)].isspace()):
            return False
        if not last and sep != want_sep:
            return False
    return True


def split_top_level(command):
    """[(step, separator)] split at unquoted |, ||, &&, ;, & and newlines; None when the syntax is more than a flat list
    (a substitution, a heredoc) or its quoting is one this reader could get wrong (`$'...'`, a quote in a comment)."""
    parts, cur, quote, i = [], "", None, 0
    while i < len(command):
        ch, two = command[i], command[i:i + 2]
        if quote != "'" and (two == "$(" or ch == "`"):
            return None
        if ch == "\\" and quote != "'":
            cur, i = cur + two, i + 2
            continue
        if quote or ch in "'\"":
            quote = None if ch == quote else quote or ch
        elif two in ("<<", "<(", ">(", "$'"):
            return None
        elif ch == "#" and (not cur or cur[-1].isspace()):
            comment = re.match(r"[^\n]*", command[i:]).group(0)
            if re.search(r"['\"\\]", comment):
                return None
            cur, i = cur + comment, i + len(comment)
            continue
        elif two in ("&&", "||"):
            parts.append((cur, two))
            cur, i = "", i + 2
            continue
        # & inside a redirect (2>&1, &>, >&) separates nothing
        elif ch in "|;\n" or ch == "&" and command[i - 1:i] not in ("<", ">") and command[i + 1:i + 2] != ">":
            parts.append((cur, ch))
            cur, i = "", i + 1
            continue
        cur, i = cur + ch, i + 1
    return None if quote else parts + [(cur, "")]


def is_plugin_script(words):
    """The plugin's own state.py, review_report.py or diff_stats.py, at the path its verify.py has: they run no project
    code. A script with the same name anywhere else is an ordinary step."""
    if len(words) < 2 or not re.match(r"^python3?(?:\.exe)?$", words[0]):
        return False
    m = BOOKKEEPING.search(words[1])
    return bool(m) and vf.is_plugin_verify(words[1][:m.start(1)] + "verify.py")


def is_quick(words):
    """A read that ends on its own: `git -c` before the subcommand could run a pager or alias, `tail -f` never ends,
    and `sed` is a read only as `sed -n <lines>p`, since its scripts can write files (`w`, `-i`) or run commands (`e`)."""
    if words[0] == "git":
        rest = words[1:]
        while rest[:1] == ["-C"]:
            rest = rest[2:]
        return bool(rest) and (rest[0] in QUICK_GIT or rest == ["--version"])
    if len(words) == 2 and words[1] == "--version" and VERSION_OF.match(words[0]):
        return True
    if words[0] == "sed":
        return len(words) >= 3 and words[1] == "-n" and bool(SED_RANGE.match(words[2]))
    if words[0] == "find":  # a listing, unless an action runs a program, removes files or writes one
        return not any(re.match(r"-(exec|execdir|ok|okdir|delete|fprint|fprintf|fprint0|fls)$", w) for w in words[1:])
    if words[0] == "rg":  # Claude Code's rg is a shell function `timeout` can't exec; `--pre` runs a program per file
        return not any(w.startswith("--pre") for w in words[1:])
    return words[0] in QUICK and not (words[0] == "tail" and FOLLOW & set(words))


def already_bounded(words, cap):
    """`timeout -k 5 <n> …` with n at most the budget: the step carries its own kill."""
    return (len(words) > 4 and os.path.basename(words[0]) in ("timeout", "gtimeout", "timeout.exe")
            and words[1:3] == ["-k", "5"] and words[3].isdigit() and int(words[3]) <= cap)


def expand(words, known):
    """The words with each `$NAME` the same command set to plain text filled in: only to recognise the
    plugin's own scripts, since the shell may split a value into more words (`X="log -f"; tail $X`)."""
    return [VARIABLE.sub(lambda m: known.get(m.group(1) or m.group(2), m.group(0)), w) for w in words]


def wrap_step(step, cap=CAP_S, known=None):
    """(the step with the timeout in front, or the step itself; whether it is the chain's slow step), or None when it
    can't take one."""
    if step.lstrip().startswith("#"):
        return step, False
    lead = PREFIX.match(step).group(0)
    rest = step[len(lead):]
    try:
        words = shlex.split(rest)
    except ValueError:
        return None
    if not words or words[0] in UNTIMED or all(ASSIGNMENT.match(w) for w in words) or is_quick(words) \
            or is_plugin_script(expand(words, known or {})):
        return step, False  # bare `S=...` runs nothing: `$(...)` and backticks are refused before this
    if words[0] in COMPOUND or ASSIGNMENT.match(words[0]) or rest.startswith(("(", "{")):
        return None
    if already_bounded(words, cap):
        return step, True
    return f"{lead}{TIMEOUT_BIN} -k 5 {cap} {rest}", True


def learn(step, known, kept):
    """Note the plain-text variables a step of only `NAME=value` sets (`kept`: it runs, in this shell), and forget any
    other a step might change."""
    try:
        words = shlex.split(step)
    except ValueError:
        words = []
    if words and all(ASSIGNMENT.match(w) for w in words):
        for name, _, value in (w.partition("=") for w in words):
            known.pop(name, None)
            if kept and not re.search(r"[$`~*?]", value):
                known[name] = value
    elif words and words[0] in UNTIMED - {"cd", "echo", "printf", "true", "false", ":", "exit"} or words[:1] == ["read"]:
        known.clear()


def bounded(command, cap=CAP_S):
    """The command, killed at `cap` seconds, or None. One timed step (a pipeline counts as one): each of its commands gets the
    timeout in front, which permission rules see through. Nothing else is rewritten: hidden in `bash -c`, the command
    would slip past the user's deny rules."""
    parts = split_top_level(command)
    if parts and "&" not in (sep for _, sep in parts):
        wrapped, known, before = [], {}, ""
        depth = 0  # inside `for NAME in …; do …; done`: only steps that end on their own, since a limit there is per turn
        for step, sep in parts:
            body = re.sub(r"^\s*do\b", "", step, count=1) if depth else step
            if FOR.match(body.strip()) and sep in (";", "\n"):
                depth, w = depth + 1, (step, False)
            elif depth and body.strip() == "done":
                depth, w = depth - 1, (step, False)
            elif depth:
                w = wrap_step(body, cap, known)
                w = (step, False) if w and not w[1] and w[0] == body else None
            else:
                w = wrap_step(step, cap, known)
            wrapped.append((w, sep))
            learn(step, known, before in ("", ";", "&&", "\n") and sep != "|")
            before = sep
        timed_steps, in_pipe = 0, False
        for w, sep in wrapped:
            if w is None:
                break
            timed_steps += w[1] and not in_pipe
            in_pipe = sep == "|" and (in_pipe or w[1])
        else:
            if timed_steps <= 1:
                return "".join(w[0] + sep for w, sep in wrapped)
    return None


# A project's long suite that isn't one of the five (`pnpm test:e2e`) is killed mid-run, and what it started stays
OWN_SUITE = ("A suite of the project's own that needs longer (an end-to-end run) is the project's once "
             "`.sdlc/config.json` `commands` names it (`\"e2e\": \"<command>\"`): that is the user's change to make, "
             "so ask them; until then run it in parts that each fit.")


def deny(reason):
    return {"permissionDecision": "deny", "permissionDecisionReason": reason}


def main():
    data = json.load(sys.stdin)
    tool = data.get("tool_name")
    if tool not in ("Bash", "PowerShell", "Monitor"):
        return
    root = vf.project_root(data.get("cwd"))
    import sdlc_scopes  # noqa: PLC0415
    if not root or sdlc_scopes.advisory_from(root) or not in_prove(root):
        return
    tin = data.get("tool_input") or {}
    command = str(tin.get("command") or "")
    if is_project_command(command, project_commands(root)):
        return
    cap = sdlc_scopes.review_budget(sdlc_scopes.gate_root(root) or root)
    wrapped = bounded(command, cap) if TIMEOUT_BIN else None
    if tool == "Monitor":
        out = deny("sdlc: in Review there is no waiting on a run: only the project's own commands run in the "
                   f"background. Run the check once, in the foreground, with Bash (killed at {cap} s).")
    elif tool == "PowerShell":
        out = deny("sdlc: in Review, run commands other than the project's own with the Bash tool, where they are "
                   f"killed at {cap} s.")
    elif tin.get("run_in_background"):
        out = deny("sdlc: in Review, only the project's own commands run in the background. Run this in the "
                   f"foreground (killed at {cap} s) instead of starting it and polling. " + OWN_SUITE)
    elif TIMEOUT_BIN and wrapped is None:
        out = deny(f"sdlc: in Review, a command other than the project's own runs one step at a time, killed at {cap} s: "
                   "no subshells, `$(...)`, `&`, two slow steps chained or a loop that runs more than quick reads "
                   "(reads like `git log` or `tail -5` chain freely, in a `for … in` loop too). Split it into separate calls; write a file with the Edit or Write tool, not a "
                   "heredoc.")
    elif TIMEOUT_BIN and wrapped == command:
        return  # every step ends on its own or carries its kill; auto mode reviews a rewritten command again
    elif TIMEOUT_BIN:
        out = {"updatedInput": dict(tin, command=wrapped, timeout=(cap + GRACE_S) * 1000)}  # replaces the input
        if isinstance(tin.get("timeout"), (int, float)) and tin["timeout"] > (cap + GRACE_S) * 1000:
            # the caller asked for longer than it gets: say so with the result, or exit 124 mid-suite explains nothing
            out["additionalContext"] = (f"sdlc: in Review this command is killed at {cap} s (exit 124), not at the "
                                        "timeout asked for; a server it started may still be running. " + OWN_SUITE)
    elif not isinstance(tin.get("timeout"), (int, float)) or tin["timeout"] > cap * 1000:
        out = {"updatedInput": dict(tin, timeout=cap * 1000)}
    else:
        return
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", **out}}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
