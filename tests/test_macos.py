"""macOS command, mission and sandbox regression tests."""
import io
import plistlib
import unittest
from contextlib import redirect_stdout

from context import Context
from hints import HINTS
from levels import LEVELS
from sandbox import Sandbox
from shell import EscapeShell
from state import GameState, make_key


class MacOSTests(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.addCleanup(self.sb.cleanup)
        self.state = GameState([make_key() for _ in LEVELS], level_index=2)
        self.sh = EscapeShell(Context(self.state), self.sb, LEVELS)
        self.ctx = self.sh.ctx
        self.key = self.state.keys[2]
        self.audit = "~/Library/Preferences/com.secure.audit.plist"
        self.app = "~/Library/Preferences/com.secure.app.plist"

    def run_cmd(self, line):
        buf = io.StringIO()
        with redirect_stdout(buf):
            stop = self.sh.onecmd(line)
            self.sh.postcmd(stop, line)
        return buf.getvalue(), stop

    def out(self, line):
        return self.run_cmd(line)[0]

    def progress(self):
        for command in ("sw_vers", "mdfind -name com.secure.audit.plist", "plutil -p " + self.audit):
            self.out(command)

    def test_complete_mission(self):
        for i, command in enumerate(("sw_vers", "mdfind -name com.secure.audit.plist",
                                     "plutil -p " + self.audit, "defaults read com.secure.app SecretKey"), 1):
            text = self.out(command)
            self.assertIn(f"Stage {i}/4 complete", text)
            if i == 4:
                self.assertIn(self.key, text)
        self.assertTrue(self.state.all_stages_done)
        text, stop = self.run_cmd("unlock " + self.key)
        self.assertTrue(stop)
        self.assertIn("escaped all three operating systems", text)

    def test_failed_commands_do_not_advance(self):
        self.out("sw_vers -invalid")
        self.assertEqual(self.state.stage_index, 0)
        self.out("sw_vers")
        self.out("mdfind -name nonexistent")
        self.out("mdfind -onlyin /etc audit")
        self.assertEqual(self.state.stage_index, 1)
        self.out("mdfind audit")
        self.out("plutil -lint " + self.audit)
        self.out("plutil -p nonexistent.plist")
        self.assertEqual(self.state.stage_index, 2)
        self.out("plutil -p " + self.audit)
        self.out("defaults read com.secure.app Missing")
        self.assertFalse(self.state.all_stages_done)

    def test_version_options(self):
        self.assertEqual(self.out("sw_vers -productName").strip(), "macOS")
        self.assertEqual(self.out("sw_vers -productVersion").strip(), "14.6")
        self.assertEqual(self.out("sw_vers -buildVersion").strip(), "23G80")

    def test_plist_xml_binary_and_malformed(self):
        self.assertEqual(self.out("plutil -lint " + self.audit).strip(), "OK")
        self.ctx.resolve("binary.plist").write_bytes(plistlib.dumps({"Count": 3}, fmt=plistlib.FMT_BINARY))
        self.assertIn("'Count': 3", self.out("plutil -p binary.plist"))
        self.ctx.resolve("bad.plist").write_text("<plist><dict>", encoding="utf-8")
        self.assertIn("Invalid property list", self.out("plutil -lint bad.plist"))

    def test_defaults_domain_and_key(self):
        self.assertIn(self.key, self.out("defaults read com.secure.app"))
        self.assertEqual(self.out("defaults read com.secure.app SecretKey").strip(), self.key)
        self.assertIn("key not found", self.out("defaults read com.secure.app Missing"))
        self.assertIn("not found", self.out("defaults read com.missing.app"))
        self.assertIn("Usage", self.out("defaults write com.secure.app SecretKey bad"))

    def test_search_scope_and_virtual_paths(self):
        text = self.out("mdfind -onlyin ~/Library -name SECURE")
        self.assertEqual(len(text.splitlines()), 3)
        self.assertTrue(all(line.startswith("/Users/player/Library/") for line in text.splitlines()))
        self.assertNotIn(str(self.sb.root), text)
        self.assertEqual(self.out("mdfind -onlyin ~/Documents -name secure"), "")

    def test_outside_paths_denied(self):
        for command in ("plutil -p /etc/passwd", "plutil -lint ../outside.plist",
                        "defaults read ../../outside", "defaults read /etc/passwd",
                        "mdfind -onlyin .. audit", "mdfind -onlyin /Users/other audit"):
            with self.subTest(command=command):
                self.assertIn("Access denied", self.out(command))
                self.assertEqual(self.state.stage_index, 0)

    def test_locked_preferences_not_readable(self):
        path = self.ctx.resolve(self.app)
        self.state.locked_files.add(str(path))
        for cmd in ("plutil -p " + self.app, "defaults read com.secure.app SecretKey"):
            text = self.out(cmd)
            self.assertIn("Permission denied", text)
            self.assertNotIn(self.key, text)

    def test_symlink_escape_and_cycle(self):
        outside = self.sb.root / "outside.plist"
        outside.write_bytes(plistlib.dumps({"secret": "OUTSIDE"}))
        try:
            (self.ctx.jail / "outside.plist").symlink_to(outside)
            (self.ctx.jail / "loop").symlink_to(self.ctx.jail, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        self.assertIn("Access denied", self.out("plutil -p outside.plist"))
        self.assertNotIn("outside.plist", self.out("mdfind -name plist"))
        self.assertIn("Access denied", self.out("mdfind -onlyin outside.plist secret"))

    def test_reset_and_hints(self):
        self.progress()
        self.out("hint")
        self.ctx.resolve(self.app).unlink()
        self.out("reset")
        self.assertEqual(self.state.stage_index, 3)
        self.assertEqual(self.state.hints_this_stage, 1)
        self.assertIn(self.key, self.out("defaults read com.secure.app SecretKey"))
        self.assertEqual([len(h) for h in HINTS[3]], [3, 3, 3, 3])

    def test_wrong_os_commands(self):
        self.assertIn("zsh: command not found", self.out("dir"))
        self.assertEqual(self.state.stage_index, 0)

    def test_unlock_incorrect_key(self):
        self.assertIn("Incorrect key", self.out("unlock KEY{wrong}"))
        self.assertEqual(self.state.level_index, 2)


if __name__ == "__main__":
    unittest.main()
