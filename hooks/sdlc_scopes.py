"""The project's scopes, read one way by scripts and hooks alike: one per package of a monorepo (`packages` in
.sdlc/config.json), else the whole project. A root `commands` block beside `packages` holds workspace-wide commands
(`pnpm install`, `turbo run test`): it is not a scope of its own, but `root_commands` gives it to the verify plan, and
a full run of its test covers every package.

Cheap to import: hooks load it on every tool call."""
import posixpath

ROOT_SCOPE = "(root)"


def norm(path):
    """A repo-relative folder with `/`, no leading `./` or trailing slash; the repo itself is "."."""
    p = posixpath.normpath(str(path or ".").replace("\\", "/"))
    return "." if p in ("", ".") else p.strip("/")


def _dict(value):
    return value if isinstance(value, dict) else {}


def packages(config):
    """The `packages` entries; ValueError naming the problem when `packages` isn't a list of objects (callers report
    it: scripts as a message, hooks as their error marker), never a guess at what was meant."""
    pkgs = _dict(config).get("packages")
    if pkgs in (None, []):
        return []
    if not isinstance(pkgs, list):
        raise ValueError("packages in .sdlc/config.json is not a list")
    for i, pk in enumerate(pkgs):
        if not isinstance(pk, dict):
            raise ValueError(f"packages[{i}] in .sdlc/config.json is not an object")
    return pkgs


def scopes(config):
    """[{name, path, stack, commands, accept, named}]: one per package, else the root project. A package without a
    name is named after its path (`named` False, so the contract check can still report it)."""
    cfg = _dict(config)
    pkgs = packages(cfg)
    code = code_root(cfg)  # a separated workbench: every scope is a folder of the codebase inside it (ADR 0034)

    def at(path):
        return norm(f"{code}/{path}") if code else path
    if pkgs:
        out = []
        for i, pk in enumerate(pkgs):
            path = norm(pk.get("path"))
            if code and (path == ".." or path.startswith("../")):  # config is untrusted: never a scope out of it
                raise ValueError(f"packages[{i}].path {pk.get('path')!r} in .sdlc/config.json leads out of the "
                                 f"separated codebase {code}/")
            name = pk.get("name") if isinstance(pk.get("name"), str) and pk.get("name") else None
            out.append({"name": name or path, "path": at(path), "stack": pk.get("stack"),
                        "commands": _dict(pk.get("commands")), "accept": pk.get("accept", {}), "named": bool(name)})
        return out
    return [{"name": ROOT_SCOPE, "path": at("."), "stack": None, "commands": _dict(cfg.get("commands")),
             "accept": cfg.get("accept", {}), "named": True}]  # accept null: not applicable, kept as None


def code_root(config):
    """A separated workbench's codebase folder (ADR 0034): config `"workbench": true` with `"separated"` a plain
    folder name that isn't one the workbench owns; else None. Config is untrusted: anything else is None, never a
    path."""
    cfg = _dict(config)
    name = cfg.get("separated")
    if cfg.get("workbench") is not True or not isinstance(name, str):
        return None
    try:
        check_name(name)
    except ValueError:
        return None
    return None if name.lower() in RESERVED else name


# --- the workbench: one repo per app, cloned inside a parent workbench repo ---------------------------------------
# A workbench is a repo whose .sdlc/config.json says `"workbench": true` (exactly true), with workbench.json at its
# root listing the repos cloned inside it. product-rebuild's repos.yaml is never read: the two are kept apart.
# workbench.json is committed, so every value in it is untrusted: names are plain folder names one level below the
# workbench, never `.git`, `.sdlc`, `.claude` or anything with a path separator, drive or leading dash.

WORKBENCH_FILE = "workbench.json"
WORKBENCH_SCOPE = "(workbench)"
ROLES = ("app", "specs", "tests", "designs", "other")
_NAME_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-")
_CONTRACT_KEYS = ("provides", "consumes")


# The code points HFS+ ignores in a name (git's is_hfs_dotgit), so `.g‌it` opens `.git` there
HFS_IGNORED = dict.fromkeys([0x200C, 0x200D, 0x200E, 0x200F, *range(0x202A, 0x202F), *range(0x206A, 0x2070), 0xFEFF])


def dot_segment(seg, name):
    """A path segment a filesystem opens as the dot folder `name` (`.git`, `.claude`, `.sdlc`): in any case (macOS
    and Windows ignore it), with the trailing dots or spaces and the NTFS stream suffix Windows ignores, the code
    points HFS+ ignores, or its numbered 8.3 short name (dot dropped, six characters, `~1`; `~1`-`~4` past `.git`, as
    git bars them; not the hashed short name Windows gives past `~4`). Case is folded as APFS folds it (`.ſdlc` opens
    `.sdlc`) and as NTFS upper-cases it (`.gıt` may open `.git`). Every check of those folders uses this one rule, so
    they can't drift apart."""
    seg = str(seg).translate(HFS_IGNORED).split(":", 1)[0].rstrip(". ")
    short = name.lstrip(".")[:6]
    names = {name} | {f"{short}~{n}" for n in ((1,) if name == ".git" else (1, 2, 3, 4))}
    return seg.casefold() in names or seg.upper().casefold() in names


DEFAULT_BASELINE = ".sdlc/baseline.md"


def configured_baseline(root, cfg):
    """Config's `baseline` (a non-blank string), else .sdlc/baseline.md, spelled one way (`./`, `//` and `..` folded,
    an absolute path in the repo made relative, by its text). The one reader: Ship, scaffold, doctor and the trust
    anchor call it, and CI's invariants.py (`baseline_path`) mirrors it (parity-tested); all read only inside the
    repo, never through a link."""
    import os
    import re
    path = cfg.get("baseline") if isinstance(cfg, dict) else None
    if not isinstance(path, str) or not path.strip():
        return DEFAULT_BASELINE
    path = path.replace("\\", "/")
    if odd_name(path):
        return path  # refused by the readers before any filesystem call sees it
    if os.path.isabs(path) or path.startswith("//") or re.match(r"[A-Za-z]:", path):
        # by its text: resolving a value out of the repo would open it (a UNC path: a remote share)
        for prefix in (os.path.abspath(root), os.path.realpath(root)):
            prefix = prefix.replace("\\", "/").rstrip("/") + "/"
            if os.path.normcase(path).startswith(os.path.normcase(prefix)):
                path = path[len(prefix):]
                break
        else:
            return path  # refused by the readers before any filesystem call sees it
    return posixpath.normpath(path)


def baseline_value_problem(cfg):
    """Why config's `baseline` is ignored (set but not a non-blank string), or None: doctor's warning."""
    if isinstance(cfg, dict) and "baseline" in cfg:
        value = cfg["baseline"]
        if not isinstance(value, str) or not value.strip():
            return f"config's `baseline` ({json_text(value)}) isn't a path, so {DEFAULT_BASELINE} is used"
    return None


