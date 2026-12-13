"""Game state and key generation.  Owner: Umaima"""
import secrets
import time
from dataclasses import dataclass, field


def fmt_time(seconds):
    """Seconds -> 'mm:ss'."""
    m, s = divmod(int(seconds), 60)
    return f"{m:02d}:{s:02d}"


def make_key():
    """Random key such as KEY{a8f3c2}, new at every game start."""
    return "KEY{" + secrets.token_hex(3) + "}"


@dataclass
class GameState:
    keys: list                       # one random key per level
    level_index: int = 0             # 0, 1, 2
    stage_index: int = 0             # current puzzle stage inside the level
    hints_used: int = 0              # total hints used
    hints_this_stage: int = 0        # 0..3, resets when stage changes
    hints_per_level: dict = field(default_factory=dict)   # {level_number: hints used}
    all_stages_done: bool = False    # every stage of the current level completed
    start_time: float = field(default_factory=time.time)
    locked_files: set = field(default_factory=set)   # used by the permission puzzle

    def elapsed(self):
        """Seconds since the game started."""
        return int(time.time() - self.start_time)
