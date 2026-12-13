"""The secrets guard (issue #207): the deny reason when a tool call would print a local secrets file (`.env*`,
`.dev.vars*`, but never `*.example` or `*.sample`) into chat, else None.

Two ways in. A read that names the file: a content reader (`cat`, `head`, `grep KEY .env`, `< .env`, `git show
HEAD:.env`, PowerShell `Get-Content .\\.env`) or the Read and Grep tools on its path. A search that never names it but
would include it: `grep -r` without an `--exclude` or `--include` that keeps every secrets file out, `rg` with hidden
files and no ignore files (`-uu`) or a positive `-g` glob that matches one (a glob overrides the ignore rules, for the
Grep tool's `glob` too), `git grep --no-index`, `find … -exec <reader>` or `find … | xargs <reader>` (PowerShell:
`Get-ChildItem -Recurse | Select-String`; cmd: `findstr /s`) with no filter that keeps them out on every branch, and
a reader over a dotfile glob (`cat .*`, `*` after `shopt -s dotglob` or in PowerShell). Commands that only look at the
file (`ls`, `stat`, `test -f`, `git check-ignore`, `grep -q`/`-l`/`-c`), or write it (`sed -i`), pass.

Best effort, like every guard that reads command text (knowledge/gotchas/hooks-read-command-text.md): an interpreter
or script that opens the file gets past it, and the caller allows the call on any error here. A search is denied only
when a secrets file exists under what it searches, found by a bounded walk (shallow folders first), so a repo without
one never sees it.
"""
import collections
import fnmatch
import glob
import os
import re
import shlex

import role_guard  # the shell lexer the read-only guard uses

SECRET = re.compile(r"^\.(env|dev\.vars)")
SAFE_SUFFIXES = (".example", ".sample")
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", "target", "vendor", ".next",
             ".nuxt", ".cache", ".tox", ".mypy_cache", ".pytest_cache", ".gradle", ".terraform"}
MAX_DEPTH, MAX_ENTRIES = 6, 20000
EXCLUDE_FROM_LIMIT = 64 * 1024

READERS = {"cat", "tac", "head", "tail", "less", "more", "bat", "batcat", "nl", "strings", "xxd", "od", "hexdump",
           "grep", "egrep", "fgrep", "rg", "ag", "awk", "gawk", "sed", "cut", "sort", "uniq", "diff", "base64", "paste",
           "column", "jq", "yq", "get-content", "gc", "type", "select-string", "sls", "findstr"}
GREPS = {"grep", "egrep", "fgrep"}
PATTERN_FIRST = {"grep", "egrep", "fgrep", "rg", "ag", "awk", "gawk", "sed"}
PATTERN_FLAGS = {"-e", "-f", "--regexp", "--file"}  # case matters: -E and -F are other options
GREP_SHORT_VALUES = "efdDABCm"  # short options whose value may follow in the same word (`-drecurse`, `-A3`)
RG_SHORT_VALUES = "efgtTABCmjMrEd"
GIT_GREP_SHORT_VALUES = "efABCmO"
GIT_GREP_VALUE_FLAGS = {"-e", "-f", "-A", "-B", "-C", "-m", "--max-depth", "--threads", "--max-count", "--context",
                        "--after-context", "--before-context", "--open-files-in-pager"}
METADATA = {"wc", "test", "[", "[[", "stat", "ls", "file", "du", "true", ":", "test-path"}
GIT_READS = {"show", "diff", "blame", "cat-file", "annotate"}
WRAPPERS = {"sudo": {"-u", "-g", "-C", "-h", "-p", "-r", "-t", "-U", "-D"}, "doas": {"-u"},
            "env": {"-u", "-C", "--unset", "--chdir"}, "nice": {"-n", "--adjustment"}, "nohup": set(),
            "time": set(), "command": set(), "builtin": set(), "exec": {"-a"},
            "timeout": {"-k", "-s", "--kill-after", "--signal"}, "stdbuf": {"-i", "-o", "-e"},
            "watch": {"-n", "--interval"}, "ionice": {"-c", "-n"}}
XARGS_VALUE_FLAGS = {"-I", "-n", "-P", "-d", "-L", "-s", "-E", "-a", "--max-args", "--max-procs", "--delimiter",
                     "--arg-file", "--max-lines", "--max-chars"}
FIND_EXEC = {"-exec", "-execdir", "-ok", "-okdir"}
FIND_NAMES = {"-name": "name", "-iname": "iname", "-path": "path", "-ipath": "ipath", "-wholename": "path",
              "-iwholename": "ipath"}
