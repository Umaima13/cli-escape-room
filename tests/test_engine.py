import unittest

from commands import CommandError
from engine import Game
from levels import LEVELS
from levels.base import LevelConfig, Stage, ran


def custom_level():
    """A tiny level with a failing and a crashing command."""
    def boom(ctx, args):
        raise CommandError("nope, that failed")

    def crash(ctx, args):
        raise RuntimeError("bug inside a command")

    def ok(ctx, args):
        return "fine"

    def build(root, key):
        (root / "home" / "player").mkdir(parents=True)
        (root / "home" / "player" / "k.txt").write_text(key, encoding="utf-8")

    return LevelConfig(number=1, name="Test", prompt_fmt="{cwd}$ ", vhome="/home/player",
                       home="home/player", windows=False, error_fmt="bash: {cmd}: command not found",
                       commands={"boom": boom, "crash": crash, "ok": ok},
                       stages=[Stage("first", ran("boom", "ok")), Stage("second", ran("ok"))],
                       build=build)


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.g = Game()

    def tearDown(self):
        self.g.close()

    def test_intro_prompt_and_snapshot(self):
        self.assertIn("Level 1", self.g.intro())
        self.assertTrue(self.g.prompt())
        snap = self.g.snapshot()
        self.assertEqual((snap["level"], snap["stage"], snap["finished"]), (1, 1, False))

    def test_wrong_os_command_is_rejected(self):
        out = self.g.run("definitely_not_a_command")["output"]
        self.assertIn("definitely_not_a_command", out)

    def test_wrong_key_does_not_unlock(self):
        self.assertIn("Incorrect", self.g.run("unlock KEY{wrong}")["output"])
        self.assertEqual(self.g.state.level_index, 0)

    def test_empty_line_and_usage(self):
        self.assertIn("Please type", self.g.run("   ")["output"])
        self.assertIn("Usage", self.g.run("unlock")["output"])

    def test_hints_three_then_stop(self):
        for i in range(3):
            self.assertIn(f"Hint {i + 1}/3", self.g.run("hint")["output"])
        self.assertIn("No more hints", self.g.run("hint")["output"])
        self.assertEqual(self.g.state.hints_used, 3)

    def test_all_keys_finish_the_game(self):
        events = []
        for key in list(self.g.state.keys):
            res = self.g.run(f"unlock {key}")
            events.append(res["events"]["level_changed"])
        self.assertTrue(self.g.finished)
        self.assertEqual(events, [True] * (len(LEVELS) - 1) + [False])
        self.assertIn("already escaped", self.g.run("help")["output"])

    def test_reset_keeps_progress_and_key(self):
        key = self.g.state.keys[0]
        self.g.run("hint")
        self.g.run("reset")
        self.assertEqual(self.g.state.hints_used, 1)
        self.assertEqual(self.g.state.keys[0], key)

    def test_export_restore_roundtrip(self):
        self.g.run("hint")
        self.g.run(f"unlock {self.g.state.keys[0]}")
        data = self.g.export()
        g2 = Game(saved=data)
        try:
            self.assertEqual(g2.state.keys, self.g.state.keys)
            self.assertEqual((g2.state.level_index, g2.state.hints_used), (1, 1))
            self.assertEqual(g2.snapshot()["level"], 2)
        finally:
            g2.close()

    def test_bad_saved_data_is_safe(self):
        for saved in (None, "x", {"keys": "x"}, {"keys": [1, 2, 3]}, {"keys": ["a"]}):
            g = Game(saved=saved)
            g.close()
        keys = ["KEY{a}", "KEY{b}", "KEY{c}"][:len(LEVELS)]
        g = Game(saved={"keys": keys, "level_index": 99, "stage_index": -5,
                        "hints_used": "many", "hints_this_stage": 50, "elapsed": -3})
        try:
            self.assertEqual(g.state.level_index, 0)
            self.assertEqual((g.state.stage_index, g.state.hints_used), (0, 0))
            self.assertEqual(g.state.keys, keys)
        finally:
            g.close()


class FailingCommandTests(unittest.TestCase):
    def setUp(self):
        self.g = Game(levels=[custom_level()])

    def tearDown(self):
        self.g.close()

    def test_command_error_shows_message_and_does_not_advance(self):
        res = self.g.run("boom")
        self.assertIn("nope, that failed", res["output"])
        self.assertEqual(self.g.state.stage_index, 0)
        self.assertFalse(res["events"]["stage_complete"])

    def test_success_advances(self):
        res = self.g.run("ok")
        self.assertTrue(res["events"]["stage_complete"])
        self.assertEqual(self.g.state.stage_index, 1)
        self.assertIn("Mission: second", res["output"])

    def test_crashing_command_is_contained(self):
        with self.assertLogs("engine", level="ERROR"):      # the crash is logged, not shown
            res = self.g.run("crash")
        self.assertIn("failed unexpectedly", res["output"])
        self.assertEqual(self.g.state.stage_index, 0)
        self.assertIn("fine", self.g.run("ok")["output"])      # game still works


if __name__ == "__main__":
    unittest.main()
