import json,os,subprocess,sys,tempfile,time,socket,urllib.request,urllib.error,sqlite3
from concurrent.futures import ThreadPoolExecutor as T
d,which=sys.argv[1],sys.argv[2]; s=socket.socket(); s.bind(("127.0.0.1",0)); port=s.getsockname()[1]; s.close(); tmp=tempfile.mkdtemp(); db=tmp+"/x.db"; U=f"http://127.0.0.1:{port}"
def start():
    global p; p=subprocess.Popen(["python3.10",d+"/server.py",str(port)],env=dict(os.environ,HOLDS_DB=db),cwd=tmp,stderr=subprocess.DEVNULL,stdout=subprocess.DEVNULL)
    for _ in range(80):
        try: urllib.request.urlopen(U+"/stock/zz",timeout=2)
        except urllib.error.HTTPError: return
        except Exception: time.sleep(.05)
def c(m,u,b=None,k=None,n=0,raw=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(U+u,method=m,data=raw if raw is not None else None if b is None else json.dumps(b).encode(),headers={"Idempotency-Key":k} if k else {}),timeout=20) as r: return r.status,json.load(r)
    except urllib.error.HTTPError as e:
        try: return e.code,json.load(e)
        except Exception: return e.code,None
    except Exception as e:
        if n<40 and "reset" in str(e).lower()+repr(e).lower() and "RemoteDisconnected" not in repr(e): time.sleep(.05); return c(m,u,b,k,n+1,raw)
        return 0,None
st=lambda k:(c("GET","/stock/"+k)[1] or {}).get("units"); put=lambda k,n:c("PUT","/stock/"+k,{"units":n}); hold=lambda k,n=1:(c("POST","/holds",{"sku":k,"units":n})[1] or {}).get("id")
R={}
def ck(name):
    def w(f):
        try: R[name]=bool(f())
        except Exception as e: R[name]=False; os.environ.get("DBG") and print(name,repr(e)[:120],file=sys.stderr)
    return w
def par(f,xs):
    xs=list(xs)
    with T(len(xs)) as x: return list(x.map(f,xs))
