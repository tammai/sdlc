"""The feature.json globs (`impl`, `tests`, `request_paths`, `existing_tests.globs`): paths relative to a repo root,
`/`-separated. `**` crosses folders (`src/**/*.ts` holds `src/a.ts` and `src/x/a.ts`), `*` and `?` don't."""
import os
import re

SKIP_DIRS = (".git", "node_modules")  # never walked: git's own files, and installed packages an `impl` glob may name


def compile_glob(pattern):
    out, i = [], 0
    while i < len(pattern):
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pattern.startswith("**", i):
            out.append(".*")
            i += 2
        elif pattern[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pattern[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pattern[i]))
            i += 1
    return re.compile("".join(out) + r"\Z", re.S)


def match(path, patterns):
    """True when the relative path matches any of the patterns."""
    path = path.replace(os.sep, "/")
    return any(compile_glob(p).match(path) for p in patterns or ())


def files(root, patterns):
    """Every file under root (outside SKIP_DIRS) matching the patterns, as sorted relative `/` paths."""
    found = []
    for dirpath, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for n in names:
            rel = os.path.relpath(os.path.join(dirpath, n), root).replace(os.sep, "/")
            if match(rel, patterns):
                found.append(rel)
    return sorted(found)
