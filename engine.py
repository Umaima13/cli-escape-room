"""Game engine: one Game object = one player's session.  Owner: Umaima

No print(), no input(): run(line) RETURNS the text, so the web app (and any other front end)
can use it. Same rules as shell.py: meta-command -> allowed in this OS? -> run -> stage check.
"""
import logging
import shlex
import time

import commands as _commands
from commands import NotImplementedCommand
from context import Context
from hints import DEBRIEFS, HINTS
from levels import LEVELS
from levels.base import Event
from sandbox import AccessDenied, Sandbox
from state import GameState, fmt_time, make_key

log = logging.getLogger(__name__)


class _Unused(Exception):
    pass


# commands/__init__.py defines CommandError; fall back safely if an old copy is still in use
CommandError = getattr(_commands, "CommandError", _Unused)


def _int_in(saved, name, default, lo, hi):
    v = saved.get(name, default)
    ok = isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi
    return v if ok else default


class Game:
    def __init__(self, levels=None, saved=None, sandbox=None):
        self.levels = list(levels or LEVELS)
        self.sandbox = sandbox or Sandbox()
        self.finished = False
        try:
            keys = None
            if (isinstance(saved, dict) and isinstance(saved.get("keys"), list)
                    and len(saved["keys"]) == len(self.levels)
                    and all(isinstance(k, str) for k in saved["keys"])):
                keys = saved["keys"]
            else:
                saved = None
            self.state = GameState(keys=keys or [make_key() for _ in self.levels])
            self.ctx = Context(self.state)
            if saved:
                self._restore(saved)
            self._load_level(self.state.level_index)
        except Exception:
            self.sandbox.cleanup()
            raise
        self._out = []
        self._events = {}

    # ---------- save / restore ----------
    def export(self):
        """Plain dict (JSON-friendly) that can rebuild this game later."""
        s = self.state
        return {"keys": list(s.keys), "level_index": s.level_index, "stage_index": s.stage_index,
                "all_stages_done": s.all_stages_done, "hints_used": s.hints_used,
                "hints_this_stage": s.hints_this_stage,
                "hints_per_level": {str(k): v for k, v in s.hints_per_level.items()},
                "elapsed": s.elapsed(), "finished": self.finished}

    def _restore(self, saved):
        s = self.state
        s.level_index = _int_in(saved, "level_index", 0, 0, len(self.levels) - 1)
        stages = len(self.levels[s.level_index].stages)
        s.stage_index = _int_in(saved, "stage_index", 0, 0, stages - 1)
        s.hints_used = _int_in(saved, "hints_used", 0, 0, 10 ** 6)
        s.hints_this_stage = _int_in(saved, "hints_this_stage", 0, 0, 3)
        s.all_stages_done = bool(saved.get("all_stages_done"))
        per = saved.get("hints_per_level")
        if isinstance(per, dict):
            s.hints_per_level = {int(k): v for k, v in per.items()
                                 if str(k).isdigit() and isinstance(v, int) and v >= 0}
        s.start_time = time.time() - _int_in(saved, "elapsed", 0, 0, 10 ** 7)
        self.finished = bool(saved.get("finished"))

    # ---------- levels ----------
    def _load_level(self, index):
        """Build the level's files (same key every time) and move the player in."""
        level = self.levels[index]
        jail, locked = self.sandbox.build_level(level, self.state.keys[index])
        self.state.locked_files.clear()
        self.state.locked_files.update(str(p) for p in locked)
        self.ctx.set_level(level, jail)

    def _stage(self):
        return self.ctx.level.stages[self.state.stage_index]

    def close(self):
        """Delete this player's temporary sandbox."""
        self.sandbox.cleanup()

    # ---------- what the front end reads ----------
    def prompt(self):
        return self.ctx.prompt()

    def intro(self):
        lv = self.ctx.level
        return (f"=== CLI Escape Room ===\nLevel {lv.number}: {lv.name}\n"
                f"Mission: {self._stage().mission}\nType 'help' for game commands.")

    def snapshot(self):
        s, lv = self.state, self.ctx.level
        return {"level": lv.number, "level_name": lv.name, "level_count": len(self.levels),
                "mission": self._stage().mission, "stage": s.stage_index + 1,
                "stage_count": len(lv.stages), "stages_done": s.all_stages_done,
                "hints_used": s.hints_used, "hints_this_level": s.hints_per_level.get(lv.number, 0),
                "elapsed": s.elapsed(), "finished": self.finished}

    # ---------- running a line ----------
    def _say(self, text):
        self._out.append(str(text))

    def run(self, line):
        """Run one typed line. Returns {"output", "prompt", "state", "events"}."""
        self._out = []
        self._events = {"stage_complete": False, "level_changed": False}
        if self.finished:
            self._say("You already escaped all three operating systems!")
        else:
            try:
                self._dispatch(line)
            except Exception:                      # a bug in someone's command must not crash the server
                log.exception("command crashed: %r", line)
                self._say("That command failed unexpectedly. Try again, or type 'reset'.")
        return {"output": "\n".join(self._out), "prompt": self.prompt(),
                "state": self.snapshot(), "events": self._events}

    def _dispatch(self, line):
        line = line.strip()
        if not line:
            self._say("Please type a command. Try 'mission' or 'hint'.")
            return
        word, _, rest = line.partition(" ")
        meta = {"help": self._help, "mission": self._mission, "hint": self._hint,
                "status": self._status, "reset": self._reset, "unlock": self._unlock,
                "exit": self._exit, "quit": self._exit}.get(word.lower())
        if meta:
            meta(rest.strip())
            return
        level = self.ctx.level
        try:
            tokens = shlex.split(line, posix=not level.windows)
        except ValueError:
            self._say("Invalid command syntax.")
            return
        if not tokens:
            return
        name = tokens[0].lower() if level.windows else tokens[0]
        handler = level.commands.get(name)
        if handler is None:                        # wrong OS or unknown command
            self._say(level.error_fmt.format(cmd=tokens[0]))
            return
        try:
            out = handler(self.ctx, tokens[1:])
        except AccessDenied:
            self._say("Access denied")
            return
        except NotImplementedCommand as e:         # placeholder: no progress
            self._say(e)
            return
        except CommandError as e:                  # failed command: no progress
            self._say(e)
            return
        if out:
            self._say(out)
        self._check_stage(name, tokens[1:], out or "")

    def _check_stage(self, name, args, output):
        s, level = self.state, self.ctx.level
        if s.all_stages_done:
            return
        if not self._stage().done(Event(self.ctx, name, args, output)):
            return
        total = len(level.stages)
        self._events["stage_complete"] = True
        self._say(f"\n[Stage {s.stage_index + 1}/{total} complete]")
        if s.stage_index + 1 < total:
            s.stage_index += 1
            s.hints_this_stage = 0
            self._say(f"Mission: {self._stage().mission}")
        else:
            s.all_stages_done = True

    # ---------- meta-commands ----------
    def _help(self, arg):
        self._say("Game commands: hint, mission, status, reset, unlock <key>")
        self._say("Commands in this level: " + ", ".join(sorted(self.ctx.level.commands)))

    def _mission(self, arg):
        self._say(self._stage().mission)

    def _hint(self, arg):
        s, level = self.state, self.ctx.level
        if s.hints_this_stage >= 3:
            self._say("No more hints for this stage.")
            return
        text = HINTS[level.number][s.stage_index][s.hints_this_stage]
        s.hints_this_stage += 1
        s.hints_used += 1
        s.hints_per_level[level.number] = s.hints_per_level.get(level.number, 0) + 1
        self._say(f"Hint {s.hints_this_stage}/3: {text}")

    def _status(self, arg):
        s, level = self.state, self.ctx.level
        done = " (all done)" if s.all_stages_done else ""
        self._say(f"Level {level.number}/{len(self.levels)}: {level.name}")
        self._say(f"Stage {s.stage_index + 1}/{len(level.stages)}{done}")
        self._say(f"Elapsed time: {fmt_time(s.elapsed())}")
        self._say(f"Hints used: {s.hints_used} (this level: {s.hints_per_level.get(level.number, 0)})")

    def _reset(self, arg):
        """Restore the level's files. Stage progress and hints used are kept."""
        self._load_level(self.state.level_index)
        self._say("Level restored to its original state.")

    def _unlock(self, arg):
        s, level = self.state, self.ctx.level
        if not arg:
            self._say("Usage: unlock <key>")
            return
        if arg != s.keys[s.level_index]:
            self._say("Incorrect key.")
            return
        self._say("Correct Key!")
        self._say(f"Level {level.number} Completed Successfully!")
        self._say(DEBRIEFS[level.number])
        if s.level_index + 1 >= len(self.levels):
            self._say("\nCongratulations, you escaped all three operating systems!")
            self._say(f"Total time: {fmt_time(s.elapsed())}   Hints used: {s.hints_used}")
            self.finished = True
            return
        self._say("Next Level Unlocked!")
        s.level_index += 1
        s.stage_index = 0
        s.hints_this_stage = 0
        s.all_stages_done = False
        self._load_level(s.level_index)
        self._events["level_changed"] = True
        nxt = self.ctx.level
        self._say(f"\nLevel {nxt.number}: {nxt.name}\nMission: {self._stage().mission}")

    def _exit(self, arg):
        self._say("Your progress is saved automatically. Use Logout when you are done.")