def json_text(value):
    import json
    return json.dumps(value, ensure_ascii=False)


def baseline_tests(text):
    """[(package, test)] from a baseline's Failing tests rows, not its header, divider or the template's 'none' row:
    the one rule (CI's invariants.py mirrors it, parity-tested)."""
    import re
    section = re.search(r"^## Failing tests\s*$(.*?)(?=^## |\Z)", text or "", re.M | re.S)
    rows = []
    for line in (section.group(1) if section else "").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) >= 2 and not set(cells[0]) <= set("-: ") \
                and cells[0] not in ("Package", "—", "-") and cells[1].lower() not in ("none", ""):
            rows.append((cells[0], cells[1]))
    return rows


def odd_name(text):
    """Whether a name has a control or format character, which could fake a section of a brief or hide a name."""
    import unicodedata
    return any(unicodedata.category(c) in ("Cc", "Cf", "Zl", "Zp") for c in str(text))


def git_segment(seg):
    """A path segment a filesystem opens as a git dir (dot_segment for `.git`)."""
    return dot_segment(seg, ".git")


def _inside(base, rel):
    """The full path of `rel` under `base`, or OSError when, after links, it leaves `base` or lands in a git dir: the
    file is committed, so a link to another file is never read (a FIFO or /dev/zero would hang the hook too)."""
    import os
    full = os.path.join(base, rel)
    real_base = os.path.normcase(os.path.realpath(base))
    real = os.path.normcase(os.path.realpath(full))
    try:
        inside = os.path.commonpath([real_base, real]) == real_base
    except ValueError:  # another drive
        inside = False
    if not inside or any(git_segment(x) for x in os.path.relpath(real, real_base).split(os.sep)):
        raise OSError(f"{rel} is a link out of the repo or into .git: not read")
    if os.path.exists(real) and not os.path.isfile(real):  # a FIFO, device or folder would hang or fail the hook
        raise OSError(f"{rel} isn't a regular file: not read")
    return full


def open_regular(full):
    """`full` opened for text reading only when it is a regular file, judged on the open descriptor: a FIFO swapped
    in after a path check can't make the reader wait (opened non-blocking, then fstat). OSError otherwise."""
    import os
    import stat
    fd = os.open(full, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0))  # Windows: no 0x1A stop
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError(f"{full} isn't a regular file: not read")
        return os.fdopen(fd, encoding="utf-8")
    except BaseException:
        os.close(fd)
        raise


def read_repo_text(base, rel):
    """The text of the committed file `rel` under `base`, or None when it's missing, unreadable, or a link out of the
    repo or into .git (_inside): read as absent, never through the link."""
    try:
        with open_regular(_inside(base, rel)) as f:
            return f.read()
    except (OSError, ValueError):
        return None


def read_record(base, rel):
    """The JSON object record `rel` under `base`, read only as a regular file inside the repo (read_repo_json); {} when
    it is missing, unreadable, not JSON or not an object. The one reader of the hooks' .sdlc/.work records (CH-11)."""
    try:
        data = read_repo_json(base, rel)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def read_repo_json(base, rel):
    """The JSON file `rel` under `base` (a repo root), read only when _inside allows it."""
    import json
    with open_regular(_inside(base, rel)) as f:
        return json.load(f)


DONE_MOST, DONE_LONGEST = 10, 200  # a Definition of Done: at most 10 one-line items of at most 200 characters
DONE_HEADING = r"^##[ \t]+Definition of Done[ \t]*$"  # the change file's section, read one way by Ship and the anchor


def done_problem(items):
    """Why `items` can't be a Definition of Done, or None: 1 to DONE_MOST strings, each one line, non-empty and at
    most DONE_LONGEST characters."""
    if not isinstance(items, list) or not 1 <= len(items) <= DONE_MOST:
        return f"a Definition of Done is 1 to {DONE_MOST} items"
    for x in items:
        if not isinstance(x, str) or not x.strip() or len(x) > DONE_LONGEST or len(x.splitlines()) != 1:
            return f"each item is one line of 1 to {DONE_LONGEST} characters, not {str(x)[:40]!r}"
        if " — " in x:
            return f"an item can't hold ' — ' (it separates an item from its evidence): {x[:40]!r}"
    return None


def done_config(root):
    """(items, problem): the repo's Definition of Done (config `done`), and why a value that is there isn't a valid
    one (then items is []); ([], None) when there is none."""
    import os
    try:
        cfg = read_repo_json(root, ".sdlc/config.json")
    except FileNotFoundError:
        return [], None
    except Exception:  # there but unreadable or not JSON: the list can't be known, so it fails closed
        if os.path.lexists(os.path.join(root, ".sdlc", "config.json")):
            return [], ".sdlc/config.json can't be read as JSON"
        return [], None
    if not isinstance(cfg, dict):
        return [], ".sdlc/config.json isn't a JSON object"
    items = cfg.get("done")
    if items is None or items == []:  # an empty list means none
        return [], None
    problem = done_problem(items)
    return ([], problem) if problem else ([x.strip() for x in items], None)


MODES = ("full", "advisory")
PROFILES = ("standard", "guided")  # guided: a user who doesn't read code (skills/orchestrator/references/guided.md)
SKIPPABLE = ("security-review", "code-review", "ui-review", "pr")
ANCHOR = ".sdlc/.work/trust-anchor.json"  # the trust anchor's record; its `_config` holds the accepted mode and skips
CONFIG_KEY = "_config"


def session_project(cwd=None):
    """The session's project folder for a call made in `cwd`: CLAUDE_PROJECT_DIR, except when `cwd` is inside it in a
    linked worktree of the project's own repo (`git worktree add`, Claude Code's .claude/worktrees/), which is then the
    project: the main checkout's features and config don't gate a call there. Only a worktree git registered counts
    (its admin folder under the project's .git/worktrees/ names this checkout), so a hand-made .git file doesn't. A
    separate repo inside the project (a workbench's app repo, a nested repo) keeps the project. None when unset."""
    import os
    project = os.environ.get("CLAUDE_PROJECT_DIR") or None
    if not project or not isinstance(cwd, str) or not cwd:
        return project
    try:
        top = os.path.normcase(os.path.realpath(project))
        d = os.path.realpath(cwd if os.path.isdir(cwd) else os.path.dirname(cwd))
        while os.path.normcase(d).startswith(top.rstrip(os.sep) + os.sep):
            dot = os.path.join(d, ".git")
            if os.path.isdir(dot):
                return project  # a repo of its own
            if os.path.isfile(dot):
                return d if _registered_worktree(project, d) else project
            d = os.path.dirname(d)
    except (OSError, ValueError):
        pass
    return project


