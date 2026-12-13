"""Temporary sandbox and the cd path guard.  Owner: Abdullah

safe_resolve() is called for EVERY path a command receives (not only cd).
Rule: resolve first, check second.
"""
import shutil
import tempfile
from pathlib import Path, PurePosixPath


class AccessDenied(Exception):
    """Raised when a path would leave the jail."""


class Sandbox:
    def __init__(self):
        # resolve() once so symlinked temp roots (e.g. macOS /tmp) still compare correctly
        self.root = Path(tempfile.mkdtemp(prefix="escape_")).resolve()

    def build_level(self, level, key):
        """Delete the level folder (if any) and build it again with the SAME key.
        Used at level start AND by reset. Returns (jail, locked_paths)."""
        level_root = self.root / f"level{level.number}"
        if level_root.exists():
            shutil.rmtree(level_root)
        level_root.mkdir()
        locked = level.build(level_root, key) or []     # build may return locked files
        return (level_root / level.home).resolve(), [p.resolve() for p in locked]

    def cleanup(self):
        shutil.rmtree(self.root, ignore_errors=True)


def safe_resolve(jail: Path, cwd: Path, user_path: str,
                 vhome: str, windows: bool = False) -> Path:
    """Return the real path for user_path, or raise AccessDenied.

    jail   : real folder the player can never leave (already resolved)
    cwd    : player's current real folder (inside jail)
    vhome  : home folder the player sees, e.g. "/home/player" or "C:/Users/player"
    """
    p = user_path.strip().strip('"')
    if windows:
        p = p.replace("\\", "/")
    if p == "~" or p.startswith("~/"):
        p = vhome + p[1:]

    is_abs = p.startswith("/") or (len(p) > 1 and p[1] == ":")
    if is_abs:
        a, h = PurePosixPath(p), PurePosixPath(vhome)
        if windows:   # Windows paths are case-insensitive
            ca, ch = PurePosixPath(p.lower()), PurePosixPath(vhome.lower())
        else:
            ca, ch = a, h
        if not ca.is_relative_to(ch):          # outside the virtual home
            raise AccessDenied(user_path)
        candidate = jail.joinpath(*a.parts[len(h.parts):])
    else:
        candidate = cwd / p

    target = candidate.resolve()               # removes "..", "." and symlinks
    if target != jail and jail not in target.parents:
        raise AccessDenied(user_path)
    return target