SHELL_C = {"bash", "sh", "zsh", "dash", "ksh"}
PS_LISTERS = {"get-childitem", "gci", "ls", "dir", "childitem"}
PS_READERS = {"get-content", "gc", "type", "cat", "select-string", "sls"}
PS_VALUE_PARAMS = {  # each command's parameters that take a value; any other `-x` is a switch
    "select-string": ("-pattern", "-path", "-literalpath", "-encoding", "-context", "-include", "-exclude"),
    "get-content": ("-path", "-literalpath", "-encoding", "-tail", "-totalcount", "-head", "-first", "-last",
                    "-delimiter", "-filter", "-include", "-exclude", "-readcount", "-stream"),
    "get-childitem": ("-path", "-literalpath", "-filter", "-include", "-exclude", "-depth", "-attributes"),
}
PS_ALIASES = {"sls": "select-string", "gc": "get-content", "type": "get-content", "cat": "get-content",
              "gci": "get-childitem", "ls": "get-childitem", "dir": "get-childitem", "childitem": "get-childitem"}
GREP_QUIET = {"-q", "--quiet", "--silent", "-l", "-L", "-c", "--count", "--files-with-matches",
              "--files-without-match"}
RG_QUIET = {"-q", "--quiet", "-l", "-c", "--count", "--count-matches", "--files", "--files-with-matches",
            "--files-without-match"}
GIT_GREP_QUIET = {"-q", "--quiet", "-l", "-L", "-c", "--count", "--name-only", "--files-with-matches",
                  "--files-without-match"}
UNKNOWN = re.compile(r"[$`]|" + re.escape(role_guard.SUB))

INSTEAD = ("Search contents with plain `rg` or `git grep`, or the Grep tool where the session has one (no glob that "
           "names the file): they skip "
           "git-ignored files such as .env and .dev.vars. To check that the file exists, use ls, stat, test -f or "
           "git check-ignore.")


def is_secret(name):
    """Whether a file's basename is a local secrets file."""
    return bool(SECRET.match(name)) and not name.endswith(SAFE_SUFFIXES)


# one hook call: its walks share MAX_ENTRIES, a folder is walked once, and `assumed` says one stopped short
_walks = {"seen": 0, "cache": {}, "assumed": set(), "used": False}
ASSUMED = (".env", ".dev.vars")  # what a walk that stopped short with nothing found takes to be there


def secrets_under(root):
    """The paths, relative to `root` with `/`, of the secrets files under it ("" when `root` is one), shallow folders
    first, at most MAX_DEPTH deep, dependency and build folders skipped; every walk in one call shares MAX_ENTRIES."""
    if os.path.isfile(root):
        return [""] if is_secret(os.path.basename(root)) else []
    if root not in _walks["cache"]:
        found, whole = _walk(root)
        if not found and not whole:  # fail closed: what wasn't walked may hold one
            _walks["assumed"].add(root)
            found = list(ASSUMED)
        _walks["cache"][root] = found
    _walks["used"] = _walks["used"] or root in _walks["assumed"]
    return _walks["cache"][root]


def _walk(root):
    """(the secrets files found, whether the walk reached everything it doesn't skip by design)."""
    found, queue, whole = [], collections.deque([("", 0)]), True
    while queue:
        rel, depth = queue.popleft()
        try:
            entries = list(os.scandir(os.path.join(root, rel) if rel else root))
        except OSError:
            continue
        for e in entries:
            _walks["seen"] += 1
            if _walks["seen"] > MAX_ENTRIES:
                return found, False
            path = f"{rel}/{e.name}" if rel else e.name
            try:
                if e.is_dir(follow_symlinks=False):
                    if e.name in SKIP_DIRS or is_secret(e.name):
                        continue
                    if depth >= MAX_DEPTH:
                        whole = False
                        continue
                    queue.append((path, depth + 1))
                elif is_secret(e.name):
                    found.append(path)
            except OSError:
                continue
    return found, whole


def _resolve(cwd, word):
    word = word.replace("${PWD}", cwd).replace("$PWD", cwd)
    return os.path.normpath(os.path.join(cwd, os.path.expanduser(word)))


def _has_glob(word):
    return any(c in word for c in "*?[")


def _glob_hits(pattern, name, dotglob):
    """Whether a shell glob matches a basename: a leading dot must be matched literally unless dotglob is on."""
    if name.startswith(".") and not pattern.startswith(".") and not dotglob:
        return False
    return fnmatch.fnmatchcase(name, pattern)


