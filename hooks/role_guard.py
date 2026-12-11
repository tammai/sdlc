#!/usr/bin/env python3
"""sdlc role guard: recorded acceptance tests stay read-only, and the plugin's own subagents stay in their role.

PreToolUse on file tools (roles, main()).
Recorded acceptance tests (spec 03 S3), for every caller: bundle_problem(), which hooks/pretooluse.py calls on the
edit tools, Bash, PowerShell and Monitor, for every host (so a repo without a bundle runs no extra hook): in a repo with
acceptance/manifest.json, denies a file tool writing the manifest or a test it lists, and a shell command whose text
writes, moves or removes one (a redirect, tee, sed -i, cp/mv, rm, truncate, git checkout/restore/rm, PowerShell write
cmdlets; through cd, git -C and bash -c too). It reads command text only: a program that opens the file itself isn't
seen (a guard is not a sandbox).
Read-only repos of a workbench: read_only_problem(), also called from hooks/pretooluse.py, denies the same writes into
a `write: false` repo's folder (and touch, mkdir, and git commands that change that repo), naming its owner, and
into a repo the read-only watch still holds as read-only after workbench.json made it writable, until the user
accepts.
Roles: Claude Code names the subagent making a call in `agent_type` (`sdlc:<agent>`); calls from the main session
or other plugins' agents get no output from this part. Denies, with the reason the agent sees:
  - a reviewer editing any file but its report under .sdlc/.work/findings/: reviewers report, they don't fix
  - team mode's analyst writing anything but a feature's change file, state file and work folder, and objects.md; its builder writing a change file (or a Windows short name or stream path, which could be one), a reviewer's
    report or a state file; its releaser writing product
    code (anything but the record, knowledge/, CLAUDE.md, AGENTS.md, CHANGELOG.md, .claude/rules/ and hookify rules)
  - the qa-tester reading or searching project files other than .sdlc/, the docs folder (docs_dir) and READMEs, or
    writing anything but qa-report.md and .sdlc/.work/qa/
Paths outside the project (scratch dirs) are left alone. A session started in a folder above sdlc repos is judged
against the repo a call's path is in (sdlc_layout.target_repo). For roles, Bash stays open to all of them: they need it
for git, tests and running the software, so that part of each role is still instructions. Any error: no output.
"""
import fnmatch
import functools
import json
import os
import re
import shlex
import sys

import sdlc_layout  # sibling module: where feature state and sdlc documents live

# Define's explorers write only their report too
REVIEWERS = {"code-explorer", "code-reviewer", "comment-analyzer", "feature-reviewer",
             "pr-test-analyzer", "silent-failure-hunter", "type-design-analyzer", "ui-reviewer"}
WRITES = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
READS = {"Read", "Grep", "Glob"}


def rel_path(root, tool_input, cwd):
    path = tool_input.get("file_path") or tool_input.get("notebook_path") or tool_input.get("path") or cwd or root
    rel = os.path.relpath(os.path.abspath(os.path.join(cwd or root, path)), root).replace(os.sep, "/")
    # None: outside the project. A segment test, so `..hidden/` and `..env` stay inside (as scaffold.rel())
    return None if rel == ".." or rel.startswith("../") else rel


def problem(agent, tool, rel, root):
    if rel is None:
        return None
    docs = sdlc_layout.docs_dir(root)
    in_sdlc = rel == ".sdlc" or rel.startswith(".sdlc/") or bool(docs) and (rel == docs or rel.startswith(docs + "/"))
    # Reports go in a feature's folder only: .sdlc/<feature>/ (old layout), .sdlc/state/<feature>/ (its work folder) or
    # a pre-2.0 <docs>/intents/<feature>/, never elsewhere in the docs and never beside the state files themselves
    folder, _, _ = rel.rpartition("/")
    # Case-folded, trailing dots and spaces dropped: Windows and macOS would open .sdlc/STATE/ as .sdlc/state/
    parts = [p.rstrip(". ").lower() for p in folder.split("/")]
    in_reports = (len(parts) == 2 and parts[0] == ".sdlc" and parts[1] not in ("state", ".work")
                  or len(parts) == 3 and parts[:2] == [".sdlc", "state"] and parts[2] not in ("", ".work")
                  or bool(docs) and folder.startswith(docs + "/intents/") and "/" not in folder[len(docs + "/intents/"):])
    # Windows short names (WORK~1 for .work) and stream syntax (a:b) reach a folder by another spelling
    plain = not any(c in rel for c in "~:")
    in_reports = in_reports and plain
    findings = rel.startswith(".sdlc/.work/findings/") and plain  # its report, by path
    if agent in REVIEWERS and tool in WRITES and not findings:
        return (f"sdlc: {agent} reports findings; it doesn't edit files. Write your report under "
                ".sdlc/.work/findings/ and put the fix in it.")
    # Team mode's stage agents (config `team`): the analyst writes the record, the builder never rewrites its criteria,
    # the releaser ships without touching product code
    place = team_place(rel, root) if agent in ("analyst", "builder", "releaser") else None
    if agent == "analyst" and tool in WRITES and place not in ("change", "record"):
        return ("sdlc: the analyst writes the feature's change file, its state file and work files (and objects.md), "
                "nothing else: the builder writes code and tests, and config is the user's.")
    if agent == "builder" and tool in WRITES and place == "odd":
        return ("sdlc: a Windows short name or stream path could be the change file, which the builder doesn't write: "
                "use the file's plain name.")
    if agent == "builder" and tool in WRITES and place in ("change", "stray"):
        return ("sdlc: the builder doesn't write the change file: its criteria are the analyst's and its ## Review the "
                "coordinator's. Raise what's wrong with it in your report.")
    if agent == "builder" and tool in WRITES and builder_off_limits(rel):
        return ("sdlc: the builder doesn't write the reviewers' reports or the state file: a review's findings are "
                "its reviewer's, and the state changes through state.py.")
    if agent == "releaser" and tool in WRITES and not (in_sdlc and plain or shipping(rel) or app_shipping(rel, root)):
        return ("sdlc: the releaser ships: Learn's lessons (knowledge/, CLAUDE.md, .claude/rules/, hookify rules), "
                "CHANGELOG.md and the record, never product code. A code fix goes back to the builder.")
    if agent == "qa-tester":
        if tool in WRITES and not (rel.endswith("/qa-report.md") and in_reports or rel.startswith(".sdlc/.work/qa/")):
            return "sdlc: the qa-tester writes only qa-report.md and scratch files under .sdlc/.work/qa/."
        readme = os.path.basename(rel).upper().startswith("README")
        if tool in READS and not (in_sdlc or readme):
            return ("sdlc: the qa-tester tests the software without reading its code. Use the spec, quickstart, "
                    "contracts, README and the running software.")
    return None


