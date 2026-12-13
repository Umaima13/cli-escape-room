"""Level 2: Linux.  Owner: Arhama
Placeholder content - add the hidden-file and locked-file puzzle stages.
"""
from levels.base import LevelConfig, Stage, shows_key
from commands.unix_cmds import COMMANDS


def build(root, key):
    home = root / "home" / "player"
    (home / "documents").mkdir(parents=True)
    (home / ".secret.txt").write_text(f"Secret Key: {key}\n", encoding="utf-8")
    (home / "notes.txt").write_text("Nothing useful here.\n", encoding="utf-8")


LEVEL = LevelConfig(
    number=2, name="Linux",
    prompt_fmt="player@linux:{cwd}$ ", vhome="/home/player", home="home/player", windows=False,
    error_fmt="bash: {cmd}: command not found",
    commands=COMMANDS,
    stages=[
        Stage("Find the hidden secret key on this Linux machine, then type: unlock <key>", shows_key()),
    ],
    build=build,
)
