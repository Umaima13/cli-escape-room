"""Game state and key generation.  Owner: Umaima"""
import secrets
import time
from dataclasses import dataclass, field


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
    start_time: float = field(default_factory=time.time)
    locked_files: set = field(default_factory=set)   # used by the permission puzzle

    def elapsed(self):
        """Seconds since the game started."""
        return int(time.time() - self.start_time)
