import sys,os,subprocess,tempfile,json
R=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),"../../../..")); sys.path[:0]=[R+"/hooks",R+"/scripts"]
import prove_budget as pb, verify_freshness as vf, backlog as bl, diff_stats as ds
def show(k,real,d): print(("REAL " if real else "no   "),k,"|",d)
c='echo "\\"" ; sleep 900 ; echo "\\""'; b=pb.bounded(c); show("prove_budget quotes",b is not None and "timeout" not in b,repr(b))
src=open(R+"/hooks/verify_freshness.py",encoding="utf-8").read(); show("exit_is_the_tests with []","for t in tests)" in src and vf.exit_is_the_tests("make check; pytest",[]),"the caller passes [] beside a configured command")
import re
pat=[re.compile(r"npm test")]
try: show("newline separator",vf.exit_is_the_tests("npm test\necho done",vf.exit_is_the_tests.__defaults__ or []),"exit counted as the tests'")
except Exception as e: print("?    newline",repr(e))
r=vf.verify_runs(f'python3 "{R}/scripts/verify.py" --json',R,R,"x"); show("--json refused",not r[0],r)
def g(d,*a): return subprocess.run(["git","-c","user.name=a","-c","user.email=a@example.invalid",*a],cwd=d,capture_output=True,text=True).stdout.strip()
d=os.path.realpath(tempfile.mkdtemp()); g(d,"init","-q","-b","main"); os.makedirs(d+"/app/pkg"); open(d+"/app/pkg/a.py","w").write("x=1\n"); open(d+"/requirements.txt","w").write("flask==1.0\n"); open(d+"/go.mod","w").write("module x\n\ngo 1.22\n"); g(d,"add","-A"); g(d,"commit","-qm","x"); base=g(d,"rev-parse","HEAD")
open(d+"/app/pkg/new.py","w").write("y=1\n"); open(d+"/app/pkg/b\u00e9.py","w").write("z=1\n"); s=vf.changed_since(d+"/app",base); show("untracked in a subfolder root",s is not None and "pkg/new.py" not in s,s)
s=vf.changed_since(d,base); show("non-ASCII names","app/pkg/b\u00e9.py" not in s,s)
t="| ID | Deps | Status |\n|---|---|---|\n\n## Notes\n\n| X | Y | Z |\n|---|---|---|\n| B9 | B1 | done |\n"; r=bl.slices(t); show("empty backlog table reads the next",bool(r),r)
open(d+"/u.js","w").write("export const data$ = 1;\n"); open(d+"/v.js","w").write("import {data$} from './u.js'; use(data$, 2);\n"); h=ds.grep_words(d,["data$"]); show("$ in a JS name",not any("v.js" in x for x in h["data$"]),h)
open(d+"/f\u00e9.js","w").write("export const zed = 1;\n"); h=ds.grep_words(d,["zed"]); show("C-quoted grep path",any(x.startswith('"') for x in h["zed"]),h)
open(d+"/requirements.txt","w").write("flask==2.0\n"); open(d+"/go.mod","w").write("module x\n\ngo 1.22\n\ntoolchain go1.22.3\nreplace a/b => ../b\n"); r=ds.new_dependencies(d,base,["requirements.txt","go.mod"]); show("version bump / go directives as new deps",bool(r),[x["name"] for x in r])
k=ds.Classifier(".py") if hasattr(ds,"Classifier") else None
if k is None:
    for n,v in vars(ds).items():
        if isinstance(v,type) and hasattr(v,"is_comment"):
            try: k=v(".py")
            except Exception: k=v("a.py")
if k: r=[k.is_comment(x) for x in ('x = """','text','"""','y = 1','z = 2')]; show("string opened mid-line",r[3] is True,r)
open(d+"/plan.md","wb").write(b"\xff\xfe bad"); p=subprocess.run([sys.executable,R+"/scripts/diff_stats.py","--root",d,"--plan",d+"/plan.md"],capture_output=True,text=True); show("non-UTF-8 plan crashes","UnicodeDecodeError" in p.stderr,p.stderr[-80:])
