"""Which directories a shell command works in: the paths a `git -C`-style command names and the `cd`/`pushd` at the
start of each segment. sdlc_layout reads them to find the repo a Bash call acts on. The part of security-guidance's
repo resolver that sdlc still uses (ADR 0041: the security hooks themselves are the upstream plugin's now)."""
import os
import re
import shlex

_SEPARATORS = frozenset(";&|()\n")
_ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_PREFIX_WORDS = frozenset(("env", "time", "exec", "command", "nohup"))


def _abs(base, p):
    try:
        p = os.path.expanduser(p)
        if not os.path.isabs(p):
            p = os.path.join(base or os.getcwd(), p)
        return os.path.normpath(p)
    except (TypeError, ValueError, OSError):
        return None


def _is_sep(tok):
    return bool(tok) and set(tok) <= _SEPARATORS


def _tokenize(command):
    if os.sep == "\\":
        command = command.replace("\\", "\\\\")
    try:
        lex = shlex.shlex(command, posix=True, punctuation_chars=";&|()")
        lex.whitespace_split = True
        return list(lex)
    except ValueError:
        try:
            return command.replace("&&", " && ").replace(";", " ; ").split()
        except Exception:
            return []


def dirs_from_command(command, cwd, subcommands=None):
    if not isinstance(command, str) or not command.strip():
        return []
    tokens = _tokenize(command)
    out = []
    cur = cwd or ""
    i = 0
    n = len(tokens)
    at_start = True
    while i < n:
        t = tokens[i]
        if _is_sep(t):
            at_start = True
            i += 1
            continue
        if at_start and (_ENV_ASSIGN_RE.match(t) or t in _PREFIX_WORDS):
            i += 1
            continue
        if at_start and t in ("cd", "pushd"):
            if i + 1 < n and not _is_sep(tokens[i + 1]) and tokens[i + 1] not in ("-",) \
                    and not tokens[i + 1].startswith("-"):
                nxt = _abs(cur, tokens[i + 1])
                if nxt:
                    cur = nxt
                i += 2
            else:
                i += 1
            at_start = False
            continue
        prog = os.path.basename(t) if t else t
        if at_start and prog in ("git", "gt"):
            j = i + 1
            cdir = cur
            gdir = None
            wtree = None
            if prog == "git":
                while j < n and not _is_sep(tokens[j]):
                    a = tokens[j]
                    if a == "-C" and j + 1 < n:
                        cdir = _abs(cdir, tokens[j + 1]) or cdir
                        j += 2
                        continue
                    if a == "-c" and j + 1 < n:
                        j += 2
                        continue
                    if a.startswith("--git-dir="):
                        gdir = _abs(cdir, a.split("=", 1)[1])
                        j += 1
                        continue
                    if a == "--git-dir" and j + 1 < n:
                        gdir = _abs(cdir, tokens[j + 1])
                        j += 2
                        continue
                    if a.startswith("--work-tree="):
                        wtree = _abs(cdir, a.split("=", 1)[1])
                        j += 1
                        continue
                    if a == "--work-tree" and j + 1 < n:
                        wtree = _abs(cdir, tokens[j + 1])
                        j += 2
                        continue
                    if a.startswith("-"):
                        j += 1
                        continue
                    break
            sub = tokens[j] if j < n and not _is_sep(tokens[j]) else None
            if subcommands is None or (prog, sub) in subcommands:
                cand = wtree
                if not cand and gdir:
                    cand = os.path.dirname(gdir) if os.path.basename(gdir) == ".git" else gdir
                if not cand:
                    cand = cdir
                if cand:
                    out.append(cand)
            i = j + 1 if j < n else j
            at_start = False
            continue
        at_start = False
        i += 1
    return list(dict.fromkeys(d for d in out if d))


def cd_dirs_from_command(command, cwd):
    """Each directory a command `cd`s or `pushd`es into at the start of a segment, in order."""
    if not isinstance(command, str) or not command.strip():
        return []
    tokens = _tokenize(command)
    out = []
    cur = cwd or ""
    at_start = True
    for i, t in enumerate(tokens):
        if _is_sep(t):
            at_start = True
            continue
        if at_start and t in ("cd", "pushd") and i + 1 < len(tokens):
            nxt = tokens[i + 1]
            if not _is_sep(nxt) and not nxt.startswith("-"):
                cur = _abs(cur, nxt) or cur
                out.append(cur)
        at_start = False
    return list(dict.fromkeys(d for d in out if d))
