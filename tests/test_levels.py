"""Checks every level file follows the team rules. Run this before every pull request."""
import unittest

from hints import DEBRIEFS, HINTS
from levels import LEVELS
from sandbox import Sandbox
from state import make_key


class LevelRules(unittest.TestCase):
    def test_each_level_is_complete(self):
        for lv in LEVELS:
            with self.subTest(level=lv.number):
                self.assertTrue(lv.stages, "level needs at least one stage")
                self.assertTrue(lv.commands, "level needs commands")
                self.assertIn(lv.number, DEBRIEFS)
                self.assertEqual(len(HINTS[lv.number]), len(lv.stages),
                                 "need one hint set per stage")

    def test_three_hints_per_stage(self):
        for n, stages in HINTS.items():
            for i, hints in enumerate(stages):
                with self.subTest(level=n, stage=i):
                    self.assertEqual(len(hints), 3)
                    self.assertTrue(all(isinstance(h, str) and h.strip() for h in hints))

    def test_key_is_written_into_a_file(self):
        for lv in LEVELS:
            with self.subTest(level=lv.number):
                sb = Sandbox()
                try:
                    key = make_key()
                    jail, _ = sb.build_level(lv, key)
                    texts = [p.read_text(encoding="utf-8", errors="ignore")
                             for p in jail.rglob("*") if p.is_file()]
                    self.assertTrue(any(key in t for t in texts))
                finally:
                    sb.cleanup()

    def test_rebuild_gives_same_files(self):
        for lv in LEVELS:
            with self.subTest(level=lv.number):
                sb = Sandbox()
                try:
                    key = make_key()
                    jail, _ = sb.build_level(lv, key)
                    before = sorted(str(p.relative_to(jail)) for p in jail.rglob("*"))
                    jail2, _ = sb.build_level(lv, key)
                    after = sorted(str(p.relative_to(jail2)) for p in jail2.rglob("*"))
                    self.assertEqual(before, after)
                finally:
                    sb.cleanup()


if __name__ == "__main__":
    unittest.main()