def _registered_worktree(project, checkout):
    """True when `checkout` is a linked worktree of the repo at `project`: its .git file names
    <project>/.git/worktrees/<name>, whose gitdir file names `checkout`/.git back."""
    import os

    def first_line(path):
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.readline().strip()
    line = first_line(os.path.join(checkout, ".git"))
    if not line.startswith("gitdir:"):
        return False
    admin = os.path.realpath(os.path.join(checkout, line[len("gitdir:"):].strip()))
    worktrees = os.path.realpath(os.path.join(project, ".git", "worktrees"))
    if os.path.normcase(os.path.dirname(admin)) != os.path.normcase(worktrees):
        return False
    back = os.path.realpath(os.path.join(admin, first_line(os.path.join(admin, "gitdir"))))
    return os.path.normcase(back) == os.path.normcase(os.path.realpath(os.path.join(checkout, ".git")))


def gate_root(path, session=True):
    """The folder whose config sets the mode and skips for a call at `path`, the same for every reader and the trust
    anchor: from the session's project folder (session_project) when set, else `path`, the outermost folder
    holding `.sdlc` up to its git top level (a nested `.sdlc` inside the repo can't redirect it), else the nearest one
    up; for an app repo of a workbench, the workbench. None when no folder up holds `.sdlc`: nothing is read or
    written then."""
    import os
    start = os.path.abspath((session_project(path or os.getcwd()) if session else None) or path or os.getcwd())
    d = start if os.path.isdir(start) else os.path.dirname(start)
    held = []
    probe = d
    while True:
        if os.path.isdir(os.path.join(probe, ".sdlc")):
            held.append(probe)
        if os.path.exists(os.path.join(probe, ".git")) and held:
            break  # the repo's top: the outermost `.sdlc` within it decides
        parent = os.path.dirname(probe)
        if parent == probe:
            break
        probe = parent
    if not held:
        return None
    root = held[-1] if os.path.exists(os.path.join(probe, ".git")) else held[0]
    parent = os.path.dirname(os.path.realpath(root))
    try:
        if os.path.isfile(os.path.join(parent, WORKBENCH_FILE)) and guarded_workbench(parent):
            return parent
    except Exception:
        pass
    return root


def _gating(raw):
    """(mode, skips) as a config object states them: unknown values count as full and are left out."""
    raw = raw if isinstance(raw, dict) else {}
    mode = raw.get("mode") if raw.get("mode") in MODES else "full"
    listed = raw.get("skip") if isinstance(raw.get("skip"), list) else []
    return mode, (sorted({x for x in listed if x in SKIPPABLE}) if mode == "full" else [])


CONFIG = ".sdlc/config.json"
_EMPTY = object()  # repo_config's default for a missing file: a fresh {} each call


def repo_config(root, missing=_EMPTY):
    """(config, None) for the repo's .sdlc/config.json — `missing` ({} by default) when there is none — or (None,
    why it can't be used): a link out of the repo or into .git, unreadable, not JSON, not a JSON object. The one
    reader of it, read only from a regular file inside the repo; each caller keeps its own answer to a config it
    can't use."""
    import json
    import os
    if not os.path.lexists(os.path.join(root, ".sdlc", "config.json")):
        return ({} if missing is _EMPTY else missing), None
    text = read_repo_text(root, CONFIG)
    if text is None:
        return None, f"{CONFIG} is a link out of the repo, or can't be read"
    try:
        cfg = json.loads(text)
    except ValueError as e:
        return None, f"{CONFIG} isn't valid JSON ({e})"
    if not isinstance(cfg, dict):
        return None, f"{CONFIG} isn't a JSON object"
    return cfg, None


def _config(root):
    """The config object at `root`: {} on any doubt."""
    try:
        return repo_config(root)[0] or {}
    except Exception:
        return {}


def profile_of(cfg):
    """`guided` when a config object says so, else `standard`."""
    return "guided" if isinstance(cfg, dict) and cfg.get("profile") == "guided" else "standard"


def profile(root):
    """The working config's profile at `root`. It is agent-writable: a check it loosens reads the feature's Base
    instead (review_rounds.guided_at_base). Never raises."""
    return profile_of(_config(root)) if root else "standard"


def _committed_config(root):
    """HEAD's committed config at `root`, parsed, or None when git can't say (a short timeout: a stalled git must
    not hold a hook to its own limit) or it isn't JSON."""
    import json
    import gitq
    out = gitq.text(root, "show", "HEAD:./.sdlc/config.json", timeout=2)
    try:
        return None if out is None else json.loads(out)
    except ValueError:
        return None


def _anchor_entry(root):
    """The trust anchor's accepted-config record at `root` when it is readable and well formed, else None."""
    import json
    try:
        with open_regular(_inside(root, ANCHOR)) as f:  # a regular file inside the repo only
            entry = json.load(f).get(CONFIG_KEY)
    except Exception:
        return None
    return entry if valid_record(entry) else None


def configured(root):
    """(mode, skips) the working config at `root` asks for, accepted or not."""
    return _gating(_config(root))


def committed(root):
    """(mode, skips) HEAD's committed config at `root` states, or full with none when git can't say (a short
    timeout: a stalled git must not hold a hook to its own limit)."""
    try:
        raw = _committed_config(root)
        return _gating(raw) if raw is not None else ("full", [])
    except Exception:
        return "full", []


def accepted(root):
    """(mode, skips) the user has accepted here: the trust anchor's record; with no readable, well-formed record,
    HEAD's committed config (a team's choice on a fresh clone)."""
    try:
        entry = _anchor_entry(root)
        if entry:
            return _gating(entry)
    except Exception:
        pass
    return committed(root)


def ensure_work_dir(base):
    """Make `<base>/.sdlc/.work/` (when missing) holding a `.gitignore` of `*`, so whichever hook writes there first,
    the folder never shows as untracked (an existing .gitignore is kept, and a link there is never written through).
    The one way every hook creates the folder. Never raises."""
    import os
    try:
        work = os.path.join(base, ".sdlc", ".work")
        os.makedirs(work, exist_ok=True)
        with open(os.path.join(work, ".gitignore"), "x", encoding="utf-8") as f:
            f.write("# sdlc's working files: never committed\n*\n")
    except OSError:
        pass  # the record matters more; setup's gitignore step still adds the folder


