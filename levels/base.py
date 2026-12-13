"""LevelConfig: the static description every level file must provide."""
from dataclasses import dataclass
from typing import Callable, Dict, List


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
    missions: List[str]          # one objective per stage
    build: Callable              # build(level_root, key): writes the level's files