RESERVED = {"ci", "lint", "capabilities", "state"}  # the scaffold's own folders under .sdlc/, never a feature's


def odd(rel, root):
    """A Windows short name (`SDLC~1`) or stream (`a:b`) that could reach .sdlc/ or the docs folder by another
    spelling: a `~<digit>` within the record folders' depth, or either one in a path that canon() puts inside them."""
    c = canon(rel) or ""
    docs = canon(sdlc_layout.docs_dir(root) or "")
    inside = c == ".sdlc" or c.startswith(".sdlc/") or bool(docs) and (c + "/").startswith(docs + "/")
    segs = rel.replace("\\", "/").split("/")
    depth = docs.count("/") + 1 if docs else 1
    short = [i for i, seg in enumerate(segs) if re.search(r"~\d", seg)]
    return bool(short) and (inside or short[0] < depth) or ":" in rel and inside


def team_place(rel, root):
    """Where a path sits for team mode's analyst and builder, judged in canon() spelling (another case, trailing dots
    or a `..` reach the same file): "change" for a feature's change file (either layout), "record" for the rest of
    what Define writes (a feature's state file and work folder, objects.md), "stray" for a path shaped like an
    old-layout change file in a folder no feature owns (denied to both), "odd" for a short name or stream that
    could name any of them (odd()), None for anything else (config, the hooks' records in .sdlc/.work/, the
    scaffold's own folders under .sdlc/, the shared docs). An old-layout `.sdlc/<f>/` is a feature's when it holds
    a state or change file, or, in a repo without `docs_dir`, doesn't exist yet."""
    if odd(rel, root):
        return "odd"
    if any(ch in rel for ch in ":") or re.search(r"~\d", rel):
        return None  # outside the record: not the analyst's, and the builder's as any product path
    c = canon(rel)
    if not c:
        return None
    parts = c.split("/")
    docs = canon(sdlc_layout.docs_dir(root) or "")
    feature = len(parts) >= 3 and re.fullmatch(r"[a-z0-9][a-z0-9-]*(\.md)?" if parts[1] == "state" else r"[a-z0-9][a-z0-9-]*",
                                                parts[2 if parts[1] == "state" else 1])
    if parts[0] != ".sdlc" or not feature or parts[1] != "state" and parts[1] in RESERVED:
        feature = None
    shaped = bool(feature) and parts[1] != "state" and len(parts) == 3 and parts[2] == "change.md"
    if feature and parts[1] != "state":
        folder = os.path.join(root, ".sdlc", parts[1])
        if not (os.path.isfile(os.path.join(folder, "state.md")) or os.path.isfile(os.path.join(folder, "change.md"))
                or not docs and not os.path.lexists(folder)):
            feature = None
    if docs and c.startswith(docs + "/changes/") and c.endswith(".md") and c.count("/") == docs.count("/") + 2 or (
            feature and parts[1] != "state" and len(parts) == 3 and parts[2] == "change.md"):
        return "change"
    if shaped:
        return "stray"  # shaped like an old-layout change file in a folder no feature owns: the builder's deny holds
    if feature and (parts[1] != "state" or len(parts) > 3 or parts[2].endswith(".md")):
        return "record"
    return "record" if c in objects_files(root) else None


def builder_off_limits(rel):
    """The reviewers' reports (.sdlc/.work/findings/) and a feature's state file (either layout), in canon()
    spelling: the builder fixes what a review found but never rewrites the review or the gate log."""
    c = canon(rel) or ""
    parts = c.split("/")
    return (c.startswith(".sdlc/.work/findings/")
            or len(parts) == 3 and parts[:2] == [".sdlc", "state"] and parts[2].endswith(".md")
            or len(parts) == 3 and parts[0] == ".sdlc" and parts[1] not in RESERVED | {".work"} and parts[2] == "state.md")


def objects_files(root):
    """The domain model's file in canon() spelling: the default places, and a path config's `objects` names when
    objects.py would take it (a .md file inside the repo, not in .git, .claude or .sdlc, no link out)."""
    out = {".sdlc/objects.md", canon(f"{sdlc_layout.docs_dir(root) or '.sdlc'}/objects.md")}
    try:
        import sdlc_scopes  # noqa: PLC0415
        named = sdlc_scopes._config(root).get("objects")
        if isinstance(named, str) and named.lower().endswith(".md") and not os.path.isabs(named) \
                and not re.match(r"[A-Za-z]:|[\\/]", named):
            c = canon(named)
            real = os.path.realpath(os.path.join(root, named))
            top = os.path.realpath(root)
            barred = (".git", ".claude", ".sdlc")
            inside = os.path.commonpath([real, top]) == top
            leads = canon(os.path.relpath(real, top).replace(os.sep, "/")) if inside else None
            if c and leads and c.split("/")[0] not in barred and leads.split("/")[0] not in barred \
                    and not any(ch in named for ch in ":~"):
                out.add(c)
    except Exception:
        pass
    return out


