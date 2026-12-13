import io
import unittest
from contextlib import redirect_stdout

from context import Context
from levels import LEVELS
from sandbox import Sandbox
from shell import EscapeShell
from state import GameState, make_key


class ShellTests(unittest.TestCase):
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

    def test_wrong_os_command(self):
        self.assertIn("is not recognized", self.run_cmd("ls"))

    def test_windows_commands_case_insensitive(self):
        self.assertIn("clue.txt", self.run_cmd("DIR"))

    def test_guard_blocks_escape(self):
        self.assertIn("Access denied", self.run_cmd("cd .."))
        self.assertIn("Access denied", self.run_cmd("type C:\\Windows\\win.ini"))

    def test_keys_are_random_and_in_files(self):
        out = self.run_cmd("type clue.txt")
        self.assertIn(self.state.keys[0], out)

    def test_wrong_key_does_not_unlock(self):
        self.assertIn("Incorrect", self.run_cmd("unlock KEY{wrong}"))
        self.assertEqual(self.state.level_index, 0)

    def test_correct_key_unlocks_next_level(self):
        out = self.run_cmd(f"unlock {self.state.keys[0]}")
        self.assertIn("Next Level Unlocked", out)
        self.assertEqual(self.state.level_index, 1)
        self.assertIn("bash: dir: command not found", self.run_cmd("dir"))

    def test_hints_three_then_stop(self):
        for i in range(3):
            self.assertIn(f"Hint {i + 1}/3", self.run_cmd("hint"))
        self.assertIn("No more hints", self.run_cmd("hint"))
        self.assertEqual(self.state.hints_used, 3)

    def test_reset_restores_deleted_file(self):
        (self.sh.ctx.jail / "clue.txt").unlink()
        self.run_cmd("reset")
        self.assertIn(self.state.keys[0], self.run_cmd("type clue.txt"))


if __name__ == "__main__":
    unittest.main()
