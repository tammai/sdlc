"""Run tests of a repo checkout with the suite's own isolation; write {test id: pass|fail|error|skip}.
usage: runids.py <repo> <out.json> (--modules m1 m2 ... | --ids-file f)"""
import json, os, sys, tempfile, unittest
repo, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
mode, rest = sys.argv[3], sys.argv[4:]
base = tempfile.mkdtemp(prefix="bench-")
tmp = os.path.join(base, "tmp"); os.makedirs(tmp)
for k in ("TMP", "TEMP", "TMPDIR"):
    os.environ[k] = tmp
tempfile.tempdir = None
os.environ["CLAUDE_PLUGIN_DATA"] = os.path.join(base, "plugin-data")
os.environ["SECURITY_WARNINGS_STATE_DIR"] = os.path.join(base, "security")
tests = os.path.join(repo, "tests")
os.chdir(tests); sys.path.insert(0, tests)
names = rest if mode == "--modules" else json.load(open(rest[0]))
res = {}
class R(unittest.TestResult):
    def addSuccess(self, t): res[t.id()] = "pass"
    def addFailure(self, t, e): res[t.id()] = "fail"
    def addError(self, t, e): res[t.id()] = "error"
    def addSkip(self, t, r): res[t.id()] = "skip"
    def addSubTest(self, t, sub, e):
        if e is not None: res[t.id()] = "fail"
for n in names:
    try:
        suite = unittest.defaultTestLoader.loadTestsFromName(n)
    except Exception as e:
        res[n] = "error"; continue
    suite.run(R())
    if n not in res and mode != "--modules" and not any(k == n for k in res):
        res.setdefault(n, "error")
# a subtest failure may be overwritten by addSuccess order; unittest calls addSubTest before addSuccess only on failure paths
json.dump(res, open(out, "w"), indent=0)
print(len(res), "tests:", {s: sum(1 for v in res.values() if v == s) for s in set(res.values())})
