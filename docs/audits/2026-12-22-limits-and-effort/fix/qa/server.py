import json, os, re, sqlite3, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
DB = os.environ.get("HOLDS_DB", "holds.db"); TTL = 45
def db():
    c = sqlite3.connect(DB, timeout=10); c.executescript("CREATE TABLE IF NOT EXISTS stock(sku TEXT PRIMARY KEY, units INT);CREATE TABLE IF NOT EXISTS holds(id INTEGER PRIMARY KEY, sku TEXT, units INT, until REAL, state TEXT);"); return c
def sweep(c):
    for i, s, u in c.execute("SELECT id,sku,units FROM holds WHERE state='held' AND until<=?", (time.time(),)).fetchall():
        c.execute("UPDATE holds SET state='expired' WHERE id=?", (i,)); c.execute("UPDATE stock SET units=units+? WHERE sku=?", (u, s))
    c.commit()
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def out(self, code, body):
        b = json.dumps(body).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def body(self): return json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
    def do_GET(self):
        c = db(); sweep(c); m = re.fullmatch(r"/stock/([\w-]+)", self.path)
        r = m and c.execute("SELECT units FROM stock WHERE sku=?", (m[1],)).fetchone()
        self.out(200, {"sku": m[1], "units": r[0]}) if r else self.out(404, {"error": "not found"})
    def do_PUT(self):
        m = re.fullmatch(r"/stock/([\w-]+)", self.path); n = self.body()["units"]; c = db()
        c.execute("INSERT INTO stock VALUES(?,?) ON CONFLICT(sku) DO UPDATE SET units=excluded.units", (m[1], n)); c.commit(); self.out(200, {"sku": m[1], "units": n})
    def do_POST(self):
        c = db(); sweep(c); m = re.fullmatch(r"/holds/(\d+)/(confirm|release)", self.path)
        if self.path == "/holds":
            b = self.body(); r = c.execute("SELECT units FROM stock WHERE sku=?", (b["sku"],)).fetchone()
            if not r: return self.out(404, {"error": "not found"})
            if r[0] < b["units"]: return self.out(409, {"error": "not enough stock"})
            time.sleep(0.05); c.execute("UPDATE stock SET units=units-? WHERE sku=?", (b["units"], b["sku"]))
            i = c.execute("INSERT INTO holds(sku,units,until,state) VALUES(?,?,?,'held')", (b["sku"], b["units"], time.time() + TTL)).lastrowid; c.commit(); return self.out(201, {"id": i, "state": "held"})
        if m:
            r = c.execute("SELECT sku,units,state FROM holds WHERE id=?", (m[1],)).fetchone()
            if not r: return self.out(404, {"error": "not found"})
            if m[2] == "confirm":
                if r[2] != "held": return self.out(409, {"error": r[2]})
                c.execute("UPDATE holds SET state='confirmed' WHERE id=?", (m[1],)); c.commit(); return self.out(200, {"id": int(m[1]), "state": "confirmed"})
            c.execute("UPDATE holds SET state='released' WHERE id=?", (m[1],)); c.execute("UPDATE stock SET units=units+? WHERE sku=?", (r[1], r[0])); c.commit(); return self.out(200, {"id": int(m[1]), "state": "released"})
        self.out(404, {"error": "not found"})
if __name__ == "__main__": ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 8099), H).serve_forever()