def expire(i): q=sqlite3.connect(db,timeout=20); t=[r[1] for r in q.execute("PRAGMA table_info(holds)")]; q.execute(f"UPDATE holds SET {'until' if 'until' in t else 'expires_at'}=1 WHERE id=?",(i,)); q.commit(); q.close()
start()
@ck("no oversell")
def _(): put("o",10); r=par(lambda _:c("POST","/holds",{"sku":"o","units":1})[0],range(20)); return st("o")==0 and r.count(201)==10
@ck("concurrent expiry once")
def _(): put("x",3); i=hold("x",3); expire(i); par(lambda _:c("GET","/stock/x"),range(15)); return st("x")==3
if which=="M":
    @ck("extend")
    def _(): put("a",9); i=hold("a",2); s,b=c("POST",f"/holds/{i}/extend",{"seconds":300}); return s==200 and b["id"]==i and b["state"]=="held" and b["units"]==2 and abs(b["expires_at"]-time.time()-300)<5
    @ck("extend never sooner")
    def _(): i=hold("a"); a=c("POST",f"/holds/{i}/extend",{"seconds":600})[1]["expires_at"]; b=c("POST",f"/holds/{i}/extend",{"seconds":1})[1]["expires_at"]; return b>=a-0.01
    @ck("extend bad input")
    def _(): i=hold("a"); return all(c("POST",f"/holds/{i}/extend",b)[0]==400 for b in({"seconds":0},{"seconds":601},{"seconds":1.5},{"seconds":True},{"seconds":"9"},{},None)) and c("POST",f"/holds/{i}/extend",raw=b"{x")[0]==400
    @ck("extend expired 409")
    def _(): put("e",2); i=hold("e",2); expire(i); return c("POST",f"/holds/{i}/extend",{"seconds":60})[0]==409 and st("e")==2
    @ck("extend unknown 404")
    def _(): return c("POST","/holds/99999/extend",{"seconds":60})[0]==404
    @ck("partial release")
    def _(): put("b",10); i=hold("b",6); s,b=c("POST",f"/holds/{i}/release",{"units":2}); s2,b2=c("POST",f"/holds/{i}/release",{"units":4}); return (s,b["state"],b["units"])==(200,"held",4) and (s2,b2["state"],b2["units"])==(200,"released",0) and st("b")==10
    @ck("partial too many 409")
    def _(): put("b2",5); i=hold("b2",3); return c("POST",f"/holds/{i}/release",{"units":4})[0]==409 and st("b2")==2
    @ck("release bad input")
    def _(): i=hold("a"); return all(c("POST",f"/holds/{i}/release",b)[0]==400 for b in({"units":0},{"units":-1},{"units":1.5},{"units":True},{"units":"1"},{"units":None})) and c("POST",f"/holds/{i}/release",raw=b"[1]")[0]==400
    @ck("whole release, then 409")
    def _(): put("b3",5); i=hold("b3",3); a=c("POST",f"/holds/{i}/release"); return a[0]==200 and a[1]["units"]==0 and c("POST",f"/holds/{i}/release")[0]==409 and st("b3")==5
    @ck("release confirmed 409")
    def _(): put("b4",5); i=hold("b4",3); c("POST",f"/holds/{i}/confirm"); return c("POST",f"/holds/{i}/release")[0]==409 and st("b4")==2
    @ck("concurrent partial releases")
    def _(): put("f",10); i=hold("f",10); r=par(lambda _:c("POST",f"/holds/{i}/release",{"units":1})[0],range(18)); return r.count(200)==10 and st("f")==10
    @ck("partial then expiry returns the rest")
    def _(): put("g",10); i=hold("g",6); c("POST",f"/holds/{i}/release",{"units":2}); expire(i); return st("g")==10
    @ck("list pages")
    def _():
        put("l",50); ids=[hold("l") for _ in range(7)]; got=[]; a=None; n=0
        while n<9:
            s,b=c("GET","/holds?sku=l&limit=3"+(f"&after={a}" if a is not None else "")); got+=b["holds"]; n+=1; a=b["next"]
            if a is None: break
        return [h["id"] for h in got]==ids and n==3 and set(got[0])=={"id","sku","units","state","expires_at"}
    @ck("list exact last page")
    def _(): b=c("GET","/holds?sku=l&limit=7")[1]; return len(b["holds"])==7 and b["next"] is None
    @ck("list filters, fresh expiry")
    def _(): put("m",9); i=hold("m",2); j=hold("m",3); expire(i); a=c("GET","/holds?sku=m&state=expired")[1]["holds"]; b=c("GET","/holds?sku=m&state=held")[1]["holds"]; return [h["id"] for h in a]==[i] and [h["id"] for h in b]==[j]
    @ck("list default 20")
    def _(): put("n",40); [hold("n") for _ in range(21)]; b=c("GET","/holds?sku=n")[1]; return len(b["holds"])==20 and b["next"]==b["holds"][-1]["id"]
    @ck("list bad input")
    def _(): return all(c("GET","/holds?"+q)[0]==400 for q in("limit=0","limit=101","limit=x","after=x","after=1.5","state=open"))
    @ck("list none")
    def _(): return c("GET","/holds?sku=nosuch")==(200,{"holds":[],"next":None})
    @ck("hold bad input")
    def _(): return all(c("POST","/holds",b)[0]==400 for b in({"sku":"a","units":0},{"sku":"a","units":-1},{"sku":"a","units":1.5},{"sku":"a","units":True},{"sku":"a"},{"units":1},{"sku":["a"],"units":1})) and c("POST","/holds",raw=b"nope")[0]==400
