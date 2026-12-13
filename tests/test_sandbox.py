import os
import unittest
from pathlib import Path
from types import SimpleNamespace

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


class ExtendedGuard(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.addCleanup(self.sb.cleanup)
        self.jail = self.sb.root / "home" / "player"
        self.jail.mkdir(parents=True)
        self.other = self.sb.root / "other"
        self.other.mkdir()
        (self.other / "dummy.txt").write_text("outside", encoding="utf-8")
        (self.jail / "docs").mkdir()
        (self.jail / "docs" / "note.txt").write_text("inside", encoding="utf-8")

    def r(self, path, cwd=None, windows=False, vhome="/home/player"):
        return safe_resolve(self.jail, cwd or self.jail, path, vhome, windows)

    def link(self, name, target, directory=False):
        try:
            (self.jail / name).symlink_to(target, target_is_directory=directory)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks not available here")

    def test_mac_virtual_paths(self):
        for p in ("~/docs/note.txt", "/Users/player/docs/note.txt", "docs/note.txt"):
            with self.subTest(path=p):
                self.assertEqual(self.r(p, vhome="/Users/player"), self.jail / "docs" / "note.txt")
        for p in ("/Users/other", "/Users/player2", "/System", "../../other"):
            with self.subTest(path=p), self.assertRaises(AccessDenied):
                self.r(p, vhome="/Users/player")

    def test_missing_inside_is_valid_operand(self):
        self.assertEqual(self.r("docs/missing.txt"), self.jail / "docs" / "missing.txt")

    def test_nested_navigation(self):
        self.assertEqual(self.r("..", cwd=self.jail / "docs"), self.jail)
        with self.assertRaises(AccessDenied):
            self.r("../..", cwd=self.jail / "docs")

    def test_malformed_paths(self):
        for p in ("", "\x00", "docs/\x00bad", "bad\nname", None):
            with self.subTest(path=p), self.assertRaises(AccessDenied):
                self.r(p)

    def test_windows_unsafe_components(self):
        for p in ("note.txt:stream", "NUL", "con.txt", "COM1.log", "LPT9", "CONIN$",
                  "logs.", "logs ", "bad?name", "bad*name", "C:relative",
                  "\\\\server\\share", "\\\\?\\C:\\Windows", "D:\\Users\\player"):
            with self.subTest(path=p), self.assertRaises(AccessDenied):
                self.r(p, windows=True, vhome="C:/Users/player")

    def test_windows_valid_quoted_path(self):
        self.assertEqual(self.r('"C:\\Users\\player\\my notes.txt"', windows=True,
                                vhome="C:/Users/player"), self.jail / "my notes.txt")

    def test_invalid_working_directory(self):
        for cwd in (self.other, self.jail / "missing", self.jail / "docs" / "note.txt"):
            with self.subTest(cwd=cwd), self.assertRaises(AccessDenied):
                self.r("/home/player/docs", cwd=cwd)

    def test_safe_internal_link(self):
        self.link("inside", self.jail / "docs", directory=True)
        self.assertEqual(self.r("inside/note.txt"), self.jail / "docs" / "note.txt")

    def test_cross_level_link(self):
        self.link("outside", self.other, directory=True)
        with self.assertRaises(AccessDenied):
            self.r("outside/dummy.txt")

    def test_broken_external_link(self):
        self.link("broken", self.other / "missing")
        with self.assertRaises(AccessDenied):
            self.r("broken")

    def test_circular_link(self):
        self.link("loop", self.jail / "loop")
        with self.assertRaises(AccessDenied):
            self.r("loop")

    def test_linked_working_directory_outside(self):
        self.link("outside", self.other, directory=True)
        with self.assertRaises(AccessDenied):
            self.r("/home/player/docs", cwd=self.jail / "outside")


class SandboxLifecycle(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.addCleanup(self.sb.cleanup)

    def level(self, number=1, home="home/player", build=None):
        def normal(root, key):
            jail = root / home
            jail.mkdir(parents=True)
            clue = jail / "clue.txt"
            clue.write_text(key, encoding="utf-8")
            return [clue]
        return SimpleNamespace(number=number, home=home, build=build or normal)

    def test_reset_preserves_key_and_locks(self):
        lv = self.level()
        jail, locks = self.sb.build_level(lv, "KEY{test}")
        (jail / "extra.txt").touch()
        (jail / "clue.txt").write_text("changed", encoding="utf-8")
        new_jail, new_locks = self.sb.build_level(lv, "KEY{test}")
        self.assertEqual((new_jail, new_locks), (jail, locks))
        self.assertEqual((jail / "clue.txt").read_text(encoding="utf-8"), "KEY{test}")
        self.assertFalse((jail / "extra.txt").exists())

    def test_level_isolation(self):
        first, _ = self.sb.build_level(self.level(1), "FIRST")
        second, _ = self.sb.build_level(self.level(2), "SECOND")
        self.assertNotEqual(first, second)
        with self.assertRaises(AccessDenied):
            safe_resolve(first, first, "../../../level2/home/player/clue.txt", "/home/player")
        self.sb.build_level(self.level(1), "FIRST")
        self.assertEqual((second / "clue.txt").read_text(encoding="utf-8"), "SECOND")

    def test_invalid_level_home(self):
        for home in ("../outside", "/outside", ".", "C:/outside"):
            with self.subTest(home=home), self.assertRaises(AccessDenied):
                self.sb.build_level(self.level(home=home), "KEY")

    def test_missing_home_rejected(self):
        with self.assertRaises(AccessDenied):
            self.sb.build_level(self.level(build=lambda root, key: []), "KEY")

    def test_external_home_rejected(self):
        outside = self.sb.root / "outside"
        outside.mkdir()
        def build(root, key):
            (root / "home").mkdir()
            try:
                (root / "home/player").symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks not available here")
        with self.assertRaises(AccessDenied):
            self.sb.build_level(self.level(build=build), "KEY")

    def test_external_locked_file_rejected(self):
        outside = self.sb.root / "outside.txt"
        outside.touch()
        def build(root, key):
            (root / "home/player").mkdir(parents=True)
            return [outside]
        with self.assertRaises(AccessDenied):
            self.sb.build_level(self.level(build=build), "KEY")

    def test_cleanup_is_idempotent(self):
        root = self.sb.root
        self.sb.cleanup()
        self.sb.cleanup()
        self.assertFalse(root.exists())


class ProjectIntegration(unittest.TestCase):
    def setUp(self):
        from context import Context
        from levels import LEVELS
        from shell import EscapeShell
        from state import GameState

        self.sb = Sandbox()
        self.addCleanup(self.sb.cleanup)
        self.levels = LEVELS
        self.state = GameState(keys=["KEY{test1}", "KEY{test2}", "KEY{test3}"])
        self.shell = EscapeShell(Context(self.state), self.sb, LEVELS)

    def test_context_guard_and_reset_all_levels(self):
        from contextlib import redirect_stdout
        from io import StringIO

        for index, level in enumerate(self.levels):
            with self.subTest(level=level.name):
                self.state.level_index = index
                self.shell.load_level(index)
                ctx = self.shell.ctx
                jail = ctx.jail
                self.assertEqual(ctx.resolve(level.vhome), jail)
                for path in ("..", "../../other", "/outside"):
                    with self.subTest(path=path), self.assertRaises(AccessDenied):
                        ctx.resolve(path)
                with redirect_stdout(StringIO()):
                    self.shell.do_reset("")
                self.assertEqual(ctx.jail, jail)
                self.assertEqual(ctx.cwd, jail)

    def test_blocked_shell_commands_do_not_advance(self):
        from contextlib import redirect_stdout
        from io import StringIO

        for line in ("cd ..", "dir ..", "type NUL"):
            with self.subTest(command=line):
                output = StringIO()
                with redirect_stdout(output):
                    self.shell.onecmd(line)
                self.assertIn("Access denied", output.getvalue())
                self.assertEqual(self.state.stage_index, 0)
                self.assertFalse(self.state.all_stages_done)


if __name__ == "__main__":
    unittest.main()
