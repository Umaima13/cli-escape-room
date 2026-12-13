"""Level 1: Windows.  Owner: Kazim
Placeholder content - add decoy logs, more stages, etc.
"""
from levels.base import LevelConfig
from commands.windows_cmds import COMMANDS


def build(root, key):
    home = root / "Users" / "player"
    (home / "logs").mkdir(parents=True)
    (home / "clue.txt").write_text(f"Secret Key: {key}\n", encoding="utf-8")
    (home / "notes.txt").write_text("Nothing useful here.\n", encoding="utf-8")
    (home / "logs" / "log1.txt").write_text("boot ok\n", encoding="utf-8")


LEVEL = LevelConfig(
    number=1, name="Windows",
    prompt_fmt="{cwd}> ", vhome="C:/Users/player", home="Users/player", windows=True,
    error_fmt=("'{cmd}' is not recognized as an internal or external command,\n"
               "operable program or batch file."),
    commands=COMMANDS,
    missions=["Find the secret key on this Windows machine, then type: unlock <key>"],
    build=build,
)