def app_shipping(rel, root):
    """In a workbench, a Learn file inside a writable repo the manifest lists, judged from that repo's folder (an app
    repo without its own config is judged against the workbench); never a read-only repo's or an unlisted folder's."""
    try:
        import sdlc_scopes  # noqa: PLC0415
        if not sdlc_scopes.is_workbench(root):
            return False
        head, _, rest = (canon(rel) or "").partition("/")
        writable = {canon(r["name"]) for r in sdlc_scopes.manifest(root) if r["write"]}
        return bool(rest) and head in writable and ":" not in rel and not re.search(r"~\d", rel) and shipping(rest)
    except Exception:
        return False


def shipping(rel):
    """A file Ship's Learn and changelog write: knowledge/, a CLAUDE.md, AGENTS.md or CHANGELOG.md anywhere,
    .claude/rules/ and hookify rules (in canon() spelling, so case folds only where the file system does)."""
    c = canon(rel)
    if ":" in rel or re.search(r"~\d", rel) or not c:
        return False
    name = c.rsplit("/", 1)[-1]
    names = {canon(n) for n in ("CHANGELOG.md", "CLAUDE.md", "AGENTS.md")}
    return (c.startswith("knowledge/") or name in names or c.startswith(canon(".claude/rules") + "/")
            or c.startswith(canon(".claude") + "/hookify.") and c.count("/") == 1)


# --- recorded acceptance tests (spec 03 S3): read-only for everyone ---------------------------------------------

MANIFEST = "acceptance/manifest.json"
# Windows and macOS file systems ignore case: ACCEPTANCE/Manifest.json is the same file there
FOLD_CASE = os.path.normcase("A") == "a" or sys.platform == "darwin"
SHELLS = {"bash", "sh", "zsh", "dash", "pwsh", "powershell", "cmd"}
PREFIXES = {"sudo", "env", "command", "xargs", "nohup", "time", "exec", "builtin"}
# Write verbs. Every operand counts for these (a move takes the source away too) ...
ANY_OPERAND = {"rm", "unlink", "shred", "truncate", "tee", "mv", "move",
               "set-content", "add-content", "out-file", "clear-content", "remove-item", "new-item", "rename-item",
               "move-item", "sc", "ac", "clc", "ri", "del", "erase", "rd", "rmdir", "ni", "rni", "mi"}
# ... a move or a removal of a folder takes what is inside it (a move's destination is checked as a copy's) ...
WHOLE_TREE = {"mv", "move", "move-item", "mi", "rename-item", "rni", "rd", "rmdir"}
MOVES = {"mv", "move", "move-item", "mi"}
# ... and only the destination counts for a copy
COPY = {"cp", "install", "ln", "rsync", "copy-item", "cpi", "copy"}
# A read-only repo (folder mode) also counts these: they create or change files in it ...
FOLDER_WRITES = {"touch", "mkdir", "md", "chmod", "chown"}
# ... and git commands that change a repo run inside it (pull and fetch stay open: they only follow upstream)
GIT_REPO_WRITES = {"commit", "push", "add", "am", "cherry-pick", "revert", "merge", "rebase", "stash", "tag",
                   "clean", "rm", "mv", "apply", "reset", "commit-tree", "update-ref", "switch", "worktree", "notes",
                   "submodule", "gc", "prune", "init", "update-index"}
# `git remote` with these changes where the repo pushes; `git config` with these, or a key and a value, writes
GIT_REMOTE_WRITES = {"add", "remove", "rm", "rename", "set-url", "set-head", "set-branches"}
GIT_CONFIG_WRITES = {"--unset", "--unset-all", "--add", "--replace-all", "--rename-section", "--remove-section",
                     "-e", "--edit"}
# `git branch` with only these lists branches; anything else (a name, -d, -m, -f) changes them
GIT_BRANCH_READS = {"-a", "--all", "-r", "--remotes", "-v", "-vv", "--verbose", "--list", "-l", "--show-current",
                    "--no-color", "--color"}
# Commands that move the folder later commands (and their redirects) run in
CHDIR = {"cd", "pushd", "chdir", "set-location", "sl", "push-location"}


def canon(rel):
    """A repo-relative path in one spelling: `.` and `..` resolved, no trailing dots or spaces and no NTFS stream
    (`file::$DATA`) on a segment, case-folded where the file system ignores case."""
    parts = []
    for seg in rel.replace("\\", "/").split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            if not parts:
                return None
            parts.pop()
            continue
        seg = seg.split(":", 1)[0].rstrip(". ")
        parts.append(seg.lower() if FOLD_CASE else seg)
    return "/".join(parts)


def protected_paths(root):
    """The manifest and every test it lists, in canon() spelling; None when the repo has no bundle."""
    path = os.path.join(root, MANIFEST)
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            manifest = json.load(f)
    except (OSError, ValueError):
        manifest = None
    tests = manifest.get("tests") if isinstance(manifest, dict) else None
    paths = {MANIFEST} | {"acceptance/" + t["path"].lstrip("/") for t in tests or []
                          if isinstance(t, dict) and isinstance(t.get("path"), str)}
    return {c for c in (canon(p) for p in paths) if c}  # a path above the repo protects nothing here


def hits(root, cwd, operand, protected, tree=False, folders=False):
    """The operand (a path, folder or glob, from `cwd`) names a protected file, or with `tree` a folder holding one.
    With `folders`, the protected entries are folders and any path at or under one counts (links resolved)."""
    if not operand or operand.startswith("-"):
        return False
    operand = operand.strip("\"'").replace("\\", "/")
    full = operand if os.path.isabs(operand) or re.match(r"^[A-Za-z]:/", operand) else \
        os.path.join(cwd or root, operand)
    try:
        rel = os.path.relpath(os.path.normpath(full), root)
    except ValueError:  # another drive: not in the repo
        return False
    c = canon(rel)
    if c is None:
        return False
    glob = any(ch in c for ch in "*?[")
    for p in protected:
        if c == p or tree and (c == "" or p.startswith(c + "/")) or folders and c.startswith(p + "/"):
            return True
        if glob:
            g, s = c.split("/"), p.split("/")
            depth_ok = len(g) == len(s) or tree and len(g) < len(s) or folders and len(g) > len(s)
            if depth_ok and all(fnmatch.fnmatchcase(a, b) for a, b in zip(s, g)):
                return True
    if folders and not glob:  # through a link to the folder (the path itself may not exist yet)
        real = os.path.normcase(os.path.realpath(full))
        for p in protected:
            target = os.path.normcase(os.path.realpath(os.path.join(root, p)))
            if real == target or real.startswith(target.rstrip(os.sep) + os.sep):
                return True
    # Another name for the same file: a short name (ACCEPT~1), a link
    if not glob and os.path.exists(full):
        for p in protected:
            target = os.path.join(root, p)
            try:
                if os.path.exists(target) and os.path.samefile(full, target):
                    return True
                if tree and os.path.isdir(full) and os.path.realpath(target).startswith(
                        os.path.realpath(full).rstrip(os.sep) + os.sep):
                    return True
            except OSError:
                pass
    return False


