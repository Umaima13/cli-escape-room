import os
import unittest
from pathlib import Path

from sandbox import AccessDenied, Sandbox, safe_resolve


class LinuxGuard(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.jail = (self.sb.root / "home" / "player").resolve()
        (self.jail / "documents").mkdir(parents=True)
        (self.sb.root / "home" / "player2").mkdir()      # sibling with similar name
        self.v = "/home/player"

    def tearDown(self):
        self.sb.cleanup()

    def r(self, p, cwd=None):
        return safe_resolve(self.jail, cwd or self.jail, p, self.v)

    def test_allowed(self):
        self.assertEqual(self.r("documents"), self.jail / "documents")
        self.assertEqual(self.r("~"), self.jail)
        self.assertEqual(self.r("/home/player/documents"), self.jail / "documents")
        self.assertEqual(self.r("documents/.."), self.jail)

    def test_denied(self):
        for p in ["..", "../../..", "documents/../..", "/etc", "/etc/passwd",
                  "/home/player2", "~/../player2"]:
            with self.subTest(p=p):
                with self.assertRaises(AccessDenied):
                    self.r(p)

    def test_symlink_out(self):
        link = self.jail / "link"
        try:
            os.symlink("/etc", link)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks not available here")
        with self.assertRaises(AccessDenied):
            self.r("link")


class WindowsGuard(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.jail = (self.sb.root / "Users" / "player").resolve()
        (self.jail / "logs").mkdir(parents=True)
        self.v = "C:/Users/player"

    def tearDown(self):
        self.sb.cleanup()

    def r(self, p):
        return safe_resolve(self.jail, self.jail, p, self.v, windows=True)

    def test_allowed(self):
        self.assertEqual(self.r("logs"), self.jail / "logs")
        self.assertEqual(self.r("c:\\users\\PLAYER\\logs"), self.jail / "logs")

    def test_denied(self):
        for p in ["..", "..\\..", "C:\\Windows", "C:\\", "\\Windows", "/etc"]:
            with self.subTest(p=p):
                with self.assertRaises(AccessDenied):
                    self.r(p)


if __name__ == "__main__":
    unittest.main()
