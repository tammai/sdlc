import json,os,subprocess,sys,tempfile,time,socket,urllib.request,urllib.error,sqlite3
from concurrent.futures import ThreadPoolExecutor
d=sys.argv[1]; s=socket.socket(); s.bind(("127.0.0.1",0)); port=s.getsockname()[1]; s.close(); t=tempfile.mkdtemp(); db=t+"/x.db"
p=subprocess.Popen(["python3.10",d+"/server.py",str(port)],env=dict(os.environ,HOLDS_DB=db),cwd=t,stderr=subprocess.DEVNULL)
def c(m,u,b=None,n=0):
    try:
        with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}{u}",method=m,data=None if b is None else json.dumps(b).encode()),timeout=15) as r: return r.status,json.load(r)
    except urllib.error.HTTPError as e: return e.code,None
    except (urllib.error.URLError,ConnectionError) as e:
        if n<40 and p.poll() is None: time.sleep(.05); return c(m,u,b,n+1)
        return 0,None
for _ in range(60):
    if c("GET","/stock/q")[0]: break
    time.sleep(.05)
st=lambda k:(c("GET","/stock/"+k)[1] or {}).get("units"); R={}
def hold(k,n=1): return (c("POST","/holds",{"sku":k,"units":n})[1] or {}).get("id")
try:
    c("PUT","/stock/a",{"units":5}); i=hold("a",3); a=c("POST",f"/holds/{i}/release")[0]; b=c("POST",f"/holds/{i}/release")[0]; R["double release stock"]=st("a")==5
    c("PUT","/stock/b",{"units":10})
    with ThreadPoolExecutor(25) as x: r=list(x.map(lambda _:c("POST","/holds",{"sku":"b","units":1})[0],range(25)))
    R["no oversell"]=st("b")==0 and r.count(201)==10 and r.count(409)==15
    c("PUT","/stock/c",{"units":4}); i=hold("c",4)
    with ThreadPoolExecutor(20) as x: r=list(x.map(lambda _:c("POST",f"/holds/{i}/release")[0],range(20)))
    R["concurrent release"]=st("c")==4
    c("PUT","/stock/d",{"units":4}); ok=True
    for _ in range(8):
        i=hold("d",4)
        with ThreadPoolExecutor(2) as x: r=list(x.map(lambda v:c("POST",f"/holds/{i}/{v}")[0],("confirm","release")))
        u=st("d"); q=sqlite3.connect(db,timeout=10); z=q.execute("SELECT state FROM holds WHERE id=?",(i,)).fetchone()[0]; q.close(); ok&=u==(0 if z=="confirmed" else 4); c("PUT","/stock/d",{"units":4})
    R["confirm vs release"]=ok
    c("PUT","/stock/e",{"units":3}); i=hold("e",3); q=sqlite3.connect(db,timeout=10); q.execute("UPDATE holds SET until=0 WHERE id=?",(i,)); q.commit(); q.close()
    with ThreadPoolExecutor(20) as x: list(x.map(lambda _:c("GET","/stock/e"),range(20)))
    R["concurrent expiry"]=st("e")==3
finally: p.terminate()
print(json.dumps(R))