# Words that open or continue a compound command: the command they lead runs as if they weren't there
KEYWORDS = {"!", "{", "}", "if", "then", "else", "elif", "do", "while", "until", "fi", "done", "coproc"}


class TooDeep(Exception):
    """Substitutions nested past MAX_NEST: the guard denies rather than guess (a hook error would let it through)."""


class Unreadable(TooDeep):
    """Shell syntax the lexer reads differently from the shell, so a write could hide in it: ANSI-C `$'…\\'…'`, a
    substitution inside `$(( ))` or an array subscript, zsh's clobber redirects. Denied like TooDeep rather than
    parsed: a wider parser is a new place for the two readings to differ."""


MAX_NEST = 24
TOO_DEEP = "(substitutions nested too deep to check)"
SUB = "__sdlc_sub__"  # what a substitution leaves in its command's words
# hooks/read_only_watch.py, its baseline and marker, and its data folder: a call naming any of them is denied in a
# workbench, so the agent can't feed the watch a fake accept or remove what it compares against (best effort: a
# deliberate agent can still spell around a text check)
WATCH_FILES = ("read-only-baseline", "read-only-seeded", "read_only_watch", "claude_plugin_data", ".cache/sdlc")


def deep_reason(found):
    """The deny reason when a command was too deeply nested to check, else None."""
    return ("sdlc: this command nests substitutions too deep, or uses shell syntax the guard can't read the way the "
            "shell does ($'…\\'…', a substitution inside $(( )), zsh's >! or >>|), so it can't "
            "check what it writes: "
            "split it into simpler commands in plain syntax.") if found == TOO_DEEP else None


def lex(command, dialect="sh"):
    """[(simple command, its redirect targets)] of a command line in a shell's own syntax (`sh`, `ps` for PowerShell,
    `cmd`), split on ; & | && || and newlines outside quotes, so a `>` in a commit message is text. Each target stays
    with its own command, so it resolves against the folder a `cd` before it moved to. A subshell, and every command
    substitution (`$( )`, backticks, `<( )`; PowerShell's `$( )`), comes inline between ("(", None) and (")", None),
    so a `cd` inside it ends with it; the substitution leaves SUB in its command's text. Comments, `\\`-newline
    continuations and here-doc bodies are never commands; `case` patterns' `)` close nothing."""
    # a workbench checks one command once per guarded repo and both backslash readings: lex it once
    return [(part, list(t) if isinstance(t, tuple) else t) for part, t in _lex_cached(command, dialect)]


@functools.lru_cache(maxsize=64)
def _lex_cached(command, dialect):
    events, _ = _lex(command, 0, None, dialect, 0)
    return tuple((part, tuple(t) if isinstance(t, list) else t) for part, t in events)


WORD_STOPS = " \t\n;|&<>()"  # what ends a bare shell word


def word_end(s, k, escape=False):
    """Where the shell word starting at s[k] ends: quoted and bare runs joined, up to a WORD_STOPS character;
    `escape` steps over a backslash and the character after it (a redirect target's `\ `)."""
    while k < len(s) and s[k] not in WORD_STOPS:
        if s[k] in "\"'":
            end = s.find(s[k], k + 1)
            k = len(s) if end < 0 else end + 1
        else:
            k += 2 if escape and s[k] == "\\" else 1
    return k


