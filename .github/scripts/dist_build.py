"""Build the `dist` branch's tree: only the files sdlc, sdlc-extras and sdlc-stepper need to run.

  python3 .github/scripts/dist_build.py check [--source <dir>]
  python3 .github/scripts/dist_build.py build <out> [--source <dir>]

`.github/dist-allowlist.txt` says what goes in; the records, docs, tests and other agents' manifests stay out, and
marketplace.json still lists all three plugins. `--source` is the tree to take the files from (default: this
checkout), so the workflow can build a tag's tree with main's allowlist. `check` fails when a kept file names a
dropped one through `${CLAUDE_PLUGIN_ROOT}/<path>`, or when an allowlist entry matches nothing; `build` refuses
while `check` fails, then writes the kept files to <out>.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ALLOWLIST = os.path.join(REPO_ROOT, ".github", "dist-allowlist.txt")
REF = re.compile(r"\$\{?CLAUDE_PLUGIN_ROOT\}?/([A-Za-z0-9_.\-/]+)")


def read_allowlist(path=ALLOWLIST):
    """(keep, drop): the entries, each a file or a folder ending in `/`."""
    keep, drop = [], []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.split("#", 1)[0].strip()
            if not line:
                continue
            (drop if line.startswith("!") else keep).append(line.lstrip("!"))
    return keep, drop


def matches(path, entry):
    return path.startswith(entry) if entry.endswith("/") else path == entry


def source_files(source):
    """Every file in the source tree: git's tracked files in a checkout, else every file under it."""
    if os.path.isdir(os.path.join(source, ".git")):
        out = subprocess.run(["git", "-C", source, "ls-files", "-z"], capture_output=True, check=True).stdout
        return sorted(p for p in out.decode("utf-8").split("\0") if p)
    files = []
    for dirpath, dirnames, names in os.walk(source):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for n in names:
            files.append(os.path.relpath(os.path.join(dirpath, n), source).replace(os.sep, "/"))
    return sorted(files)


def kept(files, keep, drop):
    return [p for p in files if any(matches(p, e) for e in keep) and not any(matches(p, e) for e in drop)]


def folders(files):
    return {p[:i + 1] for p in files for i, c in enumerate(p) if c == "/"}


def problems(source, files, keep_files, keep):
    """Dropped files or folders that a kept file names, and allowlist entries that match nothing."""
    all_set, kept_set = set(files), set(keep_files)
    all_dirs, kept_dirs = folders(files), folders(keep_files)
    found = []
    for rel in keep_files:
        try:
            with open(os.path.join(source, rel), encoding="utf-8") as f:
                text = f.read()
        except (UnicodeDecodeError, OSError):
            continue  # a picture or other binary file names no path
        for n, line in enumerate(text.splitlines(), 1):
            for m in REF.finditer(line):
                target = m.group(1).rstrip(".")
                as_dir = target if target.endswith("/") else target + "/"
                if target in all_set and target not in kept_set:
                    found.append(f"{rel}:{n}: names {target}, which the allowlist leaves out")
                elif target not in all_set and as_dir in all_dirs and as_dir not in kept_dirs:
                    found.append(f"{rel}:{n}: names the folder {as_dir}, which the allowlist leaves out")
    for entry in keep:
        if not any(matches(p, entry) for p in files):
            found.append(f"allowlist entry {entry} matches no file")
    return found


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "build"):
        p = sub.add_parser(name)
        if name == "build":
            p.add_argument("out")
        p.add_argument("--source", default=REPO_ROOT)
    args = ap.parse_args(argv)
    source = os.path.abspath(args.source)
    keep, drop = read_allowlist()
    files = source_files(source)
    keep_files = kept(files, keep, drop)
    found = problems(source, files, keep_files, keep)
    for line in found:
        print(line)
    if found:
        print(f"dist: {len(found)} problem(s)" + (", nothing built" if args.cmd == "build" else ""))
        return 1
    if args.cmd == "check":
        print(f"dist: ok, {len(keep_files)} of {len(files)} files kept")
        return 0
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    for rel in keep_files:
        dest = os.path.join(out, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copy2(os.path.join(source, rel), dest)
    print(f"dist: built {len(keep_files)} of {len(files)} files in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
