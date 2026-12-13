"""LevelConfig and the Stage mechanism.  Owner: Umaima

A level is a list of STAGES. Each stage has a mission text and a `done` condition.
After every successful command the shell builds an Event and asks the current stage
`done(event)`. When it returns True, the next stage starts (new mission, hint counter reset).
Hints for stage i of level n live in hints.HINTS[n][i] (exactly 3 each).
"""
from dataclasses import dataclass
from typing import Callable, Dict, List


@dataclass
class Event:
    ctx: object        # the Context (ctx.cwd, ctx.state, ...)
    name: str          # command that just ran (lower-case on the Windows level)
    args: list         # its arguments
    output: str        # the text it printed ("" if none)


@dataclass
class Stage:
    mission: str                    # shown by `mission` and when the stage starts
    done: Callable[[Event], bool]   # True when the player has completed this stage


# ---- ready-made conditions (combine or write your own: any function Event -> bool) ----
def ran(*names):
    """Stage done when one of these commands ran successfully."""
    return lambda ev: ev.name in names


def ran_with(name, text):
    """Stage done when `name` ran with an argument containing `text` (e.g. ls with -la)."""
    return lambda ev: ev.name == name and any(text.lower() in a.lower() for a in ev.args)


def cwd_is(folder):
    """Stage done when the player is standing in a folder with this name."""
    return lambda ev: ev.ctx.cwd.name.lower() == folder.lower()


def shows_key():
    """Stage done when the current level's secret key was printed on screen."""
    return lambda ev: ev.ctx.state.keys[ev.ctx.state.level_index] in ev.output


@dataclass
class LevelConfig:
    number: int
    name: str
    prompt_fmt: str              # uses {cwd}
    vhome: str                   # home folder the player sees
    home: str                    # same folder, relative to the level root (real files)
    windows: bool                # Windows level? (case-insensitive, backslashes)
    error_fmt: str               # uses {cmd}
    commands: Dict[str, Callable]
    stages: List[Stage]          # puzzle steps, in order
    build: Callable              # build(level_root, key) -> optional list of locked files