def _lex(s, i, stop, dialect, nest):
    if nest > MAX_NEST:
        raise TooDeep()
    events, buf, targets, quote, stack, heredocs, strings = [], [], [], None, [], [], []
    esc = {"sh": "\\", "ps": "`", "cmd": "^"}[dialect]
    quotes = "\"" if dialect == "cmd" else "\"'"

    def flush():
        text = "".join(buf)
        if text.strip() or targets:
            events.append((text, list(targets)))
        events.extend((word, "heredoc") for word in strings)  # read as commands when the command is a shell
        buf.clear()
        targets.clear()
        strings.clear()

    def at_word_start():
        """After a real blank, operator or newline: not one the escape char escapes (`a\\;#x`), and not the newline
        of a line continuation (`a\\` + newline + `#x`), which both leave the `#` mid-word for the shell."""
        if i == 0:
            return True
        if s[i - 1] not in " \t\n;|&()":
            return False
        k, n = i - 2, 0
        while k >= 0 and s[k] == esc:
            k, n = k - 1, n + 1
        return n % 2 == 0

    def command_start():
        words = "".join(buf).split()
        return not words or words[-1] in KEYWORDS

    def substitute(j, close, raw_from=None):
        """The commands from j to `close`, inline as a subshell; the command's text gets SUB, or with raw_from (a
        PowerShell expression, part of its command's words) the text itself."""
        inner, end = _lex(s, j, close, dialect, nest + 1)
        scoped = dialect == "sh"  # a PowerShell expression's Set-Location lasts
        events.extend(([("(", None)] if scoped else []) + inner + ([(")", None)] if scoped else []))
        buf.append(SUB if raw_from is None else s[raw_from:end])
        return end

    def matching(j, opener, closer):
        """The index just past the `closer` that balances the `opener` at j (the end of s when none does)."""
        depth = 0
        while j < len(s):
            if s.startswith(opener, j):
                depth, j = depth + 1, j + len(opener)
            elif s.startswith(closer, j):
                depth, j = depth - 1, j + len(closer)
                if depth == 0:
                    return j
            else:
                j += 1
        return len(s)

    while i < len(s):
        ch = s[i]
        if quote == "'" or (quote == '"' and dialect == "cmd"):  # no escapes or substitutions inside
            buf.append(ch)
            quote = None if ch == quote else quote
            i += 1
            continue
        if ch == esc:
            if i + 1 < len(s) and s[i + 1] == "\n":  # a line continuation: the command goes on
                i += 2
                continue
            if dialect == "ps":  # PowerShell's escape, spelled the way shlex reads one
                buf.append("\\" + s[i + 1] if i + 1 < len(s) else "")
            else:
                buf.append(s[i:i + 2] if dialect == "sh" else s[i + 1:i + 2])
            i += 2
            continue
        if quote == '"':
            if ch == '"':
                quote = None
                buf.append(ch)
                i += 1
            elif s.startswith("$(", i) and dialect in ("sh", "ps"):
                i = substitute(i + 2, ")")
            elif ch == "`" and dialect == "sh":
                i = substitute(i + 1, "`")
            else:
                buf.append(ch)
                i += 1
            continue
        # Outside quotes
        if stop == "`" and ch == "`":
            flush()
            return events, i + 1
        if dialect == "ps" and (s.startswith("@'", i) or s.startswith('@"', i)):  # a here-string: data
            closer = "\n" + s[i + 1] + "@"
            end = s.find(closer, i + 2)
            i = len(s) if end < 0 else end + len(closer)
            buf.append(SUB)
            continue
        if dialect == "sh" and s.startswith("$'", i) and not (i and s[i - 1] == "$"):  # `$$'x'`: the PID, then 'x'
            close = s.find("'", i + 2)
            if close < 0 or s[close - 1] == "\\":  # only `\'` makes ANSI-C quoting end elsewhere than '…' does
                raise Unreadable()
        if ch in quotes:
            quote = ch
            buf.append(ch)
        elif ch == "#" and dialect != "cmd" and at_word_start():
            nl = s.find("\n", i)
            i = len(s) if nl < 0 else nl
            continue
        elif dialect == "ps" and s.startswith("<#", i):
            end = s.find("#>", i + 2)
            i = len(s) if end < 0 else end + 2
            continue
        elif dialect == "sh" and (s.startswith("$((", i) or s.startswith("((", i) and command_start()) \
                and s.find("))", i) >= 0:  # unbalanced: read as the subshells it opens
            end = matching(i + (s[i] == "$"), "((", "))")  # arithmetic: its `<<` is a shift, not a here-doc
            if re.search(r"\$\((?!\()", s[i + 2:end]) or "`" in s[i:end]:  # `$((` inside is more arithmetic
                raise Unreadable()  # a substitution in arithmetic runs; read as text here, it would hide a write
            buf.append(s[i:end])
            i = end
            continue
        elif s.startswith("$(", i) and dialect in ("sh", "ps"):
            i = substitute(i + 2, ")")
            continue
        elif dialect == "sh" and (s.startswith("<(", i) or s.startswith(">(", i)):
            i = substitute(i + 2, ")")
            continue
        elif ch == "`" and dialect == "sh":
            i = substitute(i + 1, "`")
            continue
        elif ch == "\n":
            flush()
            i += 1
            for delim, dash in heredocs:  # the bodies that start on the next line: data, unless a shell reads them
                start, j, closed = i, i, False
                while j < len(s):
                    nl = s.find("\n", j)
                    line = s[j:] if nl < 0 else s[j:nl]
                    end = j
                    j = len(s) if nl < 0 else nl + 1
                    if (line.lstrip("\t") if dash else line).rstrip("\r") == delim:
                        closed = True
                        break
                if not closed:  # a body that never ends: everything after it is still checked as commands
                    break
                events.append((s[start:end], "heredoc"))
                i = j
            heredocs.clear()
            continue
        elif ch in ";|&":
            flush()
        elif dialect == "ps" and ch == "(":
            i = substitute(i + 1, ")", raw_from=i)  # an expression: its own command, and part of this one's words
            continue
        elif dialect == "ps" and ch in "{}":  # a script block's commands are commands of their own
            flush()
        elif ch == "(":
            if dialect == "sh":
                flush()
                events.append(("(", None))
                stack.append("(")
            else:
                flush()
        elif ch == ")":
            if stack and stack[-1] == "(":
                stack.pop()
                if dialect == "sh":
                    flush()
                    events.append((")", None))
                else:
                    buf.append(ch)
            elif stack and stack[-1] == "case":
                buf.append(ch)  # a case pattern's end
            elif stop == ")":
                flush()
                return events, i + 1
            elif dialect == "cmd":
                flush()
            else:
                buf.append(ch)  # stray: closes nothing
        elif dialect == "sh" and s.startswith("<<<", i):  # a here-string: one word of data, unless a shell reads it
            j = i + 3
            while j < len(s) and s[j] in " \t":
                j += 1
            k = word_end(s, j)
            word = s[j:k]
            strings.append(word[1:-1] if len(word) > 1 and word[0] == word[-1] and word[0] in "\"'" else word)
            buf.append(" ")
            i = k
            continue
        elif dialect == "sh" and s.startswith("<<", i):
            j = i + 2
            dash = j < len(s) and s[j] == "-"
            j += dash
            while j < len(s) and s[j] in " \t":
                j += 1
            k = word_end(s, j)
            delim = re.sub(r"[\"'\\\\]", "", s[j:k])
            if delim:
                heredocs.append((delim, dash))
            buf.append(" ")
            i = k
            continue
        elif ch == ">":
            j = i + 1
            if j < len(s) and s[j] in ">|":  # `>>` appends, `>|` overwrites despite noclobber
                j += 1
            if j < len(s) and s[j] == "&":
                j += 1
                if j < len(s) and (s[j].isdigit() or s[j] == "-"):  # 2>&1, >&-: a stream
                    i = j + 1
                    continue
            if dialect == "sh" and j < len(s) and s[j] in "!|":
                raise Unreadable()  # zsh's clobber `>!`, `>>!`, `>&!`, or a `|` after `>>`/`>&`: not read here
            while j < len(s) and s[j] in " \t":
                j += 1
            k = word_end(s, j, escape=True)  # one shell word: quoted and bare runs joined (`"acceptance"/manifest.json`)
            targets.append(s[j:k])
            i = k
            continue
        else:
            if dialect == "sh" and ch.isalpha() and at_word_start() and command_start():
                m = re.match(r"(case|esac)(?=[\s;)]|$)", s[i:])
                if m and m.group(1) == "case":
                    stack.append("case")
                elif m and "case" in stack:
                    while stack and stack.pop() != "case":
                        pass
            buf.append(ch)
        i += 1
    flush()
    return events, i


