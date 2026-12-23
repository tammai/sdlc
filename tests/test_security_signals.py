"""A security review fires on what the added code does, not only on its path (profiles draft SH-08), and Ship
refuses while one that fires has no report."""
import json
import os
import subprocess
import sys

from helpers import PLUGIN_ROOT, ProjectTestCase
import test_ship
from test_ship import SCRIPT, ready_feature

sys.path.insert(0, os.path.join(PLUGIN_ROOT, "scripts"))
import security_signals  # noqa: E402

FIRES = {
    "endpoint": ["app.get('/orders', list)", "router.post(\"/login\", h)", "@app.route('/x')", "r.GET(\"/ping\", h)",
                 "export async function POST(req) {", "http.HandleFunc(\"/x\", h)", "@GetMapping(\"/x\")",
                 "export default defineEventHandler(async (e) => {"],
    "query": ["rows = db.execute(q)", 'q = "SELECT id FROM users WHERE name = " + n', "await prisma.$queryRaw`x`",
              "const r = await sql`select 1`", "db.select({ id }).from(users)", 'cur = "DELETE FROM holds"'],
    "auth": ["const t = jwt.sign(p, key)", "if (!req.session.user) return", "bcrypt.compare(a, b)",
             "if user.is_admin:", "res.cookie('s', v, { httpOnly: true })", "@login_required"],
    "exec": ["subprocess.run(cmd, shell=True)", "os.system(c)", "const { exec } = require('child_process')",
             "eval(body)", "el.innerHTML = html", "pickle.loads(data)"],
}
PASSES = ["value = e.get('name')", "r.get(key)", "total = sum(x for x in rows)", "# SELECT id FROM users",
          "label = 'Select an item from the list'", "subprocess.run(['git', 'status'])", "regex.exec(text)",
          "path('a', 'b')", "yaml.load(f, Loader=yaml.SafeLoader)", "author = 'x'"]


class SignalsTest(ProjectTestCase):
    def test_each_kind_is_read_from_a_line(self):
        for kind, lines in FIRES.items():
            for line in lines:
                found = []
                security_signals._scan(found, "src/a.ts", 1, line)
                self.assertEqual([f[0] for f in found], [kind], line)
        for line in PASSES:
            found = []
            security_signals._scan(found, "src/a.ts", 1, line)
            self.assertEqual(found, [], line)


class SecurityOwedTest(ProjectTestCase):
    out, state_text = test_ship.ShipTest.out, test_ship.ShipTest.state_text

    def setUp(self):
        super().setUp()
        ready_feature(self)

    def ship(self):
        p = subprocess.run([sys.executable, SCRIPT, "--root", self.root, "login", "--review", "No review ran.",
                            "--json"], capture_output=True, encoding="utf-8")
        try:
            codes = [x["code"] for x in json.loads(p.stdout).get("problems", [])]
        except ValueError:
            codes = []
        return "security_review_owed" in codes, p.stdout + p.stderr

    def test_ship_refuses_a_new_route_with_no_security_report(self):
        self.write("src/routes/orders.ts", "app.get('/orders', (req, res) => res.json(all()))\n")  # untracked
        owed, out = self.ship()
        self.assertTrue(owed, out)
        self.assertIn("src/routes/orders.ts:1", out)
        self.assertNotIn("Status: done", self.state_text())

    def test_a_high_risk_refusal_says_where_the_risk_is_recorded_and_names_the_line(self):
        # 3.35.0 smoke: an S change the agent rated high was refused with "Risk: high" and nothing to look at
        self.write(".sdlc/login/state.md", self.state_text().replace("Status: active", "Status: active\nRisk: high"))
        owed, out = self.ship()
        self.assertTrue(owed, out)
        self.assertIn("`Risk: high` in the state file", out)
        self.write("src/routes/orders.ts", "app.get('/orders', (req, res) => res.json(all()))\n")
        owed, out = self.ship()
        self.assertIn("`Risk: high` in the state file", out)
        self.assertIn("src/routes/orders.ts:1", out)

    def test_a_report_lets_it_through(self):
        self.write("src/routes/orders.ts", "app.get('/orders', (req, res) => res.json(all()))\n")
        self.write(".sdlc/.work/findings/login/security-r1.md", "# Security\n\nVERDICT: PASS\n")
        self.assertFalse(self.ship()[0])

    def test_the_users_decision_is_a_deviation(self):
        self.write("src/db.py", 'q = "SELECT id FROM users WHERE n = " + n\n')
        self.assertTrue(self.ship()[0])
        self.write(".sdlc/login/state.md", self.state_text().replace(
            "## Deviations\n-\n", "## Deviations\n- no security review: the user says this table is public\n"))
        self.assertFalse(self.ship()[0])

    def test_tests_docs_and_comments_fire_nothing_and_an_area_path_does(self):
        self.write("tests/test_db.py", 'q = "SELECT id FROM users"\n')
        self.write("README.md", "app.get('/x')\n")
        self.write("src/a.py", "# db.execute(q)\n")
        self.assertFalse(self.ship()[0])
        self.write("src/auth/check.py", "x = 1\n")
        owed, out = self.ship()
        self.assertTrue(owed, out)
        self.assertIn("src/auth/check.py", out)

    def test_build_to_ship_on_m_names_the_signal(self):
        self.write(".sdlc/login/state.md", self.state_text().replace("Status: active", "Status: active\nTrack: M\nRisk: low"))
        self.assertIn("Track: M", self.state_text())
        self.write("src/routes/orders.ts", "app.get('/orders', h)\n")
        state = os.path.join(PLUGIN_ROOT, "scripts", "state.py")
        p = subprocess.run([sys.executable, state, "--root", self.root, "advance", "login", "4", "--gate", "pass"],
                           capture_output=True, encoding="utf-8", errors="replace")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("Security (the change adds endpoint", p.stdout + p.stderr)
