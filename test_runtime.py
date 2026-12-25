import os, csv, tempfile, unittest
from unittest.mock import patch
from datetime import datetime, timedelta
from pathlib import Path
from src.auth import create
from src.app import create_app
from src.database import db, migrate, ROOT
from src.main_system import process
from src.penalty_engine import dispatch
from src.penalty_reset import scan
from src.policy import change
from scripts.replay import replay

T = datetime(2026, 8, 15, 9)


class Runtime(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = patch.dict(
            os.environ,
            dict(
                APPLY="NO",
                MYSQL_HOST="",
                FETCH="NO",
                LAB_DB=str(self.root / "test.db"),
                SESSION_KEY="k" * 40,
                HTTPS="NO",
            ),
        )
        env.start()
        self.addCleanup(env.stop)
        migrate()
        migrate()
        create("alice", "user", "test-password", "192.0.2.1")

    def query(self, d, t=0):
        return process("query[A] " + d + " from 192.0.2.1", T + timedelta(seconds=t))

    def test_latest(self):
        self.query("adult-test.invalid")
        self.query("phishing-test.invalid", 25)
        scan(T + timedelta(seconds=600))
        with db() as s:
            ep = s.one("SELECT * FROM penalty_episodes")
            self.assertEqual(
                (ep["current_limit"], ep["event_count"], ep["status"]),
                ("9M/9M", 2, "active"),
            )
        scan(T + timedelta(seconds=660))
        with db() as s:
            self.assertEqual(
                s.one("SELECT status FROM penalty_episodes")["status"], "reset"
            )
            self.assertEqual(len(s.run("SELECT * FROM bandwidth_logs")), 3)

    def test_model(self):
        self.assertEqual(self.query("sample.invalid"), "penalty")
        self.assertEqual(self.query("other.invalid"), "abstain")
        self.assertEqual(self.query("example.org"), "allow")
        with db() as s:
            self.assertEqual(
                s.one(
                    "SELECT predicted_classification FROM user_access WHERE classification_path='svm'"
                )["predicted_classification"],
                "judi",
            )

    def test_retry(self):
        with patch("src.penalty_engine.set_limit", side_effect=TimeoutError):
            self.query("adult-test.invalid")
        with db() as s:
            self.assertFalse(s.run("SELECT * FROM bandwidth_logs"))
        dispatch()
        dispatch()
        with db() as s:
            self.assertEqual(len(s.run("SELECT * FROM bandwidth_logs")), 1)

    def test_policy(self):
        with db() as s:
            change(s, "alice", "lenient", "admin")
        self.assertEqual(self.query("adult-test.invalid"), "abstain")
        with db() as s:
            change(s, "alice", "monitor", "admin")
        self.assertEqual(self.query("sample.invalid"), "monitor")
        with db() as s:
            self.assertFalse(s.run("SELECT * FROM actions"))

    def test_dashboard(self):
        create("boss", "admin", "test-password")
        create("reader", "operator", "test-password")
        create("bob", "user", "test-password", "192.0.2.2")
        self.query("sample.invalid")
        app = create_app()
        app.testing = True
        c = app.test_client()
        self.assertEqual(c.get("/api/dns").status_code, 401)
        self.assertEqual(c.post("/policy").status_code, 403)
        for name in ["bob", "reader", "boss"]:
            c.get("/login")
            with c.session_transaction() as sess:
                token = sess["token"]
            self.assertEqual(
                c.post(
                    "/login", data=dict(csrf=token, name=name, password="test-password")
                ).status_code,
                302,
            )
            self.assertEqual(c.get("/").status_code, 200)
            self.assertEqual(len(c.get("/api/dns").json), int(name != "bob"))
            stream = c.get("/api/stream")
            self.assertEqual(b"sample.invalid" in next(stream.response), name != "bob")
            stream.close()
            self.assertEqual(c.get("/readyz").status_code, 200)
            with c.session_transaction() as sess:
                token = sess["token"]
            self.assertEqual(
                c.post(
                    "/policy", data=dict(csrf=token, user="alice", grade="strict")
                ).status_code,
                302 if name == "boss" else 403,
            )
        self.assertEqual(c.get("/api/audit").json[0]["version_no"], 2)

    def test_replay(self):
        with (ROOT / "examples/trace.csv").open() as f:
            r = replay(
                list(csv.DictReader(f)), self.root / "out", T, T + timedelta(minutes=30)
            )
        self.assertEqual([x["events"] for x in r.values()], [3, 2, 1, 0])

    def test_mode(self):
        with patch.dict(os.environ, {"APPLY": "YES"}):
            with self.assertRaises(RuntimeError):
                with db():
                    pass


class ScanRecovery(unittest.TestCase):
    setUp = Runtime.setUp
    query = Runtime.query

    def test_failed_reset_replaced(self):
        self.query("adult-test.invalid")
        with patch("src.penalty_engine.set_limit", side_effect=TimeoutError):
            scan(T + timedelta(seconds=660))
        self.query("phishing-test.invalid", 670)
        scan(T + timedelta(seconds=1320))
        with db() as s:
            self.assertEqual(
                s.one('SELECT count(*) n FROM penalty_episodes WHERE status!="reset"')[
                    "n"
                ],
                0,
            )

    def test_lockout(self):
        from src.auth import verify
        from unittest.mock import patch

        with patch("src.auth.check_password_hash", return_value=False):
            for i in range(5):
                verify("alice", "bad")
        self.assertIsNone(verify("alice", "test-password"))

    def test_sampling(self):
        from scripts.controlled import sample

        with (ROOT / "examples/trace.csv").open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(
            sample([r.copy() for r in rows]), sample([r.copy() for r in rows])
        )

    def test_timeout_and_scanner(self):
        base=dict(username='a',classification='judi',classification_path='svm',confidence=0.9,traffic_kind='direct')
        rows=[dict(base,access_time=str(T+timedelta(seconds=t))) for t in (10,616)]
        for exact,expected in [(True,2),(False,1)]:
            stats=replay(rows,self.root/str(exact),T,T+timedelta(seconds=900),exact_timeout=exact)
            self.assertEqual(stats['lenient']['episodes'],expected)
