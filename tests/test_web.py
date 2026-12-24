import tempfile
import unittest
import uuid
from pathlib import Path

try:
    import flask  # noqa: F401
except ImportError:                                  # pragma: no cover
    flask = None


@unittest.skipIf(flask is None, "Flask is not installed (pip install flask)")
class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import db
        cls.tmp = tempfile.TemporaryDirectory()
        db.DB_PATH = Path(cls.tmp.name) / "test.db"          # never touch the real database
        import app as app_module
        db.init_db()
        cls.app_module, cls.db = app_module, db

    @classmethod
    def tearDownClass(cls):
        cls.app_module.shutdown_games()
        try:
            cls.tmp.cleanup()
        except OSError:                              # Windows may still hold the file for a moment
            pass

    def setUp(self):
        self.client = self.app_module.app.test_client()
        self.user = "u" + uuid.uuid4().hex[:10]

    def post(self, path, data=None, client=None):
        return (client or self.client).post(path, json=data if data is not None else {})

    def register(self, client=None, name=None):
        return self.post("/api/register", {"username": name or self.user, "password": "secret1"}, client)

    def test_index_page_is_served(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"CLI ESCAPE ROOM", r.data)
        r.close()

    def test_needs_login(self):
        self.assertEqual(self.post("/api/start").status_code, 401)
        self.assertEqual(self.post("/api/command", {"line": "help"}).status_code, 401)
        self.assertEqual(self.client.get("/api/me").get_json(), {"logged_in": False})

    def test_posts_must_be_json(self):
        self.assertEqual(self.client.post("/api/login", data="a=b").status_code, 415)

    def test_register_validation(self):
        for name, pw in [("ab", "secret1"), ("<script>x</script>", "secret1"),
                         ("a" * 21, "secret1"), (self.user, "123"), (None, "secret1")]:
            r = self.post("/api/register", {"username": name, "password": pw})
            self.assertEqual(r.status_code, 400, (name, pw))
        self.assertEqual(self.register().status_code, 200)
        other = self.app_module.app.test_client()
        self.assertEqual(self.register(other, self.user.upper()).status_code, 400)   # same name, any case

    def test_wrong_password_and_throttle(self):
        self.register()
        c = self.app_module.app.test_client()
        for _ in range(5):
            self.assertEqual(self.post("/api/login", {"username": self.user, "password": "bad"}, c).status_code, 401)
        self.assertEqual(self.post("/api/login", {"username": self.user, "password": "secret1"}, c).status_code, 429)

    def test_password_is_stored_hashed(self):
        self.register()
        import sqlite3
        from contextlib import closing
        with closing(sqlite3.connect(self.db.DB_PATH)) as conn:      # close it: Windows locks open files
            row = conn.execute("SELECT pw_hash FROM users WHERE username = ?", (self.user,)).fetchone()
        self.assertNotIn("secret1", row[0])

    def test_play_and_logout(self):
        self.register()
        d = self.post("/api/start").get_json()
        self.assertIn("Level 1", d["intro"])
        self.assertFalse(d["resumed"])
        r = self.post("/api/command", {"line": "mission"}).get_json()
        self.assertEqual(r["output"], d["state"]["mission"])
        self.assertEqual(self.post("/api/command", {}).status_code, 400)
        self.assertEqual(self.post("/api/command", {"line": "x" * 500}).status_code, 400)
        self.assertEqual(self.post("/api/logout").status_code, 200)
        self.assertEqual(self.post("/api/start").status_code, 401)

    def test_progress_resumes_after_login(self):
        self.register()
        self.post("/api/start")
        self.post("/api/command", {"line": "hint"})
        self.post("/api/logout")
        self.assertEqual(self.post("/api/login", {"username": self.user, "password": "secret1"}).status_code, 200)
        d = self.post("/api/start").get_json()
        self.assertTrue(d["resumed"])
        self.assertEqual(d["state"]["hints_used"], 1)

    def test_command_without_game_asks_to_restart(self):
        self.register()
        self.assertEqual(self.post("/api/command", {"line": "help"}).status_code, 409)

    def test_finish_records_score_and_starts_over(self):
        self.register()
        self.post("/api/start")
        uid = self.db.check_login(self.user, "secret1")
        keys = list(self.app_module._games[uid]["game"].state.keys)
        last = None
        for key in keys:
            last = self.post("/api/command", {"line": f"unlock {key}"}).get_json()
        self.assertTrue(last["state"]["finished"])
        self.assertIn(self.user, [s["username"] for s in self.client.get("/api/leaderboard").get_json()["scores"]])
        self.post("/api/logout")
        self.post("/api/login", {"username": self.user, "password": "secret1"})
        d = self.post("/api/start").get_json()
        self.assertFalse(d["resumed"])
        self.assertEqual((d["state"]["level"], d["state"]["hints_used"]), (1, 0))

    def test_restart_wipes_progress(self):
        self.register()
        self.post("/api/start")
        self.post("/api/command", {"line": "hint"})
        self.post("/api/restart")
        d = self.post("/api/start").get_json()
        self.assertFalse(d["resumed"])
        self.assertEqual(d["state"]["hints_used"], 0)


if __name__ == "__main__":
    unittest.main()