def _named(cwd, word, dotglob):
    """The secrets file a reader's operand names or globs, or None."""
    if not word or word == "-":
        return None
    path = _resolve(cwd, word)
    base = os.path.basename(path)
    if not _has_glob(base):
        return base if is_secret(base) else None
    folder = os.path.dirname(path) or cwd
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return None
    return next((n for n in names if is_secret(n) and _glob_hits(base, n, dotglob)
                 and os.path.isfile(os.path.join(folder, n))), None)


def _search_roots(cwd, words, dotglob=False):
    """[(the root as the command spells it, its path)] a search reads: its operands that exist (globs expanded); the
    folder for an operand the guard can't resolve (`$DIR`) or when there are none."""
    if not words:
        return [(".", cwd)]
    roots = []
    for w in words:
        if UNKNOWN.search(w):
            roots.append((".", cwd))
        elif _has_glob(w):
            path = _resolve(cwd, w)
            folder, base = os.path.dirname(path), os.path.basename(path)
            try:
                names = sorted(os.listdir(folder)) if not _has_glob(folder) else []
            except OSError:
                names = []
            matched = [n for n in names if _glob_hits(base, n, dotglob)]
            roots += [(os.path.join(os.path.dirname(w), n), os.path.join(folder, n)) for n in matched]
            if _has_glob(folder):
                roots += [(m, os.path.normpath(m)) for m in glob.glob(path)]
        elif os.path.exists(_resolve(cwd, w)):
            roots.append((w, _resolve(cwd, w)))
    return roots


def _found(cwd, words, dotglob=False):
    """[(path as the command would show it, path relative to its search root)] of the secrets files it would read."""
    out = []
    for word, path in _search_roots(cwd, words, dotglob):
        word = word.replace("\\", "/")
        for rel in secrets_under(path):
            out.append((word if not rel else f"{word.rstrip('/')}/{rel}", rel or os.path.basename(path)))
    return out


def _names(found):
    return " and ".join(sorted({os.path.basename(shown) for shown, _ in found})[:3])


def _braces(pattern):
    """A glob's brace sets expanded: `*.{env,ts}` -> `*.env`, `*.ts`."""
    m = re.search(r"\{([^{}]*)\}", pattern)
    if not m:
        return [pattern]
    return [x for part in m.group(1).split(",") for x in _braces(pattern[:m.start()] + part + pattern[m.end():])]


def _glob_regex(pattern, icase):
    """A gitignore-style glob, as rg, the Grep tool and git read one: without a `/` (but a trailing one) it matches at
    any depth, `**/` matches no folder or several, `*` and `?` stay inside one folder; a match on a folder covers what
    is inside it."""
    body = pattern.rstrip("/")
    anchored = "/" in body
    body = body.lstrip("/")
    out, k = ["" if anchored else "(?:.*/)?"], 0
    while k < len(body):
        if body.startswith("**/", k):
            out.append("(?:.*/)?")
            k += 3
        elif body.startswith("**", k):
            out.append(".*")
            k += 2
        elif body[k] == "*":
            out.append("[^/]*")
            k += 1
        elif body[k] == "?":
            out.append("[^/]")
            k += 1
        elif body[k] == "[" and "]" in body[k + 2:]:
            end = body.index("]", k + 2)
            inner = body[k + 1:end]
            out.append("[" + ("^" + inner[1:] if inner[:1] == "!" else inner).replace("\\", "\\\\") + "]")
            k = end + 1
        else:
            out.append(re.escape(body[k]))
            k += 1
    return re.compile("".join(out) + "(?:/.*)?", re.I if icase else 0)


def _glob_matches(pattern, rel, icase=False):
    return any(_glob_regex(p, icase).fullmatch(rel) for p in _braces(pattern) if p)


def _hit(pattern, entry, kind):
    """Whether a filter matches a found secrets file. Kinds: name/iname (its basename), path/ipath (find's path as
    shown), glob/iglob (gitignore-style, on its path from the search root)."""
    shown, rel = entry
    icase = kind.startswith("i")
    kind = kind[1:] if icase else kind
    if kind == "glob":
        return _glob_matches(pattern, rel, icase)
    if kind == "spec":  # a git pathspec: from the top of the tree, `*` crossing folders
        return fnmatch.fnmatchcase(rel, pattern)
    target = os.path.basename(shown) if kind == "name" else shown
    if icase:
        pattern, target = pattern.lower(), target.lower()
    return fnmatch.fnmatchcase(target, pattern)


def _covered(found, filters):
    """Whether every found secrets file matches one of `filters` [(pattern, kind)]."""
    return bool(filters) and all(any(_hit(p, e, k) for p, k in filters) for e in found)


