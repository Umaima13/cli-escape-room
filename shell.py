"""The custom shell: input loop, dispatcher, stages, meta-commands.  Owner: Umaima

Order for every typed line:
  meta-command? -> allowed in this OS? -> run (guard inside ctx.resolve) -> stage check
"""
import cmd
import shlex

from commands import CommandError, NotImplementedCommand
from hints import DEBRIEFS, HINTS
from levels.base import Event
from sandbox import AccessDenied
from state import fmt_time


class EscapeShell(cmd.Cmd):
    use_rawinput = True

    def __init__(self, ctx, sandbox, levels):
        super().__init__()
        self.ctx, self.sandbox, self.levels = ctx, sandbox, levels
        self.load_level(ctx.state.level_index)

    # ---------- level handling ----------
    def load_level(self, index):
        """Build the level's files (same key every time) and move the player in."""
        level = self.levels[index]
        jail, locked = self.sandbox.build_level(level, self.ctx.state.keys[index])
        self.ctx.state.locked_files.clear()
        self.ctx.state.locked_files.update(str(p) for p in locked)
        self.ctx.set_level(level, jail)
        self.prompt = self.ctx.prompt()

    def current_stage(self):
        return self.ctx.level.stages[self.ctx.state.stage_index]

    def start(self):
        level = self.ctx.level
        self.intro = (f"=== CLI Escape Room ===\nLevel {level.number}: {level.name}\n"
                      f"Mission: {self.current_stage().mission}\n"
                      f"Type 'help' for game commands.\n")
        self.cmdloop()

    # ---------- dispatcher ----------
    def emptyline(self):
        print("Please type a command. Try 'mission' or 'hint'.")

    def default(self, line):
        level = self.ctx.level
        try:
            tokens = shlex.split(line, posix=not level.windows)
        except ValueError:
            print("Invalid command syntax.")
            return
        if not tokens:
            return
        name = tokens[0].lower() if level.windows else tokens[0]
        handler = level.commands.get(name)
        if handler is None:                       # wrong OS or unknown command
            print(level.error_fmt.format(cmd=tokens[0]))
            return
        try:
            out = handler(self.ctx, tokens[1:])
        except AccessDenied:
            print("Access denied")
            return
        except NotImplementedCommand as e:        # placeholder: no progress
            print(e)
            return
        except CommandError as e:                 # command failed: show message, no progress
            print(e)
            return
        if out:
            print(out)
        self.check_stage(name, tokens[1:], out or "")

    def check_stage(self, name, args, output):
        """After a successful command: did the player finish the current stage?"""
        s, level = self.ctx.state, self.ctx.level
        if s.all_stages_done:
            return
        if not self.current_stage().done(Event(self.ctx, name, args, output)):
            return
        total = len(level.stages)
        print(f"\n[Stage {s.stage_index + 1}/{total} complete]")
        if s.stage_index + 1 < total:
            s.stage_index += 1
            s.hints_this_stage = 0               # hint counter starts again
            print(f"Mission: {self.current_stage().mission}")
        else:
            s.all_stages_done = True

    def postcmd(self, stop, line):
        self.prompt = self.ctx.prompt()
        return stop

    # ---------- meta-commands ----------
    def do_help(self, arg):
        print("Game commands: hint, mission, status, reset, unlock <key>, exit")
        print("Commands in this level: " + ", ".join(sorted(self.ctx.level.commands)))

    def do_mission(self, arg):
        print(self.current_stage().mission)

    def do_hint(self, arg):
        s, level = self.ctx.state, self.ctx.level
        if s.hints_this_stage >= 3:
            print("No more hints for this stage.")
            return
        if s.stage_index >= len(HINTS[level.number]):
          print("No hints available for this stage.")
          return

        text = HINTS[level.number][s.stage_index][s.hints_this_stage]
        s.hints_this_stage += 1
        s.hints_used += 1
        s.hints_per_level[level.number] = s.hints_per_level.get(level.number, 0) + 1
        print(f"Hint {s.hints_this_stage}/3: {text}")

    def do_status(self, arg):
        s, level = self.ctx.state, self.ctx.level
        done = " (all done)" if s.all_stages_done else ""
        print(f"Level {level.number}/{len(self.levels)}: {level.name}")
        print(f"Stage {s.stage_index + 1}/{len(level.stages)}{done}")
        print(f"Elapsed time: {fmt_time(s.elapsed())}")
        print(f"Hints used: {s.hints_used} (this level: {s.hints_per_level.get(level.number, 0)})")

    def do_reset(self, arg):
        """Restore the level's files. Stage progress and hints used are kept."""
        self.load_level(self.ctx.state.level_index)
        print("Level restored to its original state.")

    def do_unlock(self, arg):
        s, level = self.ctx.state, self.ctx.level
        key = arg.strip()
        if not key:
            print("Usage: unlock <key>")
            return
        if key != s.keys[s.level_index]:
            print("Incorrect key.")
            return
        print("Correct Key!")
        print(f"Level {level.number} Completed Successfully!")
        print(DEBRIEFS[level.number])
        if s.level_index + 1 >= len(self.levels):
            print("\nCongratulations, you escaped all three operating systems!")
            print(f"Total time: {fmt_time(s.elapsed())}   Hints used: {s.hints_used}")
            return True
        print("Next Level Unlocked!")
        s.level_index += 1
        s.stage_index = 0
        s.hints_this_stage = 0
        s.all_stages_done = False
        self.load_level(s.level_index)
        nxt = self.ctx.level
        print(f"\nLevel {nxt.number}: {nxt.name}\nMission: {self.current_stage().mission}")

    def do_exit(self, arg):
        print("Goodbye!")
        return True

    do_quit = do_exit

    def do_EOF(self, arg):
        print()
        return True