def _dequote(word):
    """A redirect target as the shell reads it: quotes and backslash escapes removed."""
    try:
        parts = shlex.split(word, posix=True)
    except ValueError:
        return word
    return parts[0] if len(parts) == 1 else word


def shell_write(command, root, cwd, protected, depth=0, folders=False, dialect="sh"):
    """The protected path a command line in `dialect` (see lex) writes, moves or removes, or None (`folders`: see
    hits). A backslash before a path character is read both ways, as a Windows separator and as a shell escape
    (`spec\\s`, `manifest\\.json`): either reading that writes a protected path counts."""
    return (_shell_write(command, root, cwd, protected, depth, folders, dialect, slash=True)
            or _shell_write(command, root, cwd, protected, depth, folders, dialect, slash=False))


def _shell_write(command, root, cwd, protected, depth, folders, dialect, slash):
    try:
        events = lex(command, dialect)
    except TooDeep:
        return TOO_DEEP
    outer = []  # the folder each open subshell started in
    reader = None  # the shell the last command started, which reads a here-doc after it as commands
    bodies = []  # (subshell level, here-doc body) inside substitutions: `bash -c "$(cat <<EOF …)"` runs them
    for part, targets in events:
        if targets == "heredoc":
            found = reader and depth < 3 and _shell_write(part, root, cwd, protected, depth + 1, folders, reader, slash)
            if found:
                return found
            bodies.append((len(outer), part))
            continue
        reader = None
        inside = [b for level, b in bodies if level > len(outer)] if targets is not None else []
        if targets is not None:
            bodies = [(level, b) for level, b in bodies if level <= len(outer)]
        if targets is None:
            if part == "(":
                outer.append(cwd)
            elif outer:
                cwd = outer.pop()
            continue
        for t in targets:
            name = t if slash else _dequote(t)  # the escape reading: `manifest\\.json`, `acc''eptance`
            if hits(root, cwd, name, protected, folders=folders):
                return name.strip("\"'")
        # A backslash before a path character is a separator in every shell: Windows paths reach Git Bash too, and
        # reading one as an escape would hide the folder (the lexer has already taken continuations and `\'`)
        text = re.sub(r"\\(?=[\w.$~-])", "/", part) if slash else part
        try:
            words = shlex.split(text, posix=True)
        except ValueError:
            words = text.split()
        env_words = []
        while words and (re.match(r"^[A-Za-z_]\w*=", words[0]) or words[0].lower() in PREFIXES
                         or words[0] in KEYWORDS):
            if words[0] not in KEYWORDS:
                env_words.append(words[0])
            words = words[1:]
        while dialect == "ps" and len(words) > 1 and words[0].startswith("$") and words[1] == "=":
            words = words[2:]  # $null = New-Item …: the command is after the assignment
        if not words:
            continue
        verb = os.path.basename(words[0]).lower()
        if verb.endswith(".exe"):
            verb = verb[:-4]
        args = words[1:]
        if verb in CHDIR:
            operand = next((w for w in args if not w.startswith("-") and w.lower() != "/d"), None)
            cwd = os.path.join(cwd or root, operand.strip("\"'")) if operand else root
            continue
        if verb in SHELLS:
            inner = "ps" if verb in ("pwsh", "powershell") else "cmd" if verb == "cmd" else "sh"
            reader = inner
            for n, w in enumerate(args[:-1]):
                if w.lower() in ("-c", "-command", "/c") and depth < 3:
                    scripts = [args[n + 1]] + (inside if SUB in args[n + 1] else [])
                    for script in scripts:
                        found = _shell_write(script, root, cwd, protected, depth + 1, folders, inner, slash)
                        if found:
                            return found
            continue
        if verb == "git":
            here = cwd
            for w in env_words:  # GIT_DIR=specs/.git git commit: the repo it names
                key, _, value = w.partition("=")
                if key in ("GIT_DIR", "GIT_WORK_TREE") and value:
                    here = os.path.join(cwd or root, value.strip("\"'"))
            while args and args[0].startswith("-"):  # git -C <dir> / -c <key=value> / --git-dir=… / --work-tree …
                flag, eq, value = args[0].partition("=")
                if flag in ("-C", "-c", "--git-dir", "--work-tree") and (eq or len(args) > 1):
                    value = value if eq else args[1]
                    if flag != "-c":
                        here = os.path.join(here or root, value)
                    args = args[1:] if eq else args[2:]
                else:
                    args = args[1:]
            writes = args and (args[0] in GIT_REPO_WRITES or args[0] == "branch" and any(
                w not in GIT_BRANCH_READS for w in args[1:])
                or args[0] == "remote" and len(args) > 1 and args[1] in GIT_REMOTE_WRITES
                or args[0] == "config" and (any(w in GIT_CONFIG_WRITES for w in args[1:])
                                            or len([w for w in args[1:] if not w.startswith("-")]) > 1))
            if folders and writes and hits(root, here, ".", protected, folders=True):
                return here or root
            if args and args[0] in ("checkout", "restore", "rm", "mv", "apply", "reset"):
                for w in args[1:]:
                    if w.startswith("-"):
                        continue
                    try:
                        whole = canon(os.path.relpath(os.path.normpath(os.path.join(here or root, w.strip("\"'"))),
                                                      root)) == ""
                    except ValueError:  # another drive: not in the repo, and the next operand still counts
                        continue
                    if hits(root, here, w, protected, tree=not whole, folders=folders):
                        return w
            continue
        operands = [w for w in args if not w.startswith("-")]
        # -r, -R, -rf, -fR …: a short-option cluster; PowerShell's -Recurse (never -Force or -Verbose)
        recursive = any(re.fullmatch(r"-[a-zA-Z]{0,3}[rR][a-zA-Z]{0,3}", w) and len(w) <= 4
                        or w.lower() in ("--recursive", "-recurse") for w in args)
        if verb == "sed":
            if any(re.match(r"^-[a-zA-Z]*i", w) or w.startswith("--in-place") for w in args):
                for w in operands:
                    if hits(root, cwd, w, protected, folders=folders):
                        return w
        named = next((args[n + 1] for n, w in enumerate(args[:-1]) if w.lower() in ("-destination", "-t")), None)
        # Where a copy or a move goes: -Destination/-t, else the last operand when there are two or more
        dest = named or (operands[-1] if len(operands) > 1 or verb in COPY and operands else None)
        sources = [w for w in operands if w != dest] if named else operands[:-1] if dest else operands
        if verb != "sed" and (verb in ANY_OPERAND or folders and verb in FOLDER_WRITES):
            # A move takes its sources away; its destination is checked below as a copy's
            for w in sources if verb in MOVES else operands:
                if hits(root, cwd, w, protected, tree=recursive or verb in WHOLE_TREE, folders=folders):
                    return w
        if (verb in COPY or verb in MOVES) and dest:
            folder = dest.endswith("/") or dest in (".", "..") or os.path.isdir(os.path.join(cwd or root, dest))
            for src in sources or [dest]:
                into = os.path.join(dest, os.path.basename(src.rstrip("/"))) if folder else dest
                if hits(root, cwd, into, protected, tree=recursive, folders=folders):
                    return into
    return None