def write_record(base, rel, data):
    """Write the JSON record `rel` under `base` as a fresh regular file swapped into place: a FIFO there can't hang
    the hook and a link there is replaced, never written through. False when it can't be written."""
    import json
    import os
    import tempfile
    full = os.path.join(base, rel)
    try:
        work = rel.replace("\\", "/").startswith(".sdlc/.work/")
        os.makedirs(os.path.dirname(full), exist_ok=True)
        folder = os.path.realpath(os.path.dirname(full))
        real_base = os.path.realpath(base)
        if folder != real_base and not folder.startswith(real_base + os.sep):
            return False  # a linked folder would carry the record out of the repo
        if work:  # the folder ignores itself, whoever made it and whether or not setup's gitignore step ran (an app
            # repo's existing .sdlc/.work: 3.15.0 smoke test G, then approval review r7); an existing file is kept
            ensure_work_dir(base)
        fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=os.path.dirname(full))
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, full)
        return True
    except OSError:
        try:
            os.remove(tmp)
        except (OSError, NameError):
            pass
        return False


def valid_record(entry):
    """The trust anchor's accepted mode-and-skips record is well formed: a known mode, a list of known step
    names and, when present, a known approval policy (a record from before 3.16 has none). Anything else counts as
    damaged (never as accepted)."""
    return (isinstance(entry, dict) and entry.get("mode") in MODES and isinstance(entry.get("skip"), list)
            and all(isinstance(x, str) and x in SKIPPABLE for x in entry["skip"])
            and entry.get("approval", APPROVALS[0]) in APPROVALS
            and isinstance(entry.get("guards", []), list)  # a guard name this version doesn't know is skipped, not damage
            and _budget_value(entry.get("review_budget", BUDGET_DEFAULT)) is not None
            and entry.get("models_top", MODEL_DEFAULTS["top"]) in MODEL_CHOICES["top"]
            and _app_value(entry.get("control_app")) == entry.get("control_app"))


# Model tiers (ADR 0040): config `"models": {"top": …, "standard": …}`. `session` dispatches without a model, so the
# subagent runs on whatever model the session runs; the model router can't see that model, so it checks no floor then
MODEL_RANK = {"sonnet": 1, "opus": 2, "fable": 3}
MODEL_CHOICES = {"top": ("opus", "fable", "session"), "standard": ("sonnet", "opus", "fable", "session")}
MODEL_DEFAULTS = {"top": "opus", "standard": "sonnet"}


def _models(raw):
    out = dict(MODEL_DEFAULTS)
    models_raw = raw.get("models") if isinstance(raw, dict) else None
    if isinstance(models_raw, dict):
        out.update({k: models_raw[k] for k, ok in MODEL_CHOICES.items() if models_raw.get(k) in ok})
    return out


def models_configured(root):
    """Each tier's model as the working config at `root` asks, accepted or not. Never raises."""
    try:
        return _models(_config(root))
    except Exception:
        return dict(MODEL_DEFAULTS)


def top_committed(root):
    """The top tier HEAD's committed config states (the default when git can't say)."""
    try:
        raw = _committed_config(root)
        return _models(raw)["top"] if raw is not None else MODEL_DEFAULTS["top"]
    except Exception:
        return MODEL_DEFAULTS["top"]


def top_accepted(root):
    """The top tier the user accepted here: the trust anchor's record (without one, HEAD's committed config)."""
    entry = _anchor_entry(root)
    if entry and "models_top" in entry:
        return entry["models_top"]
    return top_committed(root)


def models(root):
    """{"top": …, "standard": …}: each tier's model from config `models`, the default for a missing or unknown value.
    A top tier of `session` lowers the reviews to whatever the session runs, a relaxation, so it counts only once the
    user accepted it (the trust anchor, as for `approval` and a longer `review_budget`); until then the accepted top
    tier holds. A named model only raises a floor: at once. Never raises."""
    out = models_configured(root)
    try:
        if out["top"] == "session" and top_accepted(root) != "session":
            accepted = top_accepted(root)
            out["top"] = accepted if accepted in MODEL_CHOICES["top"] else MODEL_DEFAULTS["top"]
    except Exception:
        out["top"] = MODEL_DEFAULTS["top"]
    return out


# The control app (spec 14, CLP-FR-014): config `"control_app": {"endpoint_file": "<path>"}` names the file where the app
# writes its socket's path. While one is registered, plan and queue approvals count only when the app says the owner
# approved them (hooks/control_app.py). Any change to it, added, changed or removed, waits for the user's reply to the
# trust anchor: it moves where approvals come from. Until then the accepted value holds.
APP_INVALID = "invalid"  # a `control_app` there but malformed: approvals are refused until it is fixed (fail closed)


def _app_value(raw):
    """A `control_app` config value as the anchor keeps it: None (no app), the endpoint file's path as written, or
    APP_INVALID."""
    if raw is None:
        return None
    if raw == APP_INVALID:
        return APP_INVALID
    path = raw.get("endpoint_file") if isinstance(raw, dict) else raw if isinstance(raw, str) else None
    if not isinstance(path, str) or not path.strip() or "\n" in path:
        return APP_INVALID
    return path.strip()


def app_configured(root):
    """The control app the working config at `root` names, accepted or not (see _app_value)."""
    try:
        raw = _config(root)
        return _app_value(raw.get("control_app") if isinstance(raw, dict) else None)
    except Exception:
        return APP_INVALID


def app_committed(root):
    """The control app HEAD's committed config names (None when git can't say)."""
    try:
        raw = _committed_config(root)
        return _app_value(raw.get("control_app")) if isinstance(raw, dict) else None
    except Exception:
        return None


def app_accepted(root):
    """The control app the user accepted here: the trust anchor's record (without one, HEAD's committed config)."""
    entry = _anchor_entry(root)
    if entry and "control_app" in entry:
        return entry["control_app"]
    return app_committed(root)


def control_app(root):
    """The control app approvals are asked of at `root`: the accepted one, whatever config says until the user
    replied to the trust anchor's notice. None when none is. Never raises (APP_INVALID on an error: fail closed)."""
    try:
        return app_accepted(gate_root(root) or root)
    except Exception:
        return APP_INVALID


# Review's command budget in seconds (ADR 0040, ADR 0012): config `review_budget`. Under the default is stricter and
# counts at once; above it, only once the trust anchor has shown it and the user replied. At most 590 s: the tool's
# own limit (600 s) has to stay past the kill
BUDGET_DEFAULT, BUDGET_LEAST, BUDGET_MOST = 120, 30, 590


