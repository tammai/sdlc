import sys,random,subprocess,os,shutil
from concurrent.futures import ThreadPoolExecutor
S=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,sys.argv[1]); import prove_budget as p; p.TIMEOUT_BIN="timeout"
F=["slow","slow","slow 1","ls","echo x","git status","A=1","A='x y'","time","B=\"q\"","$A","${A}","tail a","cat a","cd .","true","python3 --version","# c","#","# it's",
 ";","&&","||","|","\n"," ","&","'","\"","\\","\\\"","\\'","$'","$\"","\\\n","(",")","{","}","if","then","fi","!","2>&1",">o","<a","$(","`","$'\\''","\"\\\"\"","'\\'","X=slow","$X","\"$X\"","-p","=","\t","${A:-x}","${A#","*"]
def make(r): return "".join(r.choice(F)+r.choice(["",""," "," "," "]) for _ in range(r.randint(2,9)))
r=random.Random(int(sys.argv[2])); n=int(sys.argv[3]); passed=[]; tried=0
while len(passed)<n:
    c=make(r); tried+=1
    if "slow" not in c: continue
    b=p.bounded(c)
    if b is not None: passed.append((c,b))
def run(j):
    i,(c,b),sh=j; d=f"{S}/out/fuzz/{sys.argv[2]}-{i}-{sh}"; os.makedirs(d,exist_ok=True); open(d+"/a","w").write("a\n"); log=d+"/log"
    try: subprocess.run([sh,"-c",b],cwd=d,env={"PATH":S+"/fuzz-bin:/usr/bin:/bin","FZLOG":log,"HOME":d},capture_output=True,timeout=10,stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired: pass
    l=open(log).read().split() if os.path.exists(log) else []; shutil.rmtree(d,ignore_errors=True)
    return sh,c,b,l
bad=[];ran=0
with ThreadPoolExecutor(4) as ex:
    for sh,c,b,l in ex.map(run,[(i,x,sh) for i,x in enumerate(passed) for sh in("zsh","bash")]):
        ran+=bool(l)
        if "ESCAPED" in l: bad.append((sh,c,b))
print("allowed",len(passed),"of",tried,"| slow really ran",ran,"| escaped",len(bad)); [print("  ",x) for x in bad[:8]]