def _misses(found, filters):
    """Whether `filters` is a non-empty allowlist that matches none of the found secrets files."""
    return bool(filters) and not any(_hit(p, e, k) for p, k in filters for e in found)


def _option_values(args, names, prefixes=()):
    """The values of options in `names` (`--x v`, `--x=v`) and of short options in `prefixes` (`-gv`, `-g v`)."""
    out = []
    for n, w in enumerate(args):
        flag, eq, value = w.partition("=")
        if flag in names:
            if eq:
                out.append(value)
            elif n + 1 < len(args):
                out.append(args[n + 1])
        for p in prefixes:
            if w.startswith(p) and w != p and not w.startswith("--"):
                out.append(w[len(p):])
    return out


def _operands(args, value_flags=()):
    """Non-option words, skipping the value of each option in `value_flags`."""
    out, skip = [], False
    for w in args:
        if skip:
            skip = False
            continue
        if w in value_flags:
            skip = True
            continue
        if w.startswith("-") and w != "-":
            continue
        out.append(w)
    return out


def _quiet(args, longs, letters):
    """Whether the options make a search print no file contents (only names, counts or an exit code)."""
    return any(w in longs or (re.fullmatch(r"-[A-Za-z]+", w) and any(c in letters for c in w[1:])) for w in args)


GREP_VALUE_FLAGS = {"-e", "-f", "-A", "-B", "-C", "-m", "-d", "-D", "--exclude", "--include", "--exclude-dir",
                    "--exclude-from", "--regexp", "--file", "--directories", "--devices", "--max-count", "--context",
                    "--after-context", "--before-context", "--label", "--binary-files",
                    "--group-separator"}
RG_VALUE_FLAGS = {"-e", "-f", "-g", "-t", "-T", "-A", "-B", "-C", "-m", "-j", "-M", "-r", "-E", "--glob", "--iglob",
                  "--type", "--type-not", "--regexp", "--file", "--max-count", "--threads", "--replace", "--encoding",
                  "--max-depth", "--max-columns", "--context", "--after-context", "--before-context", "--sort",
                  "--sortr", "--type-add", "--ignore-file", "--pre", "--pre-glob", "--max-filesize", "--path-separator",
                  "--color", "--colors", "-d", "--dfa-size-limit", "--regex-size-limit", "--engine", "--hostname-bin",
                  "--hyperlink-format", "--field-context-separator", "--field-match-separator", "--context-separator",
                  "--max-depth", "--type-clear"}


def _grep_operands(args, long_values=None, value_letters=GREP_SHORT_VALUES):
    """A grep-like command's path operands: option words and their values dropped, then the pattern unless -e or -f
    gave one."""
    long_values = GREP_VALUE_FLAGS if long_values is None else long_values
    out, skip = [], False
    for w in args:
        if skip:
            skip = False
            continue
        if w in long_values:
            skip = True
            continue
        if w.startswith("-") and w != "-":
            if not w.startswith("--"):
                first = next((k for k, c in enumerate(w[1:], 1) if c in value_letters), None)
                skip = first == len(w) - 1  # the value is the next word
            continue
        out.append(w)
    _, values = _grep_short(args, value_letters)
    given = "e" in values or "f" in values or any(w.startswith(("--regexp", "--file")) for w in args)
    return out if given else out[1:]


def _pattern_dropped(operands, args):
    """A search's path operands: its first operand is the pattern unless -e or -f gave one."""
    return operands if any(w in PATTERN_FLAGS or w.startswith(("--regexp=", "--file=")) for w in args) else operands[1:]




def _grep_short(args, value_letters=GREP_SHORT_VALUES):
    """(short flag letters, {value option: value}) from a grep-like command's option words: `-rnA3` is r, n and
    A=3."""
    letters, values, skip = set(), {}, False
    for n, w in enumerate(args):
        if skip:
            skip = False
            continue
        if not re.fullmatch(r"-[A-Za-z0-9].*", w) or w.startswith("--"):
            continue
        for k, c in enumerate(w[1:], 1):
            if c in value_letters:
                values[c] = w[k + 1:] or (args[n + 1] if n + 1 < len(args) else "")
                skip = not w[k + 1:]
                break
            letters.add(c)
    return letters, values


def _grep_quiet(args):
    letters, _ = _grep_short(args)
    return bool(letters & set("qlLc")) or any(w in GREP_QUIET for w in args)


def _short_quiet(args, longs, letters, value_letters):
    found, _ = _grep_short(args, value_letters)
    return bool(found & set(letters)) or any(w in longs for w in args)


