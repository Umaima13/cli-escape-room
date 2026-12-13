"""Application-level filesystem sandbox and path guard. Owner: Muhammad Qas.

Every command must resolve paths through Context.resolve before filesystem use.
This module does not execute host commands or provide kernel-level isolation.
"""
import os
import shutil
import tempfile
from pathlib import Path, PurePosixPath


class AccessDenied(Exception):
    """Raised for paths that cannot safely be used inside the jail."""


_WINDOWS_DEVICES = {"CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"} | {
    prefix + digit for prefix in ("COM", "LPT") for digit in "123456789\u00b9\u00b2\u00b3"
}


def _inside(path, root):
    return path == root or root in path.parents


def _resolve(path, *, must_exist=False):
    # Strict first: Python 3.13's non-strict resolve can leave symlink loops
    # unresolved. Missing files are valid command operands (e.g. file not found).
    try:
        try:
            return path.resolve(strict=True)
        except FileNotFoundError:
            if must_exist:
                raise
            return path.resolve(strict=False)
    except (OSError, RuntimeError, ValueError) as exc:
        raise AccessDenied("Invalid or inaccessible path") from exc


def _validate_parts(parts, windows):
    for part in parts:
        if part in ("", ".", ".."):
            continue
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in part):
            raise AccessDenied("Invalid path character")
        if windows or os.name == "nt":
            if (any(ch in '<>:"|?*\\' for ch in part)
                    or part.endswith((".", " "))
                    or part.split(".", 1)[0].rstrip(" ").upper() in _WINDOWS_DEVICES):
                raise AccessDenied("Unsafe Windows path component")


class Sandbox:
    def __init__(self):
        self.root = Path(tempfile.mkdtemp(prefix="escape_")).resolve()

    def build_level(self, level, key):
        """Rebuild one level using the same key; return (jail, locked_paths)."""
        if type(level.number) is not int or level.number < 1:
            raise AccessDenied("Invalid level number")
        if not isinstance(level.home, str):
            raise AccessDenied("Invalid level home")
        home = PurePosixPath(level.home)
        if home.is_absolute() or not home.parts or ".." in home.parts:
            raise AccessDenied("Invalid level home")
        _validate_parts(home.parts, True)
        if _resolve(self.root, must_exist=True) != self.root or not self.root.is_dir():
            raise AccessDenied("Invalid sandbox root")
        level_root = self.root / f"level{level.number}"
        # Reject a substituted level folder rather than operating on its target.
        if level_root.is_symlink() or _resolve(level_root) != level_root:
            raise AccessDenied("Invalid level root")
        if level_root.exists():
            if not level_root.is_dir():
                raise AccessDenied("Invalid level root")
            shutil.rmtree(level_root)
        level_root.mkdir()
        locked = level.build(level_root, key) or []
        if _resolve(level_root, must_exist=True) != level_root or not level_root.is_dir():
            raise AccessDenied("Invalid level root after build")
        jail = _resolve(level_root.joinpath(*home.parts), must_exist=True)
        if jail == level_root or not _inside(jail, level_root) or not jail.is_dir():
            raise AccessDenied("Level home must be inside its level")
        locked_paths = []
        for path in locked:
            if not isinstance(path, Path) or not path.is_absolute():
                raise AccessDenied("Invalid locked file path")
            target = _resolve(path, must_exist=True)
            if not _inside(target, jail) or not target.is_file():
                raise AccessDenied("Locked file must be inside its jail")
            locked_paths.append(target)
        return jail, locked_paths

    def cleanup(self):
        """Best-effort removal of the temporary game tree (safe to repeat)."""
        shutil.rmtree(self.root, ignore_errors=True)


def safe_resolve(jail: Path, cwd: Path, user_path: str,
                 vhome: str, windows: bool = False) -> Path:
    """Map a virtual path into the jail, or raise AccessDenied.

    Windows mode accepts backslashes and case-insensitive virtual home prefixes.
    The returned path must remain within the real, resolved jail.
    """
    if not isinstance(user_path, str) or not user_path:
        raise AccessDenied("Invalid path")
    if not jail.is_absolute() or _resolve(jail, must_exist=True) != jail or not jail.is_dir():
        raise AccessDenied("Invalid jail")
    if not cwd.is_absolute() or not _inside(cwd, jail):
        raise AccessDenied("Invalid working directory")
    cwd = _resolve(cwd, must_exist=True)
    if not _inside(cwd, jail) or not cwd.is_dir():
        raise AccessDenied("Invalid working directory")

    p = user_path
    if len(p) >= 2 and p[0] == p[-1] == '"':
        p = p[1:-1]
    if not p or any(ord(ch) < 32 or ord(ch) == 127 for ch in p):
        raise AccessDenied("Invalid path")
    if windows:
        p = p.replace("\\", "/")
    if p == "~" or p.startswith("~/"):
        p = vhome + p[1:]

    is_abs = p.startswith("/") or (len(p) > 1 and p[1] == ":")
    if is_abs:
        a, h = PurePosixPath(p), PurePosixPath(vhome)
        ap, hp = a.parts, h.parts
        prefix = ap[:len(hp)]
        if windows:
            matches = tuple(x.lower() for x in prefix) == tuple(x.lower() for x in hp)
        else:
            matches = prefix == hp
        if not matches:
            raise AccessDenied(user_path)
        parts = ap[len(hp):]
        base = jail
    else:
        parts = PurePosixPath(p).parts
        base = cwd
    _validate_parts(parts, windows)
    target = _resolve(base.joinpath(*parts))
    if not _inside(target, jail):
        raise AccessDenied(user_path)
    _validate_parts(target.relative_to(jail).parts, windows)
    return target