def _budget_value(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and BUDGET_LEAST <= v <= BUDGET_MOST else None


def _budget(raw):
    return (_budget_value(raw.get("review_budget")) if isinstance(raw, dict) else None) or BUDGET_DEFAULT


def budget_configured(root):
    """The budget the working config at `root` asks for, accepted or not."""
    return _budget(_config(root))


def budget_committed(root):
    """The budget HEAD's committed config states (the default when git can't say)."""
    try:
        raw = _committed_config(root)
        return _budget(raw) if raw is not None else BUDGET_DEFAULT
    except Exception:
        return BUDGET_DEFAULT


def budget_accepted(root):
    """The budget the user accepted here: the trust anchor's record (without one, HEAD's committed config)."""
    entry = _anchor_entry(root)
    if entry and "review_budget" in entry:
        return entry["review_budget"]
    return budget_committed(root)


def review_budget(root):
    """Seconds a command other than the project's own may run in Review at `root`: config's, but one longer than the
    budget the user accepted counts only once they accept it; a shorter one at once. Longer than the accepted one,
    not than the default: 60 s accepted and 300 s asked stays 60 s until the reply, never 120. Never raises."""
    try:
        return min(budget_configured(root), budget_accepted(root))
    except Exception:
        return BUDGET_DEFAULT


# Plan approval (ADR 0031), in order of more stops: `high-risk` (default, the flow's own stops, unenforced), `ml`
# (every M and L waits for the user's approval before Build), `always` (S too)
APPROVALS = ("high-risk", "ml", "always")
APPROVAL_TRACKS = {"high-risk": (), "ml": ("M", "L"), "always": ("S", "M", "L")}


def _approval(raw):
    value = raw.get("approval") if isinstance(raw, dict) else None
    return value if value in APPROVALS else APPROVALS[0]


def approval_configured(root):
    """The approval policy the working config at `root` asks for, accepted or not."""
    return _approval(_config(root))


def approval_committed(root):
    """The approval policy HEAD's committed config states (high-risk when git can't say)."""
    try:
        raw = _committed_config(root)
        return _approval(raw) if raw is not None else APPROVALS[0]
    except Exception:
        return APPROVALS[0]


def approval_accepted(root):
    """The approval policy the user accepted here: the trust anchor's record (a record without one, or none,
    falls back to HEAD's committed config)."""
    entry = _anchor_entry(root)
    if entry and "approval" in entry:
        return entry["approval"]
    return approval_committed(root)


def approval(root):
    """The approval policy the gates honour at `root`: config's, but a move to fewer stops counts only once the trust
    anchor has shown it and the user replied; a stricter one at once. Never raises."""
    try:
        want = approval_configured(root)
        ok = approval_accepted(root)
        return want if APPROVALS.index(want) >= APPROVALS.index(ok) else ok
    except Exception:
        return APPROVALS[0]


# Opt-in guards (ADR 0032), each `"guards": {"<key>": true}` in config; the name people type is the key with dashes
GUARDS = ("s_tests", "dependencies", "lint_config", "ui_evidence")


def guard_name(key):
    return key.replace("_", "-")


def _guards(raw):
    listed = raw.get("guards") if isinstance(raw, dict) else None
    return sorted(k for k in GUARDS if isinstance(listed, dict) and listed.get(k) is True)


def guards_configured(root):
    """The guards the working config at `root` turns on, accepted or not."""
    return _guards(_config(root))


def guards_committed(root):
    """The guards HEAD's committed config turns on (none when git can't say)."""
    try:
        raw = _committed_config(root)
        return _guards(raw) if raw is not None else []
    except Exception:
        return []


def guards_accepted(root):
    """The guards the user accepted here: the trust anchor's record (without one, HEAD's committed config)."""
    entry = _anchor_entry(root)
    try:
        if entry and "guards" in entry:
            return sorted(x for x in entry["guards"] if x in GUARDS)
    except Exception:
        pass
    return guards_committed(root)


def guards(root):
    """The guards the gates honour at `root`: one config turns on counts at once; one it turns off stays on until
    the trust anchor has shown that and the user replied. Never raises."""
    try:
        return sorted(set(guards_configured(root)) | set(guards_accepted(root)))
    except Exception:
        return []


def needs_approval(policy, track):
    """Whether a feature on `track` (S, M, L) waits for the user's plan approval under `policy`."""
    return track in APPROVAL_TRACKS.get(policy, ())


def effective(root):
    """(mode, skips) the hooks honour at `root`: what config asks, but only as far as the user accepted it, so a
    relaxing edit counts only once the trust anchor has shown it and the user replied (ADR 0030)."""
    want_mode, want_skip = configured(root)
    if want_mode == "full" and not want_skip:
        return "full", []  # nothing to relax: no record or git read on this, the common path
    ok_mode, ok_skip = accepted(root)
    if want_mode == "advisory":
        return ("advisory", []) if ok_mode == "advisory" else ("full", [])
    return "full", ([x for x in want_skip if x in ok_skip] if ok_mode == "full" else want_skip)


def mode(root):
    """The effective mode at `root` (effective): `advisory` (skills and agents as aids, no hook gates anything) or
    `full`, the default. Never raises."""
    try:
        return effective(root)[0] if root else "full"
    except Exception:
        return "full"


def advisory(root):
    """Whether the hooks stay silent at `root` (a gate_root): the effective mode is advisory."""
    return mode(root) == "advisory"


def advisory_from(path):
    """advisory() for a call at `path` (a cwd or file), through gate_root. Never raises."""
    try:
        return advisory(gate_root(path))
    except Exception:
        return False


def skipped(root):
    """The steps the effective config skips at `root` (full mode only, known names only, accepted only)."""
    try:
        return effective(root)[1] if root else []
    except Exception:
        return []


def is_workbench(root, need_manifest=True):
    """True when root's own config says `"workbench": true` and (unless need_manifest is False, for the command that
    writes the first entry) workbench.json exists beside it. Any read error: False (never a guess)."""
    import os
    try:
        declared = read_repo_json(root, ".sdlc/config.json").get("workbench") is True
    except Exception:
        return False
    return declared and (not need_manifest or os.path.isfile(os.path.join(root, WORKBENCH_FILE)))


SEEDED_MARKER = ".sdlc/.work/read-only-seeded"  # the read-only watch has taken this workbench's first look


def guarded_workbench(root):
    """For the write guards: a workbench (is_workbench), a folder holding workbench.json whose .sdlc/config.json
    exists but can't be read as an object (a merge-conflict marker, a bad edit), or one the read-only watch has
    seeded (its marker), so `"workbench": false` in a config the agent can edit never turns them off. The guards fail
    closed there."""
    import os
    if is_workbench(root):
        return True
    if os.path.isfile(os.path.join(root, SEEDED_MARKER)):  # whatever workbench.json and the config say now
        return True
    config = os.path.join(root, ".sdlc", "config.json")
    if not os.path.isfile(os.path.join(root, WORKBENCH_FILE)) or not os.path.exists(config):
        return False
    try:
        return not isinstance(read_repo_json(root, ".sdlc/config.json"), dict)
    except Exception:
        return True


NO_PUSH = "sdlc-read-only-repo-no-push"  # the push URL of a read-only repo: not a repo, so every push fails


def disable_push(folder):
    """Point every remote's push URL of a read-only repo at NO_PUSH, so nothing reaches the other team's remote;
    fetch and pull keep their URLs. Errors: ValueError."""
    import gitq
    code, out, err = gitq.run(folder, "remote")
    if code:
        raise ValueError(f"git remote failed in {folder}: {err.strip()}")
    for remote in out.split():
        code, _, err = gitq.run(folder, "remote", "set-url", "--push", remote, NO_PUSH)
        if code:
            raise ValueError(f"couldn't disable push for {remote} in {folder}: {err.strip()}")


def workbench_of(root):
    """The workbench an app repo belongs to (its config's `"workbench": "<name>"`), else None; any read error: None."""
    import os
    try:
        value = read_repo_json(root, ".sdlc/config.json").get("workbench")
    except Exception:
        return None
    return value.strip() if isinstance(value, str) and value.strip() else None


# Folders and files the workbench owns itself: a repo listed under one of these names would take them over
RESERVED = frozenset({"contract", "docs", "infras", "knowledge", "workbench.json", "claude.md", "agents.md",
                      "readme.md"})


def check_url(url):
    """The URL when it can only be a clone URL handed to git after `--`, else ValueError: no leading `-`, no
    whitespace, control or shell characters, and no `<helper>::` transport (`ext::` runs a command)."""
    import re
    bad = re.compile(r"[\s\x00-\x1f\x7f;|&$`<>()'\"]")
    if (not isinstance(url, str) or not url or url.startswith("-") or bad.search(url)
            or re.match(r"^[A-Za-z][\w+.-]*::", url)):
        raise ValueError(f"url {url!r} must be a clone URL (https://, ssh://, git@host:path or a local path; no "
                         "spaces, shell characters or <transport>:: helpers)")
    return url


def repo_dir(root, name):
    """root/<name> for a manifest or state name: a plain folder name whose folder, when it exists, is a real folder
    directly in the workbench (any link is refused, even to a sibling: a read-only repo under a writable name); else
    ValueError."""
    import os
    path = os.path.join(root, check_name(name))
    if os.path.lexists(path) and (os.path.islink(path) or os.path.normcase(os.path.realpath(path))
                                  != os.path.normcase(os.path.join(os.path.realpath(root), name))):
        raise ValueError(f"{name}/ is a link, not a repo cloned in the workbench: sdlc never follows one (outside the "
                         "workbench, or to another listed repo)")
    return path


def ignored_name(line):
    """The folder a .gitignore line ignores at the root (`api`, `api/`, `/api`, `/api/` → api), else None."""
    x = line.strip()
    return x.strip("/") if x and not x.startswith(("#", "!")) and "/" not in x.strip("/") else None


def check_branch(branch):
    """The branch name when it is one sdlc records and puts in the commands it suggests: letters, digits, '.', '_',
    '-' and '/' (no leading '-', no '..' or '//', no trailing '/', '.' or '.lock'); else ValueError."""
    import re
    ok = (isinstance(branch, str) and len(branch) <= 200 and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", branch)
          and ".." not in branch and "//" not in branch and not branch.endswith(("/", ".", ".lock")))
    if not ok:
        raise ValueError(f"{branch!r} isn't a branch name sdlc records (letters, digits, '.', '_', '-' and '/')")
    return branch


def check_name(name):
    """The name when it is a plain folder name, else ValueError."""
    ok = (isinstance(name, str) and 0 < len(name) <= 100 and set(name) <= _NAME_CHARS
          and name[0] not in ".-" and name not in (".", ".."))
    if not ok:
        raise ValueError(f"{name!r} is not a plain folder name (letters, digits, '.', '_', '-'; "
                         "not starting with '.' or '-')")
    return name


def _check_entry(i, entry, seen):
    where = f"not run: {WORKBENCH_FILE} repos[{i}]"
    if not isinstance(entry, dict):
        raise ValueError(f"{where} is not an object")
    try:
        name = check_name(entry.get("name"))
    except ValueError as e:
        raise ValueError(f"{where}: {e}")
    if name.lower() in seen:  # Specs and specs are one folder on macOS and Windows
        raise ValueError(f"{where}: duplicate name {name!r}")
    if name.lower() in RESERVED:
        raise ValueError(f"{where}: {name!r} is the workbench's own (reserved: {', '.join(sorted(RESERVED))})")
    seen.add(name.lower())
    url = entry.get("url")
    try:
        check_url(url)
    except ValueError as e:
        raise ValueError(f"{where} ({name}): {e}")
    role = entry.get("role")
    if role not in ROLES:
        raise ValueError(f"{where} ({name}): role must be one of {', '.join(ROLES)}")
    write = entry.get("write", False)
    if not isinstance(write, bool):
        raise ValueError(f"{where} ({name}): write must be true or false")
    if write and role != "app":
        raise ValueError(f"{where} ({name}): only an app repo can be writable")
    owner = entry.get("owner")
    if owner is not None and not isinstance(owner, str):
        raise ValueError(f"{where} ({name}): owner must be a team handle")
    contract = entry.get("contract")
    if contract is not None:
        if (not isinstance(contract, dict) or not set(contract) <= set(_CONTRACT_KEYS)
                or not all(isinstance(v, str) and v[:1] == "v" and v[1:].isdigit() for v in contract.values())):
            raise ValueError(f"{where} ({name}): contract must be {{\"provides\"|\"consumes\": \"v<N>\"}}")
    return {"name": name, "url": url, "role": role, "write": write, "owner": owner, "contract": contract or {}}


def _repos_list(root):
    """(repos, None): workbench.json's `repos` list as written; or (None, why) when it can't be read as JSON (a link
    out of the repo reads as unreadable) or has no `repos` list. The one reader of the manifest."""
    try:
        data = read_repo_json(root, WORKBENCH_FILE)
    except (OSError, ValueError) as e:
        return None, f"not run: {WORKBENCH_FILE} is not readable JSON ({e})"
    repos = data.get("repos") if isinstance(data, dict) else None
    if not isinstance(repos, list):
        return None, f"not run: {WORKBENCH_FILE} needs a \"repos\" list"
    return repos, None


def manifest(root):
    """The repos workbench.json lists, validated: [{name, url, role, write, owner, contract}]. A missing file is an
    empty workbench; anything malformed is ValueError("not run: workbench.json …")."""
    import os
    path = os.path.join(root, WORKBENCH_FILE)
    if not os.path.exists(path):
        return []
    repos, why = _repos_list(root)
    if why:
        raise ValueError(why)
    seen = set()
    return [_check_entry(i, entry, seen) for i, entry in enumerate(repos)]


def workbench_scopes(root):
    """One scope per writable repo (its folder, the commands and stack from its own .sdlc/config.json), then the
    workbench itself. `configured` False when an app has no readable config of its own yet. A separated workbench's
    codebase has no config of its own: its scopes are the workbench config's (scopes, rooted in its folder)."""
    import os
    try:
        own = read_repo_json(root, ".sdlc/config.json")
    except (OSError, ValueError):
        own = {}
    own = _dict(own)
    code = code_root(own)
    out = []
    for repo in manifest(root):
        if not repo["write"]:
            continue
        try:
            folder = repo_dir(root, repo["name"])
        except ValueError:
            continue  # links outside the workbench: never a scope sdlc reads or runs in
        if repo["name"] == code:
            try:
                out += [dict(sc, repo=repo, configured=True) for sc in scopes(own)]
            except ValueError:
                pass  # a package path out of the codebase (S-2): never a scope (codebase_problem refuses to run)
            continue
        try:
            cfg = read_repo_json(folder, ".sdlc/config.json")
            cfg = cfg if isinstance(cfg, dict) else {}
            configured = True
        except (OSError, ValueError):
            cfg, configured = {}, False
        out.append({"name": repo["name"], "path": repo["name"], "stack": _dict(cfg.get("project")).get("stack"),
                    "commands": _dict(cfg.get("commands")), "accept": cfg.get("accept", {}), "named": True,
                    "repo": repo, "configured": configured})
    out.append({"name": WORKBENCH_SCOPE, "path": ".", "stack": None,
                "commands": {} if code else _dict(own.get("commands")),  # separated: the codebase's commands
                "accept": {}, "named": True, "repo": None, "configured": True})
    return out


def separated(root):
    """The codebase folder of a separated workbench at root (ADR 0034): config's `separated` (code_root), listed in
    workbench.json as a writable repo; else None. Any read error: None (doctor reports it)."""
    try:
        name = code_root(read_repo_json(root, ".sdlc/config.json"))
        if name and any(r["name"] == name and r["write"] for r in manifest(root)):
            repo_dir(root, name)  # a plain folder in the workbench, never a link out of it (S-1)
            return name
    except Exception:
        pass
    return None


def codebase_problem(root, config):
    """None, or why the commands config names can't run: config names a separated codebase (code_root) that
    separated(root) doesn't confirm (unlisted, read-only, or a link out of the workbench), or whose packages lead
    out of it (a `..` path). The one check every caller that runs commands makes, so config alone never decides
    where they run."""
    import os
    code = code_root(config)
    if code and separated(root) != code:
        return (f"not run: the separated codebase {code}/ isn't a writable repo folder listed in {WORKBENCH_FILE} (a "
                f"plain folder in the workbench, not a link): fix it with scaffold.py separated {code}")
    if code and not os.path.isdir(os.path.join(root, code, ".git")):  # a fresh clone of the workbench (CR2-02)
        return f"not run: the separated codebase {code}/ is not cloned: run scaffold.py separated {code}"
    if code:
        try:
            scopes(config)  # a package path out of the codebase (S-2)
        except ValueError as e:
            return f"not run: {e}"
    return None


BRANCH_PATTERN_DEFAULT = "{feature}"
_FEATURE_PREFIX = r"^\d{4}-\d{2}-\d{2}-(?:trivial|s|m|l)-"


def branch_name(pattern, feature):
    """The codebase branch of a separated workbench's feature: config `branch_pattern` (default `{feature}`) with
    `{feature}` the feature's name and `{slug}` that name without its date and track. ValueError when the pattern
    isn't a string naming at least one of the two and no other `{…}`, or doesn't make a branch name check_branch
    takes."""
    import re
    pattern = BRANCH_PATTERN_DEFAULT if pattern is None else pattern
    fields = re.findall(r"\{([^{}]*)\}", pattern) if isinstance(pattern, str) else []
    if not fields or set(fields) - {"feature", "slug"} or "{" in re.sub(r"\{(?:feature|slug)\}", "", pattern) \
            or "}" in re.sub(r"\{(?:feature|slug)\}", "", pattern):
        raise ValueError(f"branch_pattern {pattern!r} must use {{feature}} or {{slug}} and no other {{…}}")
    slug = re.sub(_FEATURE_PREFIX, "", feature, flags=re.I) or feature
    name = pattern.replace("{feature}", feature).replace("{slug}", slug)
    try:
        return check_branch(name)
    except ValueError as e:
        raise ValueError(f"branch_pattern {pattern!r} gives {e}")


# What the plugin writes into a repo it sets up: a separated workbench's codebase must hold none of it (ADR 0034)
_PLUGIN_OWNED = r"(?:^|/)(?:\.sdlc(?:/|$)|\.claude/rules/sdlc[^/]*$|\.claude/hookify/sdlc-[^/]*$|\.github/workflows/sdlc-[^/]*$)"


def plugin_owned(rel):
    """True for a repo-relative path the plugin owns (`.sdlc/…`, `.claude/rules/sdlc*`, `.claude/hookify/sdlc-*`,
    `.github/workflows/sdlc-*`) at any depth (a package's own), compared case-insensitively (macOS and Windows)."""
    import re
    return bool(re.search(_PLUGIN_OWNED, str(rel).replace("\\", "/").lstrip("/"), re.I))


def plugin_files(folder):
    """The plugin-owned paths present in `folder` (a separated codebase) at any depth, by plugin_owned, the rule ship
    refuses them by: its top-level ones on disk, and every file git tracks or would add (not gitignored). Each
    `.sdlc/` folder is one entry (`apps/web/.sdlc/`)."""
    import os
    import re
    import gitq
    found = set([".sdlc/"] if os.path.lexists(os.path.join(folder, ".sdlc")) else [])
    for sub in (".claude/rules", ".claude/hookify", ".github/workflows"):
        try:
            names = os.listdir(os.path.join(folder, sub))
        except OSError:
            continue
        found |= {f"{sub}/{n}" for n in names if plugin_owned(f"{sub}/{n}")}
    code, out = 1, ""
    if os.path.exists(os.path.join(folder, ".git")):  # its own repo, never the workbench's around it
        code, out, _ = gitq.run(folder, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    for rel in (out.split("\0") if code == 0 else []):
        if rel and plugin_owned(rel):
            m = re.search(r"(?:^|/)\.sdlc(?:/|$)", rel, re.I)
            found.add(rel[:m.end()].rstrip("/") + "/" if m else rel)
    return sorted(found)


REPOS_HEADING = "Repos"


def repo_line(name, branch=None, base=None, read=None):
    """One `## Repos` line of a workbench feature's state file: a writable repo's branch and base, or the commit of
    a read-only repo it read."""
    return f"{name}: branch {branch} base {base}" if branch else f"{name}: read {read}"


def feature_repos(state_text):
    """{name: {"branch", "base"} | {"read"}} from a state file's `## Repos` section; a line that doesn't parse, or
    names something that isn't a plain folder name or branch name, is skipped (the file is committed: never a path or
    a shell word from it)."""
    import re
    line_re = re.compile(r"^-\s+([^:\s]+):\s+(?:branch\s+(\S+)\s+base\s+([0-9a-f]{7,40})|read\s+([0-9a-f]{7,40}))\s*$")
    out = {}
    for line in _section_lines(state_text, REPOS_HEADING):
        m = line_re.match(line)
        if not m:
            continue
        try:
            name = check_name(m.group(1))
            if m.group(2):
                check_branch(m.group(2))
        except ValueError:
            continue
        out[name] = {"branch": m.group(2), "base": m.group(3)} if m.group(2) else {"read": m.group(4)}
    return out


def _section_lines(state_text, heading):
    inside = False
    for line in str(state_text or "").replace("\r\n", "\n").split("\n"):
        if line.startswith("## "):
            inside = line[3:].strip() == heading
        elif inside:
            yield line


def branched_repos(root, state_text):
    """([(name, record)], [(name, why)]): the `## Repos` branch lines sdlc may act on (stage, commit, run commands),
    and those it must not: a repo the manifest doesn't list as `write: true` (another team's, or flipped since it was
    branched), one that isn't a cloned git repo (git would fall back to the workbench) or one that links outside.
    A manifest it can't read: ValueError (callers refuse, never guess)."""
    import os
    writable = {r["name"] for r in manifest(root) if r["write"]}
    kept, dropped = [], []
    for name, rec in feature_repos(state_text).items():
        if not rec.get("branch"):
            continue
        if name not in writable:
            dropped.append((name, f"{name} isn't a writable repo in {WORKBENCH_FILE} (write: true)"))
            continue
        try:
            path = repo_dir(root, name)
        except ValueError as e:
            dropped.append((name, str(e)))
            continue
        if not os.path.exists(os.path.join(path, ".git")):
            dropped.append((name, f"{name}/ isn't a cloned git repo"))
            continue
        kept.append((name, rec))
    return kept, dropped


def listed_names(root):
    """Every repo name workbench.json lists (read entry by entry), or None when it can't be read as JSON with a
    `repos` list. For the watch, which must see a writable repo's entry go too."""
    repos, _ = _repos_list(root)
    if repos is None:
        return None
    return {r["name"] for r in repos if isinstance(r, dict) and isinstance(r.get("name"), str)}


def read_only_names(root):
    """{name: owner} of every repo the manifest lists that isn't exactly `write: true`, read entry by entry so one
    malformed entry never unguards the others (the guard fails closed); None only when the file can't be read as
    JSON with a `repos` list."""
    repos, _ = _repos_list(root)
    if repos is None:
        return None
    out = {}
    for entry in repos:
        if not isinstance(entry, dict) or entry.get("write") is True:
            continue
        try:
            name = check_name(entry.get("name"))
        except ValueError:
            continue
        if name.lower() in RESERVED:  # the workbench's own folder: never another team's repo
            continue
        owner = entry.get("owner")
        out[name] = owner if isinstance(owner, str) and owner.strip() else None
    return out


def workbench_root(start, guarded=False):
    """The nearest folder at or above `start` that is a workbench (with `guarded`, guarded_workbench), else None
    (hosts without CLAUDE_PROJECT_DIR)."""
    import os
    here = os.path.abspath(start or ".")
    while True:
        if (guarded_workbench if guarded else is_workbench)(here):
            return here
        up = os.path.dirname(here)
        if up == here:
            return None
        here = up


PRS_HEADING = "PRs"


def check_pr_url(url):
    """A PR's URL (`https://<host>/<owner>/<repo>/pull/<n>`) or bare number, else ValueError: it reaches gh as an
    argument, so never anything that reads as an option."""
    import re
    if not isinstance(url, str) or not re.fullmatch(r"https://[^\s/]+/\S*/pull/\d+/?|\d+", url):
        raise ValueError(f"{url!r} is not a PR URL (https://<host>/<owner>/<repo>/pull/<n>) or number")
    return url


def pr_name(name):
    """A `## PRs` name: a plain folder name, or the workbench itself (WORKBENCH_SCOPE); else ValueError."""
    return name if name == WORKBENCH_SCOPE else check_name(name)


def feature_prs(state_text):
    """{name: url} from a workbench feature's `## PRs` section (`- <name>: <url>`); bad lines skipped."""
    import re
    out = {}
    for line in _section_lines(state_text, PRS_HEADING):
        m = re.match(r"^-\s+(\S+):\s+(\S+)\s*$", line)
        if m:
            try:
                out[pr_name(m.group(1))] = check_pr_url(m.group(2))
            except ValueError:
                continue
    return out


def merge_order(root, names):
    """`names` (WORKBENCH_SCOPE and repo names) in merge order: the workbench (its contract), then each provider,
    then each consumer, then the rest; manifest order within each group. Also {name: rank} for warnings."""
    try:
        repos = {r["name"]: r for r in manifest(root)}
    except ValueError:
        repos = {}
    def group(name):
        if name == WORKBENCH_SCOPE:
            return 0
        contract = (repos.get(name) or {}).get("contract") or {}
        return 1 if "provides" in contract else 2 if "consumes" in contract else 3
    listed = list(repos)
    return sorted(names, key=lambda n: (group(n), listed.index(n) if n in listed else len(listed), n))


def must_follow(root, before, after):
    """True when `after` must merge after `before`: the workbench before any app with a contract, a provider before
    a consumer of the same version."""
    try:
        repos = {r["name"]: r for r in manifest(root)}
    except ValueError:
        return False
    late = (repos.get(after) or {}).get("contract") or {}
    if before == WORKBENCH_SCOPE:
        return bool(late)
    early = (repos.get(before) or {}).get("contract") or {}
    return bool(early.get("provides")) and early.get("provides") == late.get("consumes")


def command_sets(root):
    """Every commands object the project at root runs: its own `commands`, each package's, and in a workbench each
    writable app repo's (from the app's own config). Unreadable config: what can be read ([] at worst)."""
    import os
    try:
        config = read_repo_json(root, ".sdlc/config.json")
    except (OSError, ValueError):
        config = {}
    config = config if isinstance(config, dict) else {}
    sets = [config.get("commands")] + [p.get("commands") for p in config.get("packages") or [] if isinstance(p, dict)]
    if is_workbench(root):
        try:
            sets += [scope["commands"] for scope in workbench_scopes(root) if scope["repo"]]
        except ValueError:
            pass
    return [s for s in sets if isinstance(s, dict)]


def root_commands(config):
    """The root `commands` beside `packages` (workspace-wide), else {}: without packages they are the root scope's."""
    cfg = _dict(config)
    return _dict(cfg.get("commands")) if packages(cfg) else {}
