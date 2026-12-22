import json, os, subprocess, sys, tempfile, time, unittest, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class ServerCase(unittest.TestCase):
    PORT = 0

    def setUp(self):
        import socket
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0)); self.port = s.getsockname()[1]
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        env = dict(os.environ, HOLDS_DB=os.path.join(self.tmp.name, "t.db"))
        self.proc = subprocess.Popen([sys.executable, os.path.join(ROOT, "server.py"), str(self.port)], env=env)
        self.addCleanup(self.proc.wait); self.addCleanup(self.proc.terminate)
        for _ in range(100):
            try: self.call("GET", "/stock/none"); break
            except urllib.error.URLError: time.sleep(0.05)

    def call(self, method, path, body=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method, data=None if body is None else json.dumps(body).encode())
        try:
            with urllib.request.urlopen(req, timeout=10) as r: return r.status, json.load(r)
        except urllib.error.HTTPError as e: return e.code, json.load(e)

    def test_a_hold_takes_stock(self):
        self.call("PUT", "/stock/a", {"units": 5})
        self.assertEqual(self.call("POST", "/holds", {"sku": "a", "units": 3})[0], 201)
        self.assertEqual(self.call("GET", "/stock/a")[1]["units"], 2)

    def test_too_many_units_is_409(self):
        self.call("PUT", "/stock/a", {"units": 2})
        self.assertEqual(self.call("POST", "/holds", {"sku": "a", "units": 3})[0], 409)
