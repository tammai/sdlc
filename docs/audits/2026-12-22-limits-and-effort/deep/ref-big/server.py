import json,os,re,sqlite3,sys,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qsl
DB=os.environ.get("HOLDS_DB","holds.db"); TTL=45
class E(Exception): pass
def isint(v,a=1,b=2**53): return type(v) is int and a<=v<=b
def init():
    c=sqlite3.connect(DB); c.executescript("CREATE TABLE IF NOT EXISTS stock(sku TEXT PRIMARY KEY,units INT);CREATE TABLE IF NOT EXISTS holds(id INTEGER PRIMARY KEY,sku TEXT,units INT,until REAL,state TEXT);CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY,customer TEXT,state TEXT,lines TEXT);CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,sku TEXT,change INT,units_after INT,reason TEXT);CREATE TABLE IF NOT EXISTS keys(k TEXT PRIMARY KEY,req TEXT,code INT,body TEXT);"); c.commit(); c.close()
class H(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def units(self,s):
        r=self.c.execute("SELECT units FROM stock WHERE sku=?",(s,)).fetchone(); return r and r[0]
    def move(self,s,d,why):
        n=self.units(s)+d; self.c.execute("UPDATE stock SET units=? WHERE sku=?",(n,s)); self.c.execute("INSERT INTO events(sku,change,units_after,reason) VALUES(?,?,?,?)",(s,d,n,why))
    def go(self):
        try:
            n=int(self.headers.get("Content-Length") or 0); raw=self.rfile.read(n); self.c=sqlite3.connect(DB,timeout=30,isolation_level=None); self.c.execute("BEGIN IMMEDIATE")
            try:
                for i,s,u in self.c.execute("SELECT id,sku,units FROM holds WHERE state='held' AND until<=?",(time.time(),)).fetchall(): self.c.execute("UPDATE holds SET state='expired' WHERE id=?",(i,)); self.move(s,u,"expire")
                self.c.execute("COMMIT"); self.c.execute("BEGIN IMMEDIATE"); code,b=self.keyed(raw); self.c.execute("COMMIT")
            except BaseException: self.c.execute("ROLLBACK"); raise
            finally: self.c.close()
        except E as e: code,b=e.args[0],{"error":e.args[1],**(e.args[2] if len(e.args)>2 else {})}
        d=json.dumps(b).encode(); self.send_response(code); self.send_header("Content-Length",str(len(d))); self.end_headers(); self.wfile.write(d)
    do_GET=do_POST=do_PUT=go
    def keyed(self,raw):
        u=urlsplit(self.path); k=self.headers.get("Idempotency-Key"); q=dict(parse_qsl(u.query,keep_blank_values=True)); b=None
        if raw:
            try: b=json.loads(raw)
            except ValueError: raise E(400,"bad json")
            if not isinstance(b,dict): raise E(400,"not an object")
        if not(k and self.command=="POST" and u.path in("/holds","/orders")): return self.route(self.command,u.path,q,b)
        req=json.dumps([u.path,b],sort_keys=True); r=self.c.execute("SELECT req,code,body FROM keys WHERE k=?",(k,)).fetchone()
        if r:
            if r[0]!=req: raise E(422,"key reused")
            return r[1],json.loads(r[2])
        code,o=self.route("POST",u.path,q,b); self.c.execute("INSERT INTO keys VALUES(?,?,?,?)",(k,req,code,json.dumps(o))); return code,o
    def num(self,q,k,d,a,b):
        if k not in q: return d
        if not re.fullmatch(r"[0-9]{1,15}",q[k]) or not a<=int(q[k])<=b: raise E(400,k)
        return int(q[k])
    def route(self,m,p,q,b):
        c=self.c
        if (x:=re.fullmatch(r"/stock/([\w-]+)",p)):
            if m=="PUT":
                if not b or not isint(b.get("units"),0): raise E(400,"units")
                o=self.units(x[1])
                if o is None: c.execute("INSERT INTO stock VALUES(?,0)",(x[1],))
                self.move(x[1],b["units"]-(o or 0),"set")
            u=self.units(x[1])
            if u is None: raise E(404,"not found")
            return 200,{"sku":x[1],"units":u}
        if p=="/holds" and m=="POST":
            if not b or not isinstance(b.get("sku"),str) or not isint(b.get("units")): raise E(400,"bad hold")
            u=self.units(b["sku"])
            if u is None: raise E(404,"not found")
            if u<b["units"]: raise E(409,"not enough stock")
            self.move(b["sku"],-b["units"],"hold"); return 201,{"id":c.execute("INSERT INTO holds(sku,units,until,state) VALUES(?,?,?,'held')",(b["sku"],b["units"],time.time()+TTL)).lastrowid,"state":"held"}
        if p=="/holds" and m=="GET":
            n=self.num(q,"limit",20,1,100); a=self.num(q,"after",0,0,10**15)
            if "state" in q and q["state"] not in("held","confirmed","released","expired"): raise E(400,"state")
            r=c.execute("SELECT id,sku,units,state,until FROM holds WHERE id>? AND (? IS NULL OR sku=?) AND (? IS NULL OR state=?) ORDER BY id LIMIT ?",(a,q.get("sku"),q.get("sku"),q.get("state"),q.get("state"),n+1)).fetchall()
            return 200,{"holds":[dict(zip(("id","sku","units","state","expires_at"),z)) for z in r[:n]],"next":r[n-1][0] if len(r)>n else None}
        if m=="POST" and (x:=re.fullmatch(r"/holds/(\d+)/(confirm|release|extend)",p)):
            r=c.execute("SELECT sku,units,state,until FROM holds WHERE id=?",(int(x[1]),)).fetchone(); i=int(x[1])
            if x[2]=="extend" and (not b or not isint(b.get("seconds"),1,600)): raise E(400,"seconds")
            n=None
            if x[2]=="release" and b is not None:
                if not isint(b.get("units")): raise E(400,"units")
                n=b["units"]
            if not r: raise E(404,"not found")
            if r[2]!="held": raise E(409,r[2])
            if x[2]=="extend": t=max(r[3],time.time()+b["seconds"]); c.execute("UPDATE holds SET until=? WHERE id=?",(t,i)); return 200,{"id":i,"state":"held","units":r[1],"expires_at":t}
            if x[2]=="confirm": c.execute("UPDATE holds SET state='confirmed' WHERE id=?",(i,)); return 200,{"id":i,"state":"confirmed"}
            n=n or r[1]
            if n>r[1]: raise E(409,"more than held")
            self.move(r[0],n,"release"); s="held" if n<r[1] else "released"; c.execute("UPDATE holds SET units=?,state=? WHERE id=?",(r[1]-n,s,i)); return 200,{"id":i,"state":s,"units":r[1]-n}
        if p=="/orders" and m=="POST":
            L=b and b.get("lines")
            if not b or not isinstance(b.get("customer"),str) or not b["customer"] or not isinstance(L,list) or not L or any(not isinstance(l,dict) or not isinstance(l.get("sku"),str) or not isint(l.get("units")) for l in L): raise E(400,"bad order")
            t={}
            for l in L: t[l["sku"]]=t.get(l["sku"],0)+l["units"]
            for s in t:
                if self.units(s) is None: raise E(404,"not found",{"sku":s})
            for s,n in t.items():
                if self.units(s)<n: raise E(409,"not enough stock",{"sku":s})
                self.move(s,-n,"order")
            L=[{"sku":l["sku"],"units":l["units"]} for l in L]; i=c.execute("INSERT INTO orders(customer,state,lines) VALUES(?,'open',?)",(b["customer"],json.dumps(L))).lastrowid; return 201,{"id":i,"customer":b["customer"],"state":"open","lines":L}
        if (x:=re.fullmatch(r"/orders/(\d+)(?:/(confirm|cancel))?",p)) and m==("POST" if x[2] else "GET"):
            r=c.execute("SELECT customer,state,lines FROM orders WHERE id=?",(int(x[1]),)).fetchone(); s=r and r[1]
            if not r: raise E(404,"not found")
            if x[2]:
                if s!="open": raise E(409,s)
                s={"confirm":"confirmed","cancel":"cancelled"}[x[2]]; c.execute("UPDATE orders SET state=? WHERE id=?",(s,int(x[1])))
                if x[2]=="cancel":
                    for l in json.loads(r[2]): self.move(l["sku"],l["units"],"cancel")
            return 200,{"id":int(x[1]),"customer":r[0],"state":s,"lines":json.loads(r[2])}
        if p=="/events" and m=="GET":
            n=self.num(q,"limit",50,1,100); a=self.num(q,"after",0,0,10**15); r=c.execute("SELECT * FROM events WHERE id>? AND (? IS NULL OR sku=?) ORDER BY id LIMIT ?",(a,q.get("sku"),q.get("sku"),n+1)).fetchall()
            return 200,{"events":[dict(zip(("id","sku","change","units_after","reason"),z)) for z in r[:n]],"next":r[n-1][0] if len(r)>n else None}
        raise E(404,"not found")
if __name__=="__main__": init(); ThreadingHTTPServer(("127.0.0.1",int(sys.argv[1])),H).serve_forever()