def _grep(verb, args, cwd):
    letters, values = _grep_short(args)
    recursive = (bool(letters & {"r", "R"}) or "--recursive" in args or "--dereference-recursive" in args
                 or values.get("d") == "recurse" or "recurse" in _option_values(args, {"--directories"}))
    if not recursive:
        return None
    found = _found(cwd, _grep_operands(args))
    if not found:
        return None
    excludes = _option_values(args, {"--exclude"})
    for path in _option_values(args, {"--exclude-from"}):
        full = _resolve(cwd, path)
        if os.path.isfile(full):  # never a device or a FIFO, which could hang the hook
            try:
                with open(full, encoding="utf-8", errors="replace") as f:
                    text = f.read(EXCLUDE_FROM_LIMIT)
            except OSError:
                text = ""
            excludes += [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]
    if (_covered(found, [(p, "name") for p in excludes])
            or _misses(found, [(p, "name") for p in _option_values(args, {"--include"})])):
        return None
    return f"`{verb} -r` reads dotfiles and ignores .gitignore, so it would print {_names(found)}"


def _rg(args, cwd):
    if _short_quiet(args, RG_QUIET, "lcq", RG_SHORT_VALUES):
        return None
    short = ["".join(c for c in w[1:].split("=")[0]) for w in args if re.fullmatch(r"-[A-Za-z.][^ ]*", w)]
    short = [re.split("[" + RG_SHORT_VALUES + "]", w)[0] for w in short]  # letters before a value option's value
    u = sum(w.count("u") for w in short) + 2 * args.count("--unrestricted") // 2
    hidden = u >= 2 or "--hidden" in args or any("." in w for w in short)
    no_ignore = u >= 1 or "--no-ignore" in args or "--no-ignore-vcs" in args
    globs = ([(g, "glob") for g in _option_values(args, {"-g", "--glob"}, prefixes=("-g",))]
             + [(g, "iglob") for g in _option_values(args, {"--iglob"})])
    positive = [(g, k) for g, k in globs if not g.startswith("!")]
    negated = [(g[1:], k) for g, k in globs if g.startswith("!")]
    if not positive and not (hidden and no_ignore):
        return None
    found = _found(cwd, _grep_operands(args, RG_VALUE_FLAGS, RG_SHORT_VALUES))
    if not found:
        return None
    if any(_hit(g, e, k) for g, k in positive for e in found):
        return f"an `rg` glob that matches {_names(found)} overrides the ignore rules, so it would print it"
    if not (hidden and no_ignore) or _covered(found, negated) or positive or _option_values(
            args, {"-t", "--type"}, ("-t",)):
        return None
    return f"`rg` with hidden files and no ignore files would print {_names(found)}"


def _git_grep(args, cwd):
    """`git grep` that reads files git ignores: --no-index without --exclude-standard, or --untracked with
    --no-exclude-standard."""
    reaches = ("--no-index" in args and "--exclude-standard" not in args) or (
        "--untracked" in args and "--no-exclude-standard" in args)
    if not reaches or _short_quiet(args, GIT_GREP_QUIET, "lLcq", GIT_GREP_SHORT_VALUES):
        return None
    if "--" in args:
        before, specs = args[:args.index("--")], args[args.index("--") + 1:]
    else:
        before, specs = args, []
    specs += _grep_operands(before, GIT_GREP_VALUE_FLAGS, GIT_GREP_SHORT_VALUES)
    negated = [re.sub(r"^:(!|\^|\(exclude\))", "", s) for s in specs if re.match(r":(!|\^|\(exclude\))", s)]
    roots = [s for s in specs if not s.startswith(":")]
    found = _found(cwd, roots)
    if not found or _covered(found, [(p, "spec") for p in negated]):
        return None
    return f"`git grep` on files git ignores would print {_names(found)}"


def _exec_words(expr, k):
    """The command an -exec at expr[k] runs."""
    end = k + 1
    while end < len(expr) and expr[end] not in (";", "+"):
        end += 1
    return expr[k + 1:end]


def _reads(words):
    """Whether a command run on each listed file prints its contents: a reader (not a names-only grep), or a shell
    or wrapper around one (`sh -c 'cat "$1"'`, `timeout 5 cat`)."""
    words, _ = _strip(list(words))
    verb = _verb(words[0]) if words else ""
    if verb in SHELL_C or verb in ("pwsh", "powershell", "cmd", "eval", "xargs"):
        return True
    return verb in READERS and not (verb in GREPS and _grep_quiet(words[1:])) and not (
        verb == "rg" and _quiet(words[1:], RG_QUIET, "lcq"))