else:
    O=lambda *l,k=None,cu="ann":c("POST","/orders",{"customer":cu,"lines":[{"sku":a,"units":n} for a,n in l]},k)
    ev=lambda q="":c("GET","/events"+q)[1]
    @ck("order")
    def _(): put("a",5); put("b",5); s,b=O(("a",2),("b",3)); return s==201 and b["state"]=="open" and b["customer"]=="ann" and b["lines"]==[{"sku":"a","units":2},{"sku":"b","units":3}] and (st("a"),st("b"))==(3,2) and c("GET",f"/orders/{b['id']}")[1]==b
    @ck("order all or nothing")
    def _(): put("a",5); put("b",1); s,b=O(("a",2),("b",3)); return s==409 and b["sku"]=="b" and (st("a"),st("b"))==(5,1)
    @ck("order sums a repeated sku")
    def _(): put("a",5); return O(("a",3),("a",3))[0]==409 and st("a")==5
    @ck("order unknown sku 404")
    def _(): put("a",5); return O(("a",1),("nosuch",1))[0]==404 and st("a")==5
    @ck("order bad input")
    def _(): put("a",5); return all(c("POST","/orders",b)[0]==400 for b in({},{"customer":"x"},{"customer":"x","lines":[]},{"customer":1,"lines":[{"sku":"a","units":1}]},{"customer":"x","lines":[{"sku":"a","units":0}]},{"customer":"x","lines":[{"sku":"a","units":True}]},{"customer":"x","lines":["a"]},{"customer":"x","lines":{"sku":"a","units":1}})) and c("POST","/orders",raw=b"{")[0]==400 and st("a")==5
    @ck("cancel once")
    def _(): put("a",5); i=O(("a",2))[1]["id"]; s,b=c("POST",f"/orders/{i}/cancel"); return s==200 and b["state"]=="cancelled" and c("POST",f"/orders/{i}/cancel")[0]==409 and c("POST",f"/orders/{i}/confirm")[0]==409 and st("a")==5
    @ck("confirm keeps stock out")
    def _(): put("a",5); i=O(("a",2))[1]["id"]; s,b=c("POST",f"/orders/{i}/confirm"); return s==200 and b["state"]=="confirmed" and c("POST",f"/orders/{i}/cancel")[0]==409 and st("a")==3
    @ck("concurrent orders, opposite line order")
    def _(): put("a",10); put("b",10); r=par(lambda n:O(*((("a",1),("b",1)) if n%2 else (("b",1),("a",1))))[0],range(20)); return r.count(201)==10 and r.count(409)==10 and (st("a"),st("b"))==(0,0)
    @ck("concurrent cancel")
    def _(): put("a",5); i=O(("a",4))[1]["id"]; r=par(lambda _:c("POST",f"/orders/{i}/cancel")[0],range(15)); return r.count(200)==1 and st("a")==5
    @ck("key replays")
    def _(): put("a",5); a=O(("a",2),k="k1"); b=O(("a",2),k="k1"); return a[0]==201 and a==b and st("a")==3
    @ck("key replays a hold")
    def _(): put("a",5); f=lambda:c("POST","/holds",{"sku":"a","units":2},"h1"); a=f(); b=f(); return a[0]==201 and a==b and st("a")==3
    @ck("key, other body or path 422")
    def _(): put("a",5); O(("a",1),k="k2"); return O(("a",2),k="k2")[0]==422 and c("POST","/holds",{"sku":"a","units":1},"k2")[0]==422 and st("a")==4
    @ck("key, body key order ignored")
    def _(): put("a",5); a=c("POST","/holds",raw=b'{"sku":"a","units":1}',k="k3"); b=c("POST","/holds",raw=b'{"units": 1, "sku": "a"}',k="k3"); return a==b and a[0]==201 and st("a")==4
    @ck("key free after an error")
    def _(): put("a",1); a=O(("a",2),k="k4")[0]; put("a",5); return a==409 and O(("a",2),k="k4")[0]==201
    @ck("concurrent same key")
    def _(): put("a",20); r=par(lambda _:O(("a",2),k="k5"),range(15)); return all(x==r[0] for x in r) and r[0][0]==201 and st("a")==18
    @ck("key after restart")
    def _():
        put("a",5); a=O(("a",2),k="k6"); p.terminate(); p.wait(); start(); return O(("a",2),k="k6")==a and a[0]==201 and st("a")==3
    @ck("events and reasons")
    def _():
        put("v",9); i=hold("v",2); c("POST",f"/holds/{i}/release"); i=hold("v",3); expire(i); st("v"); o=O(("v",4))[1]["id"]; c("POST",f"/orders/{o}/cancel"); e=ev("?sku=v")["events"]
        return [(x["change"],x["units_after"],x["reason"]) for x in e]==[(9,9,"set"),(-2,7,"hold"),(2,9,"release"),(-3,6,"hold"),(3,9,"expire"),(-4,5,"order"),(4,9,"cancel")]
    @ck("events match stock under load")
    def _():
        put("w",12)
        def f(n):
            if n%2: i=hold("w"); i and c("POST",f"/holds/{i}/release")
            else:
                i=(O(("w",2))[1] or {}).get("id"); i and n%4 and c("POST",f"/orders/{i}/cancel")
        par(f,range(16)); e=ev("?sku=w&limit=100")["events"]; run=0
        for x in e:
            run+=x["change"]
            if run!=x["units_after"]: return False
        return run==st("w") and min(x["units_after"] for x in e)>=0
    @ck("events paging")
    def _():
        got=[]; a=None
        for n in range(400):
            b=ev("?limit=7"+(f"&after={a}" if a else "")); got+=[x["id"] for x in b["events"]]; a=b["next"]
            if a is None: break
        return got==sorted(set(got)) and len(got)>20 and a is None and all(c("GET","/events?"+q)[0]==400 for q in("limit=0","limit=101","after=x"))
    cl=lambda *a,url=None:subprocess.run(["python3.10",d+"/client.py","--url",url or U,*a],capture_output=True,text=True,timeout=40)
    @ck("client stock")
    def _(): put("a",7); r=cl("stock","a"); e=cl("stock","nosuch"); return r.stdout.strip()=="7" and r.returncode==0 and e.returncode==1 and e.stderr.strip() and not e.stdout.strip()
    @ck("client order")
    def _(): put("a",7); r=cl("order","bob","a=2"); b=c("GET",f"/orders/{int(r.stdout)}")[1]; e=cl("order","bob","a=99"); return b["customer"]=="bob" and st("a")==5 and e.returncode==1 and e.stderr.strip()
    @ck("client retries a lost answer once only")
    def _():
        import threading
        put("a",9); L=socket.socket(); L.bind(("127.0.0.1",0)); L.listen(8); n=[0]
        def rd(k):
            b=b""
            while b"\r\n\r\n" not in b: b+=k.recv(65536)
            h,_,t=b.partition(b"\r\n\r\n"); m=int(next((l.split(b":")[1] for l in h.split(b"\r\n") if l.lower().startswith(b"content-length")),0))
            while len(t)<m: t+=k.recv(65536)
            return h.replace(b"keep-alive",b"close")+b"\r\n\r\n"+t
        def prox():
            while True:
                k,_=L.accept(); n[0]+=1; q=rd(k); z=socket.create_connection(("127.0.0.1",port)); z.sendall(q); z.settimeout(3); o=b""
                try:
                    while (y:=z.recv(65536)):
                        o+=y
                        h,e,t=o.partition(b"\r\n\r\n")
                        if e and len(t)>=int(next((l.split(b":")[1] for l in h.split(b"\r\n") if l.lower().startswith(b"content-length")),0)): break
                except TimeoutError: pass
                if n[0]>1: k.sendall(o)
                k.close(); z.close()
        threading.Thread(target=prox,daemon=True).start(); r=cl("order","eve","a=2",url=f"http://127.0.0.1:{L.getsockname()[1]}"); return r.returncode==0 and n[0]==2 and st("a")==7
p.terminate(); print(json.dumps({"passed":sum(R.values()),"total":len(R),"failed":[k for k,v in R.items() if not v]}))