def written(data, root, protected, folders=False):
    """The protected path (or, with `folders`, a path inside a protected folder) this call writes, or None."""
    tool, tin, cwd = data.get("tool_name", ""), data.get("tool_input") or {}, data.get("cwd")
    if tool in WRITES:
        path = tin.get("file_path") or tin.get("notebook_path") or tin.get("path") or ""
        return path if path and hits(root, cwd, path, protected, folders=folders) else None
    if tool in ("Bash", "PowerShell", "Monitor"):  # Monitor runs its command in the session's shell, as Bash does
        return shell_write(str(tin.get("command") or ""), root, cwd, protected, folders=folders,
                           dialect="ps" if tool == "PowerShell" else "sh")
    return None


def read_only_problem(data, root):
    """The deny reason when this call writes into a `write: false` repo of the workbench at root, naming the repo and
    its owner, or into one the read-only watch still holds as read-only (made writable or dropped in workbench.json,
    not yet accepted); None outside a workbench. Entries are read one by one, so one malformed entry never unguards the
    others; a file that isn't JSON with a `repos` list fails closed: every folder of the workbench that isn't its own
    (sdlc_scopes.RESERVED, dot folders) is guarded until the file is fixed."""
    import sdlc_scopes
    if not sdlc_scopes.guarded_workbench(root):
        return None
    tin = data.get("tool_input") or {}
    named = " ".join(str(tin.get(k) or "") for k in ("command", "file_path", "notebook_path", "path"))
    if any(token in named.replace("\\", "/").lower() for token in WATCH_FILES):
        return ("sdlc: the read-only watch's baseline and marker are the user's: only their message "
                "`accept read-only <repo>` takes a change in a read-only repo. Tell them what changed instead.")
    names = sdlc_scopes.read_only_names(root)
    if names is None:
        try:
            folders = {canon(d) for d in os.listdir(root) if os.path.isdir(os.path.join(root, d))
                       and not d.startswith(".") and d.lower() not in sdlc_scopes.RESERVED}
        except OSError:
            folders = set()
        found = folders and written(data, root, folders, folders=True)
        if deep_reason(found):
            return deep_reason(found)
        if found:
            return (f"sdlc: {sdlc_scopes.WORKBENCH_FILE} can't be read as JSON with a \"repos\" list, so sdlc can't "
                    f"tell whether {found} is in a read-only repo: fix {sdlc_scopes.WORKBENCH_FILE} first "
                    "(scaffold.py workbench list names the problem).")
        return None
    flipped = {n: None for n in _watched_read_only(root) if n not in names}
    for name, owner in list(names.items()) + list(flipped.items()):
        found = written(data, root, {canon(name)}, folders=True)
        if deep_reason(found):
            return deep_reason(found)
        if found and name in flipped:
            return (f"sdlc: {found} is in {name}/, which the read-only watch holds as read-only: "
                    f"{sdlc_scopes.WORKBENCH_FILE} made it writable (or dropped it) since the user last accepted, "
                    f"and that counts only once they send `accept read-only {name}`. Ask them.")
        if found:
            owner = owner or "its owners"
            return (f"sdlc: {found} is in {name}/, a read-only repo owned by {owner} (workbench.json): "
                    f"sdlc doesn't change other teams' repos. Ask {owner} for the change.")
    return None


def _watched_read_only(root):
    """The repos the read-only watch holds as read-only (its baseline, outside the repo). A repo made writable or
    dropped in workbench.json stays in it until the user accepts, so a control-file edit never lifts the guard first
    (3.15.0 smoke test K5). The baseline is the one the workbench's marker names, which every host's accept rewrites;
    this host's own only when that one can't be read (a stale own file would deny a repo accepted elsewhere, security
    review SR1-M2). Only adds guards: any error reading a baseline adds nothing from it, and the manifest's own guard
    stands (SR1-M1)."""
    import sdlc_scopes
    try:
        import read_only_watch as watch
    except Exception:
        return set()
    listed = None
    for where in (watch.baseline_path, watch.default_baseline_path):
        try:
            data = watch.load(where(root))
            listed = watch._names(data.get("read_only")) if data is not None else None
        except Exception:
            listed = None
        if listed is not None:
            break
    names = set()
    for name in listed or []:
        try:
            name = sdlc_scopes.check_name(name)
        except ValueError:
            continue
        if name.lower() not in sdlc_scopes.RESERVED:
            names.add(name)
    return names