def _find_branches(expr):
    """find's expression split on -o/-or outside parentheses, each part a list of words or groups (a group is a list
    of its own branches); an -exec's words never split it."""
    branches, current, k = [], [], 0
    while k < len(expr):
        w = expr[k]
        if w in FIND_EXEC:
            run = _exec_words(expr, k)
            current += [w] + run + [";"]
            k += len(run) + 2
            continue
        if w == "(":
            depth, end = 1, k + 1
            while end < len(expr) and depth:
                depth += {"(": 1, ")": -1}.get(expr[end], 0)
                end += 1
            current.append(_find_branches(expr[k + 1:end - 1]))
            k = end
            continue
        if w in ("-o", "-or"):
            branches.append(current)
            current = []
        else:
            current.append(w)
        k += 1
    return branches + [current]


def _branch_filters(branch, negate=False):
    """(negated, positive) name filters of one -o branch; `-not ( A -o B )` excludes each of A and B, `( A -o B )`
    allows only them when each alternative has one."""
    negated, positive = [], []
    for k, w in enumerate(branch):
        flip = k > 0 and isinstance(branch[k - 1], str) and branch[k - 1] in ("!", "-not")
        if isinstance(w, list):
            alts = [_branch_filters(b) for b in w]
            if flip != negate:
                negated += [f for _, pos in alts for f in pos]
            elif alts and all(pos for _, pos in alts):
                positive += [f for _, pos in alts for f in pos]
        elif w in FIND_NAMES and k + 1 < len(branch) and isinstance(branch[k + 1], str):
            (negated if flip != negate else positive).append((branch[k + 1], FIND_NAMES[w]))
    return negated, positive


def _find_risk(args, cwd):
    """(the secrets files a `find` would hand on, whether it runs a reader itself with -exec)."""
    n = 0
    while n < len(args) and not (args[n].startswith("-") or args[n] in ("!", "(")):
        n += 1
    roots, expr = args[:n] or ["."], args[n:]
    exec_reader = any(w in FIND_EXEC and _reads(_exec_words(expr, k)) for k, w in enumerate(expr))
    found = _found(cwd, roots)
    if not found:
        return [], exec_reader
    for branch in _find_branches(expr):
        if "-prune" in branch:  # a pruned branch hands on nothing to read
            continue
        negated, positive = _branch_filters(branch)
        if not (_covered(found, negated) or _misses(found, positive)):
            return found, exec_reader
    return [], exec_reader


def _gci_risk(args, cwd):
    """The secrets files a PowerShell `Get-ChildItem -Recurse` would hand on, else []."""
    named, positional = _ps_params("get-childitem", args)
    if not any(len(w) > 1 and "-recurse".startswith(w.lower()) for w in args):
        return []
    found = _found(cwd, positional + [v for k, v in named if k in ("-path", "-literalpath")], dotglob=True)
    include = [(v, "iname") for k, v in named if k in ("-filter", "-include")]
    exclude = [(v, "iname") for k, v in named if k == "-exclude"]
    return [] if not found or _covered(found, exclude) or _misses(found, include) else found


def _ps_params(verb, args):
    """([(parameter, value)], positional words) of a PowerShell command; a parameter may be abbreviated."""
    params = PS_VALUE_PARAMS.get(PS_ALIASES.get(verb, verb), ())
    named, positional, k = [], [], 0
    while k < len(args):
        w = args[k]
        if len(w) > 1 and w.startswith("-"):
            full = next((p for p in params if p.startswith(w.lower())), None)
            if full and k + 1 < len(args):
                named.append((full, args[k + 1]))
                k += 2
                continue
        else:
            positional.append(w)
        k += 1
    return named, positional


def _ps_read(verb, args, cwd):
    named, positional = _ps_params(verb, args)
    if verb in ("select-string", "sls"):
        if any(w.lower() == "-quiet" for w in args):
            return None
        if not any(k == "-pattern" for k, _ in named):
            positional = positional[1:]
    for w in positional + [v for k, v in named if k in ("-path", "-literalpath")]:
        name = _named(cwd, w, True)
        if name:
            return f"`{verb}` would print {name}"
    return None


def _findstr(args, cwd):
    lowered = [w.lower() for w in args]
    operands = [w for w in args if not w.startswith("/")]
    if not any(w.startswith(("/c:", "/g:")) for w in lowered):
        operands = operands[1:]
    if "/s" in lowered:
        found = _found(cwd, [])
        if found and not _misses(found, [(os.path.basename(m), "iname") for m in operands]):
            return f"`findstr /s` would print {_names(found)}"
        return None
    for w in operands:
        name = _named(cwd, w, True)
        if name:
            return f"`findstr` would print {name}"
    return None


