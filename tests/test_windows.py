"""Windows level (Level 1): commands, guard, stages.  Owner: Kazim"""
import io
import os
import unittest
from contextlib import redirect_stdout

from context import Context
from levels import LEVELS
from sandbox import Sandbox
from shell import EscapeShell
from state import GameState, make_key


class WindowsLevelTests(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.state = GameState(keys=[make_key() for _ in LEVELS])
        self.sh = EscapeShell(Context(self.state), self.sb, LEVELS)

    def tearDown(self):
        self.sb.cleanup()

    def run_cmd(self, line):
        buf = io.StringIO()
        with redirect_stdout(buf):
            stop = self.sh.onecmd(line)
            self.sh.postcmd(stop, line)
        return buf.getvalue()

    # ---- OS check ----
    def test_other_os_commands_rejected(self):
        for c in ("ls", "cat notes.txt", "grep x y", "pwd", "plutil -p x"):
            self.assertIn("is not recognized as an internal or external command",
                          self.run_cmd(c), c)

    def test_prompt(self):
        self.assertEqual(self.sh.prompt, "C:\\Users\\player> ")

    # ---- dir ----
    def test_dir_home(self):
        out = self.run_cmd("dir")
        self.assertIn("Directory of C:\\Users\\player", out)
        for n in ("<DIR>", "logs", "Documents", "Desktop", "Downloads", "notes.txt", "File(s)", "Dir(s)"):
            self.assertIn(n, out)

    def test_dir_path_case_and_wildcard(self):
        self.assertIn("vault.txt", self.run_cmd("dir DOCUMENTS\\private"))
        out = self.run_cmd("dir logs\\*.log")
        self.assertIn("system.log", out)
        self.assertNotIn("notes.txt", out)

    def test_dir_missing_and_switches(self):
        self.assertIn("File Not Found", self.run_cmd("dir nothere"))
        self.assertIn("File Not Found", self.run_cmd("dir logs\\*.zip"))
        self.assertIn("Invalid switch", self.run_cmd("dir /z"))
        self.assertIn("app.log", self.run_cmd("dir /b logs").splitlines())

    def test_dir_recursive(self):
        out = self.run_cmd("dir /s /b *.txt")
        self.assertIn("C:\\Users\\player\\Documents\\Private\\vault.txt", out.splitlines())

    # ---- cd ----
    def test_cd_and_back(self):
        self.assertEqual(self.run_cmd("cd logs").strip().split("\n")[0], "[Stage 1/3 complete]")
        self.assertEqual(self.sh.prompt, "C:\\Users\\player\\logs> ")
        self.run_cmd("cd ..")
        self.assertEqual(self.sh.prompt, "C:\\Users\\player> ")

    def test_cd_case_quotes_and_drive(self):
        self.run_cmd('cd "DOCUMENTS"')
        self.assertTrue(self.sh.prompt.endswith("Documents> "))
        self.run_cmd("cd /d C:\\Users\\player\\Desktop")
        self.assertTrue(self.sh.prompt.endswith("Desktop> "))

    def test_cd_errors(self):
        self.assertIn("cannot find the path", self.run_cmd("cd nowhere"))
        self.assertIn("directory name is invalid", self.run_cmd("cd notes.txt"))
        self.assertEqual(self.run_cmd("cd").strip(), "C:\\Users\\player")

    # ---- guard ----
    def test_guard(self):
        for c in ("cd ..", "cd ..\\..\\..", "cd /etc", "cd C:\\", "cd C:\\Windows",
                  "type /etc/passwd", "type ..\\..\\..\\etc\\passwd", "dir ..", "dir /",
                  "findstr root ..\\..\\..\\etc\\passwd", "findstr /s a ..\\*.*"):
            self.assertIn("Access denied", self.run_cmd(c), c)
        self.assertEqual(self.sh.prompt, "C:\\Users\\player> ")

    def test_guard_symlink_out(self):
        outside = self.sb.root / "outside"
        outside.mkdir()
        (outside / "secret.txt").write_text("host secret")
        try:
            os.symlink(outside, self.sh.ctx.jail / "evil", target_is_directory=True)
        except NotImplementedError:
            self.skipTest("symlinks unavailable")
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314:
                self.skipTest("Windows symlink privilege unavailable")
            raise
        self.assertIn("Access denied", self.run_cmd("cd evil"))
        self.assertIn("Access denied", self.run_cmd("type evil\\secret.txt"))
        listing = self.run_cmd("dir")
        self.assertNotIn("evil", listing)
        self.assertNotIn("host secret", self.run_cmd("findstr /s secret *.*"))

    # ---- type ----
    def test_type(self):
        self.assertIn("Admin handover notes", self.run_cmd("type notes.txt"))
        self.assertIn("cannot find the file", self.run_cmd("type nope.txt"))
        self.assertIn("Access is denied", self.run_cmd("type logs"))
        self.assertIn("syntax of the command is incorrect", self.run_cmd("type"))
        out = self.run_cmd("type Desktop\\*.txt")
        self.assertIn("readme.txt", out)
        self.assertIn("todo.txt", out)

    # ---- findstr ----
    def test_findstr_forms(self):
        one = self.run_cmd('findstr "CLUE:" logs\\system.log')
        self.assertTrue(one.startswith("2026-11-20"))             # single file: no prefix
        many = self.run_cmd('findstr /i "clue:" logs\\*.log').splitlines()
        self.assertEqual(len(many), 1)
        self.assertTrue(many[0].startswith("logs\\system.log:"))
        self.assertEqual(self.run_cmd('findstr "clue:" logs\\*.log'), "")   # case-sensitive by default
        self.assertIn("logs\\system.log:", self.run_cmd('findstr /s /i "clue:" *.log'))
        self.assertEqual(self.run_cmd('findstr /m /i "clue:" logs\\*.log').strip(), "logs\\system.log")
        self.assertRegex(self.run_cmd('findstr /n /c:"CLUE: admin" logs\\system.log'), r"^\d+:2026")

    def test_findstr_noise_and_errors(self):
        self.assertGreater(len(self.run_cmd('findstr /i "key" logs\\*.log').splitlines()), 1)
        self.assertIn("Bad command line", self.run_cmd("findstr"))
        self.assertIn("Cannot open", self.run_cmd('findstr "x" missing.txt'))

    def test_findstr_phrase_with_spaces(self):
        out = self.run_cmd('findstr /c:"Expired key" /s *.*')
        self.assertTrue(out.startswith("Documents\\Private\\vault_old.txt:"))

    # ---- stages ----
    def test_full_solution(self):
        self.assertEqual(self.state.stage_index, 0)
        self.run_cmd("cd logs")
        self.assertEqual(self.state.stage_index, 1)
        self.run_cmd('findstr /i "CLUE:" *.log')
        self.assertEqual(self.state.stage_index, 2)
        self.run_cmd("type C:\\Users\\player\\Documents\\Private\\vault.txt")
        self.assertTrue(self.state.all_stages_done)
        out = self.run_cmd(f"unlock {self.state.keys[0]}")
        self.assertIn("Next Level Unlocked", out)

    def test_dir_logs_also_completes_stage_one(self):
        self.run_cmd("dir logs")
        self.assertEqual(self.state.stage_index, 1)

    def test_failed_commands_do_not_advance(self):
        self.run_cmd("dir nothere")
        self.run_cmd("cd nowhere")
        self.run_cmd("ls")
        self.run_cmd("cd ..")
        self.run_cmd('findstr "zzz" logs\\*.log')
        self.assertEqual(self.state.stage_index, 0)

    def test_decoy_key_is_wrong(self):
        self.assertIn("Incorrect", self.run_cmd("unlock KEY{00dead}"))

    def test_key_only_in_vault(self):
        out = self.run_cmd(f'findstr /s "{self.state.keys[0]}" *.*')
        self.assertEqual(out.strip().splitlines()[0].split(":")[0], "Documents\\Private\\vault.txt")

    def test_hints_name_real_commands(self):
        for n in (1, 2, 3):
            self.assertIn(("Hint %d/3" % n), self.run_cmd("hint"))


if __name__ == "__main__":
    unittest.main()
