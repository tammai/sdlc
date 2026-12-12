"""The feature.json globs (`impl`, `tests`, `request_paths`, `existing_tests.globs`): paths relative to a repo root,
`/`-separated. `**` crosses folders (`src/**/*.ts` holds `src/a.ts` and `src/x/a.ts`), `*` and `?` don't.

Also the two path definitions every module shares (BENCH-07 review r1, M6 and L1), so they can't drift apart:
`is_test` (what a test file is: the metrics' new tests, the impl swap, the judge's renaming) and `not_the_work`
(files that are the workflow's records, not the run's work: outcome, the line counts, the judge's diff)."""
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


TEST_DIRS = {"test", "tests", "__tests__", "spec"}
TEST_NAME = re.compile(r"^test_.+|.+_test\.[^.]+$|.+\.(test|spec)\.[^.]+$")
NOT_THE_WORK_DIRS = (".sdlc", ".claude")  # the workflow's own records, at the repo root
NOT_THE_WORK_NAMES = {"CLAUDE.md", "pnpm-lock.yaml", "package-lock.json", "npm-shrinkwrap.json", "yarn.lock",
                      "bun.lockb", "bun.lock", "Cargo.lock", "poetry.lock", "uv.lock", "Pipfile.lock",
                      "Gemfile.lock", "composer.lock", "go.sum"}


def is_test(path, patterns=None):
    """True for a test file: `test_x.py`, `x_test.go`, `x.test.ts`, `x.spec.ts`, anything under a `test/`, `tests/`,
    `__tests__/` or `spec/` folder, or a path a feature's own `tests` globs (`patterns`) name."""
    path = path.replace(os.sep, "/")
    parts = path.split("/")
    return bool(TEST_NAME.match(parts[-1])) or any(p in TEST_DIRS for p in parts[:-1]) or match(path, patterns)


def not_the_work(path):
    """True for a path that is no part of the run's work: `.sdlc/` and `.claude/` at the root, `CLAUDE.md`, lockfiles."""
    parts = path.replace(os.sep, "/").split("/")
    return (len(parts) > 1 and parts[0] in NOT_THE_WORK_DIRS) or parts[-1] in NOT_THE_WORK_NAMES