def _verb(word):
    verb = os.path.basename(word.replace("\\", "/")).lower()
    return verb[:-4] if verb.endswith(".exe") else verb


def _words(text, dialect):
    """A simple command's words. PowerShell and cmd keep `\\`, their path separator, read here as `/`."""
    try:
        if dialect == "sh":
            return shlex.split(text, posix=True)
        words = shlex.split(text, posix=False)
    except ValueError:
        words = text.split()
    return [w[1:-1] if len(w) > 1 and w[0] == w[-1] and w[0] in "\"'" else w for w in
            (w.replace("\\", "/") for w in words)] if dialect != "sh" else words


def _redirect(words, part):
    """(the input redirect targets, the other words): `< f`, `<f`, `0< f`, never `<<` or `<(`, nor quoted text."""
    targets, rest, k = [], [], 0
    while k < len(words):
        m = re.fullmatch(r"(\d*)<(?![<(&])(.*)", words[k])
        if m and re.search(r"(^|[\s;|&(])" + re.escape(words[k]), part):
            if m.group(2):
                targets.append(m.group(2))
                k += 1
            else:
                targets += words[k + 1:k + 2]
                k += 2
            continue
        rest.append(words[k])
        k += 1
    return targets, rest


def _strip(words):
    """(the words from the real command on, whether xargs runs it): variable assignments, keywords and wrappers
    (`sudo -u x`, `timeout -k 5 60`, `nice -n 10`, `xargs -0`) dropped."""
    via_xargs = False
    while words:
        head = _verb(words[0])
        if re.match(r"^[A-Za-z_]\w*=", words[0]) or words[0] in role_guard.KEYWORDS:
            words = words[1:]
        elif head in WRAPPERS or head == "xargs":
            values = XARGS_VALUE_FLAGS if head == "xargs" else WRAPPERS[head]
            via_xargs = via_xargs or head == "xargs"
            words = words[1:]
            while words and words[0].startswith("-") and words[0] != "-":
                words = words[2:] if words[0] in values else words[1:]
            if head == "timeout" and words:
                words = words[1:]  # the duration
        else:
            break
    return words, via_xargs