def unbranched_problem(data, root):
    """The deny reason when this call writes into a writable repo of the workbench at root while a feature is active
    there and no active feature has branched that repo yet (its `## Repos`): the first write would land on whatever
    branch the repo has checked out. None outside a workbench, with no active feature, or on a manifest it can't
    read (setup and doctor handle those)."""
    import sdlc_layout
    import sdlc_scopes
    if not sdlc_scopes.guarded_workbench(root):
        return None
    try:
        writable = [r["name"] for r in sdlc_scopes.manifest(root) if r["write"]]
    except ValueError:
        return None
    features = list(sdlc_layout.active(root))
    if not writable:
        return None
    if not features:
        return default_branch_problem(data, root, writable)
    branched = set()
    for _, text in features:
        branched |= {n for n, rec in sdlc_scopes.feature_repos(text).items() if rec.get("branch")}
    for name in writable:
        if name in branched:
            continue
        found = written(data, root, {canon(name)}, folders=True)
        if deep_reason(found):
            return deep_reason(found)
        if found:
            feature = shlex.quote(features[0][0]) if len(features) == 1 else "<feature>"
            script = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "state.py")
            return (f"sdlc: {found} is in {name}/, which the active feature hasn't branched yet. First run "
                    f"python3 {shlex.quote(script)} repo {feature} {name} (it creates the feature's branch there "
                    "from the default branch), then make the change.")
    return None


def setup_finished(root):
    """True when the workbench's lock says setup is complete; anything else (no lock, unreadable, in progress) is
    False: setup's own writes into an app repo (a greenfield generator) come before any feature."""
    import sdlc_scopes
    try:
        lock = sdlc_scopes.read_repo_json(root, ".sdlc/scaffold.lock.json")
        return isinstance(lock, dict) and isinstance(lock.get("setup"), dict) and lock["setup"].get("complete") is True
    except Exception:
        return False


def on_default_branch(repo):
    """The branch an app repo has checked out when it is its default (origin/HEAD's, else main or master), or when
    git can't name one (a detached HEAD, git failing): a write there would land outside any feature branch. None when
    it is on another branch."""
    import gitq
    code, current, _ = gitq.run(repo, "symbolic-ref", "--short", "-q", "HEAD")
    current = current.strip() if code == 0 else ""
    if not current:
        return "a detached HEAD"
    code, origin, _ = gitq.run(repo, "symbolic-ref", "--short", "-q", "refs/remotes/origin/HEAD")
    defaults = {origin.strip().split("/", 1)[-1]} if code == 0 and origin.strip() else {"main", "master"}
    return current if current in defaults else None


def default_branch_problem(data, root, writable):
    """With setup finished and no feature active, the deny reason when this call writes into a writable repo while it
    is on its default branch: the write would land there, before any feature branches the repo (3.21.0 smoke K4).
    A branch made by hand (a trivial change) and setup's own writes go ahead."""
    if not setup_finished(root):
        return None
    for name in writable:
        found = written(data, root, {canon(name)}, folders=True)
        if deep_reason(found):
            return deep_reason(found)
        if not found:
            continue
        branch = on_default_branch(os.path.join(root, name))
        if branch:
            script = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts", "state.py")
            return (f"sdlc: {found} is in {name}/, which is on {branch}, and no feature is active. Start the feature "
                    f"before writing any test or code there: in the workbench, git switch -c <feature>, then python3 "
                    f"{shlex.quote(script)} new <feature> … and python3 {shlex.quote(script)} repo <feature> {name} "
                    f"(it branches {name}/), then write. A trivial change: make a branch in {name}/ first.")
    return None


def bundle_problem(data, root):
    """The deny reason when this call writes a recorded acceptance test or its manifest in the repo at root, or, at a
    workbench's root, in any repo cloned inside it (its paths prefixed with the repo's folder); else None."""
    import sdlc_scopes
    protected = set(protected_paths(root) or ())
    if sdlc_scopes.guarded_workbench(root):
        try:
            children = [d for d in os.listdir(root) if not d.startswith(".") and os.path.isdir(os.path.join(root, d))]
        except OSError:
            children = []
        for child in children:
            protected |= {canon(f"{child}/{p}") for p in protected_paths(os.path.join(root, child)) or ()}
    if not protected:
        return None
    found = written(data, root, protected)
    if not found:
        return None
    if deep_reason(found):
        return deep_reason(found)
    return (f"sdlc: {found} is a recorded acceptance test or its manifest ({MANIFEST}): the spec owns it, so it is "
            "read-only here. Run it; if it is wrong, raise a spec question (/rspec:amend), never edit it.")


def main():
    try:
        data = json.load(sys.stdin)
        agent = str(data.get("agent_type") or "")
        import sdlc_scopes  # noqa: PLC0415
        root = os.path.abspath(sdlc_scopes.session_project(data.get("cwd")) or data.get("cwd") or os.getcwd())
        # A session started above the repo (a workbench of repos): judge the call against the repo it acts in
        root = sdlc_layout.target_repo(root, data.get("tool_name", ""), data.get("tool_input"), data.get("cwd")) or root
        reason = None
        if agent.startswith(("sdlc:", "sdlc-extras:")) and not sdlc_scopes.advisory_from(root):  # sdlc-extras: the companion's reviewers
            rel = rel_path(root, data.get("tool_input") or {}, data.get("cwd"))
            reason = problem(agent.split(":", 1)[1], data.get("tool_name", ""), rel, root)
        if reason:
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }}))
    except Exception:
        pass


if __name__ == "__main__":
    main()
    sys.exit(0)
