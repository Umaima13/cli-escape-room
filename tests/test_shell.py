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
        self.assertIn("notes.txt", self.run_cmd("DIR"))

    def test_guard_blocks_escape(self):
        self.assertIn("Access denied", self.run_cmd("cd .."))
        self.assertIn("Access denied", self.run_cmd("type C:\\Windows\\win.ini"))

    def test_keys_are_random_and_in_files(self):
        out = self.run_cmd("type Documents\\Private\\vault.txt")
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
        (self.sh.ctx.jail / "Documents" / "Private" / "vault.txt").unlink()
        self.run_cmd("reset")
        self.assertIn(self.state.keys[0], self.run_cmd("type Documents\\Private\\vault.txt"))

    # ---------- stages ----------
    def test_stage_advances_and_hints_restart(self):
        self.run_cmd("hint")                       # 1 hint used in stage 1
        out = self.run_cmd("cd logs")              # completes stage 1
        self.assertIn("Stage 1/3 complete", out)
        self.assertIn("Mission: The logs are full of noise", out)
        self.assertEqual(self.state.stage_index, 1)
        self.assertEqual(self.state.hints_this_stage, 0)
        self.assertIn("Hint 1/3", self.run_cmd("hint"))     # counter restarted
        self.assertEqual(self.state.hints_used, 2)         # total keeps counting

    def test_last_stage_completes_when_key_is_shown(self):
        self.run_cmd("cd logs")
        self.run_cmd('findstr "CLUE:" *.log')
        out = self.run_cmd("type ..\\Documents\\Private\\vault.txt")
        self.assertIn("Stage 3/3 complete", out)
        self.assertTrue(self.state.all_stages_done)
        self.assertNotIn("complete", self.run_cmd("type ..\\Documents\\Private\\vault.txt"))   # no repeat

    def test_wrong_command_does_not_advance(self):
        self.run_cmd("ls")
        self.run_cmd("type nothing.txt")
        self.assertEqual(self.state.stage_index, 0)

    def test_placeholder_command_is_not_progress(self):
        import io
        from contextlib import redirect_stdout

        from commands import todo
        from context import Context
        from levels.base import LevelConfig, Stage, ran
        from sandbox import Sandbox
        from shell import EscapeShell
        from state import GameState

        fake = LevelConfig(
            number=1, name="Fake", prompt_fmt="{cwd}$ ", vhome="/home/player", home="home/player",
            windows=False, error_fmt="bash: {cmd}: command not found",
            commands={"later": todo("Someone", "later")},
            stages=[Stage("mission", ran("later"))],
            build=lambda root, key: (root / "home" / "player").mkdir(parents=True))
        state = GameState(keys=["KEY{x}"])
        sb = Sandbox()
        try:
            sh = EscapeShell(Context(state), sb, [fake])
            buf = io.StringIO()
            with redirect_stdout(buf):
                sh.onecmd("later")
            self.assertIn("TODO", buf.getvalue())
            self.assertFalse(state.all_stages_done)
        finally:
            sb.cleanup()
    def test_stage_resets_on_next_level(self):
        self.run_cmd("cd logs")
        self.run_cmd(f"unlock {self.state.keys[0]}")
        self.assertEqual(self.state.stage_index, 0)
        self.assertFalse(self.state.all_stages_done)

    def test_status_and_help(self):
        self.assertIn("Stage 1/3", self.run_cmd("status"))
        self.assertIn("dir", self.run_cmd("help"))

    def test_reset_keeps_stage_progress(self):
        self.run_cmd("cd logs")
        self.run_cmd("reset")
        self.assertEqual(self.state.stage_index, 1)


if __name__ == "__main__":
    unittest.main()