def command_problem(command, cwd, dialect="sh", depth=0):
    """The deny reason for a command line in `dialect` (`sh`, `ps`, `cmd`), or None."""
    try:
        events = role_guard.lex(command, dialect)
    except Exception:
        return None
    dotglob = dialect != "sh"  # PowerShell and cmd globs match dotfiles
    outer, listing, reader = [], [], None
    for part, targets in events:
        if targets == "heredoc":  # a here-doc or here-string a shell reads is commands
            found = reader and depth < 3 and command_problem(part, cwd, reader, depth + 1)
            if found:
                return found
            continue
        _walks["used"] = False  # set again by this command's own walks
        if targets is None:  # a subshell: a cd inside it ends with it
            if part == "(":
                outer.append(cwd)
            elif outer:
                cwd = outer.pop()
            continue
        inputs, words = _redirect(_words(part, dialect), part) if dialect != "ps" else ([], _words(part, dialect))
        words, via_xargs = _strip(words)
        verb = _verb(words[0]) if words else ""
        args = words[1:]
        if verb not in METADATA:
            for target in inputs:
                name = _named(cwd, target, dotglob)
                if name:
                    return f"`<` reads {name} into the command"
        if not words:
            continue
        handed, listing = listing, []
        if len(words) == 1 and " " in words[0] and depth < 3:  # `watch 'cat .env'`: a command in one word
            found = command_problem(words[0], cwd, dialect, depth + 1)
            if found:
                return found
            continue
        if verb in role_guard.CHDIR:
            operand = next((w for w in args if not w.startswith("-") and w.lower() != "/d"), None)
            if operand and not UNKNOWN.search(operand):  # an unknown target keeps the folder the guard knows
                cwd = _resolve(cwd, operand)
            continue
        if verb == "shopt" and "-s" in args and "dotglob" in args:
            dotglob = True
            continue
        if verb in SHELL_C or verb in ("pwsh", "powershell", "cmd", "eval"):
            inner = "ps" if verb in ("pwsh", "powershell") else "cmd" if verb == "cmd" else "sh"
            if verb == "eval":
                scripts = [" ".join(args)]
            elif verb == "cmd":
                at = next((n for n, w in enumerate(args) if w.lower() in ("/c", "/k")), None)
                scripts = [" ".join(args[at + 1:])] if at is not None else []
            else:
                flag = (lambda w: w.lower() in ("-c", "-command")) if inner == "ps" else (
                    lambda w: bool(re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", w)))
                scripts = [args[n + 1] for n, w in enumerate(args[:-1]) if flag(w)]
            if not scripts and not any(not w.startswith("-") for w in args):
                reader = inner  # a shell reading its commands from a here-doc: the line's here-docs are its
            if handed and via_xargs:
                return f"a file list piped to `{verb}` would print {_names(handed)}"
            for script in scripts:
                found = depth < 3 and command_problem(script, cwd, inner, depth + 1)
                if found:
                    return found
            continue
        if handed and (via_xargs and _reads(words) or dialect == "ps" and verb in PS_READERS):
            return f"a file list piped to `{verb}` would print {_names(handed)}"
        if verb == "find":
            found, exec_reader = _find_risk(args, cwd)
            if found and exec_reader:
                return f"`find -exec` runs a reader on every file, so it would print {_names(found)}"
            listing = found
            continue
        if dialect == "ps" and verb in PS_LISTERS:
            listing = _gci_risk(args, cwd)
            continue
        if verb == "git":
            while args and args[0].startswith("-"):
                args = args[2:] if args[0] in ("-C", "-c") else args[1:]
            sub = args[0] if args else ""
            if sub == "grep":
                reason = _git_grep(args[1:], cwd)
                if reason:
                    return reason
            elif sub in GIT_READS or sub == "log" and any(
                    w in ("-p", "--patch", "-u") or w.startswith("-L") for w in args):
                for w in args[1:]:
                    name = not w.startswith("-") and _named(cwd, w.rsplit(":", 1)[-1], dotglob)
                    if name:
                        return f"`git {sub}` would print {name}"
            continue
        if dialect != "sh" and verb == "findstr":
            reason = _findstr(args, cwd)
            if reason:
                return reason
            continue
        if dialect == "ps" and verb in PS_READERS:
            reason = _ps_read(verb, args, cwd)
            if reason:
                return reason
            continue
        if verb in GREPS and _grep_quiet(args):
            continue
        if verb == "sed" and any(re.match(r"^-[A-Za-z]*i", w) or w.startswith("--in-place") for w in args):
            continue  # an in-place edit prints nothing
        reason = _grep(verb, args, cwd) if verb in GREPS else _rg(args, cwd) if verb == "rg" else None
        if reason:
            return reason
        if verb in READERS:
            if verb in GREPS:
                operands = _grep_operands(args)
            elif verb == "rg":
                operands = _grep_operands(args, RG_VALUE_FLAGS, RG_SHORT_VALUES)
            else:
                operands = _operands(args)
                if verb in PATTERN_FIRST:
                    operands = _pattern_dropped(operands, args)
            for w in operands:
                name = _named(cwd, w, dotglob)
                if name:
                    return f"`{verb}` would print {name}"
    return None


def _tool_problem(tool, tin, cwd):
    path = str(tin.get("file_path" if tool == "Read" else "path") or "")
    name = os.path.basename(path.replace("\\", "/").rstrip("/"))
    if path and is_secret(name) and not os.path.isdir(_resolve(cwd, path)):
        return f"the {tool} tool would print {name}"
    pattern = str(tin.get("glob") or "") if tool == "Grep" else ""
    if pattern:  # Grep's glob is rg's: it overrides the ignore rules
        found = _found(cwd, [path] if path else [])
        if any(_hit(pattern, e, "glob") for e in found):
            return f"the Grep tool's glob matches {_names(found)}, which overrides the ignore rules"
    return None


def problem(data):
    """The deny reason for a PreToolUse call, or None."""
    tool, tin = data.get("tool_name", ""), data.get("tool_input") or {}
    cwd = os.path.abspath(data.get("cwd") or os.getcwd())
    _walks.update(seen=0, cache={}, assumed=set(), used=False)
    reason = None
    if tool in ("Read", "Grep"):
        reason = _tool_problem(tool, tin, cwd)
    elif tool in ("Bash", "PowerShell", "Monitor"):
        reason = command_problem(str(tin.get("command") or ""), cwd, "ps" if tool == "PowerShell" else "sh")
    if not reason:
        return None
    if _walks["used"]:
        reason = ("it searches more than the guard can walk (past 6 folders deep or 20,000 entries), so it takes a "
                  f".env and a .dev.vars to be there, and {reason}")
    return f"sdlc secrets guard: {reason} into the chat, where it stays. {INSTEAD}"
