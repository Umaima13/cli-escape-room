"""Windows commands: dir, cd, type, findstr.  Owner: Kazim

These are Python simulations of cmd.exe; the host shell is never used.
Rules from docs/INTERFACE.md that this file follows:
  * every real path comes from ctx.resolve() (the cd guard) - never from a raw string
  * ctx.resolve() raises AccessDenied; it is NOT caught here, the shell prints "Access denied"
  * only `cd` changes ctx.cwd

Two Windows behaviours that sandbox.safe_resolve does not provide are handled here
by rewriting the typed text BEFORE it reaches ctx.resolve (the guard still checks the result):
  * Windows paths are case-insensitive but the host (Kali) is not -> _fix_case()
  * wildcards (*.log) are rejected by the guard inside a path -> the wildcard is split off the
    last component and matched here, against the folder that ctx.resolve() returned
"""
import fnmatch
import re
import time
import calendar
from pathlib import PurePosixPath

FREE_BYTES = "48,213,000,192"
HEADER = [" Volume in drive C has no label.", " Volume Serial Number is 4A2F-91CE", ""]
NOT_FOUND_PATH = "The system cannot find the path specified."
NOT_FOUND_FILE = "The system cannot find the file specified."


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _unquote(text):
    return text.replace('"', "")


def _is_switch(arg):
    """/b, /s, /c:"x" are switches; /etc/passwd is a path (and will hit the guard)."""
    return bool(re.fullmatch(r"/[A-Za-z0-9](:.*)?", arg))


def _has_wild(text):
    return "*" in text or "?" in text


def _wild_match(name, pattern):
    if pattern == "*.*":              # cmd.exe: *.* means "everything"
        pattern = "*"
    return fnmatch.fnmatchcase(name.lower(), pattern.lower())


def _fix_case(ctx, text):
    """Resolve each component before using it to inspect a directory."""
    t = _unquote(text).strip().replace("\\", "/")
    if t.startswith("/") and not t.startswith("//"):
        t = "C:" + t
    home = PurePosixPath(ctx.level.vhome).parts
    parts = PurePosixPath(t).parts if t else ()
    if t.startswith("//") or (len(t) > 1 and t[1] == ":" and
            tuple(p.lower() for p in parts[:len(home)]) != tuple(p.lower() for p in home)):
        ctx.resolve(t)  # raises AccessDenied for an outside absolute path
        return t
    if len(t) > 1 and t[1] == ":":
        rest, out = parts[len(home):], [ctx.level.vhome]
    else:
        rest, out = parts, []
    cur = ctx.resolve("/".join(out) or ".")
    for comp in rest:
        candidate = "/".join(out + [comp])
        # Validate before listing even when case correction is needed.
        target = ctx.resolve(candidate)
        if comp not in (".", "..") and cur.is_dir():
            found = next((c.name for c in cur.iterdir()
                          if c.name.lower() == comp.lower()), None)
            if found is not None:
                comp = found
                target = ctx.resolve("/".join(out + [comp]))
        out.append(comp)
        cur = target
    return "/".join(out) or "."


def _split_wild(text):
    """'logs\\*.log' -> ('logs\\', '*.log'); 'a.txt' -> ('a.txt', None)."""
    t = _unquote(text)
    cut = max(t.rfind("\\"), t.rfind("/"))
    last = t[cut + 1:]
    if _has_wild(last):
        return (t[:cut + 1] or "."), last
    return t, None


def _locate(ctx, text):
    """Resolve typed text -> (real path, wildcard or None). Wildcard matches inside real path."""
    base, pattern = _split_wild(text)
    return ctx.resolve(_fix_case(ctx, base)), pattern


def _vpath(ctx, real):
    """Real path -> the C:\\Users\\player\\... text the player should see."""
    rel = real.relative_to(ctx.jail).parts
    return ctx.level.vhome.replace("/", "\\") + "".join("\\" + p for p in rel)


def _children(ctx, folder):
    """Enumerate only guarded, non-link children; avoid recursive link cycles."""
    out = []
    for c in folder.iterdir():
        if c.is_symlink() or getattr(c, "is_junction", lambda: False)():
            continue
        target = ctx.resolve(_vpath(ctx, c))
        if target == c and (target.is_dir() or target.is_file()):
            out.append(target)
    return out


def _sorted(entries):
    return sorted(entries, key=lambda p: (not p.is_dir(), p.name.lower()))   # folders first


def _stamp(path):
    return time.strftime("%m/%d/%Y  %I:%M %p", time.gmtime(path.stat().st_mtime))


def _line(path, name=None):
    name = name or path.name
    if path.is_dir():
        return f"{_stamp(path)}    {'<DIR>':<14} {name}"
    return f"{_stamp(path)}    {path.stat().st_size:>14,} {name}"


# ---------------------------------------------------------------------------
# dir
# ---------------------------------------------------------------------------
def cmd_dir(ctx, args):
    bare = recurse = False
    paths = []
    for a in args:
        if _is_switch(a):
            sw = a[1:].lower()
            if sw == "b":
                bare = True
            elif sw == "s":
                recurse = True
            elif sw[0] == "a" or sw in ("w", "p", "q", "d", "l", "n", "o", "t", "x", "4"):
                pass                                   # accepted, no effect in the game
            else:
                return f'Invalid switch - "{a[1:]}".'
        else:
            paths.append(a)

    target, pattern = _locate(ctx, paths[0] if paths else ".")
    if not target.exists():
        return "File Not Found" if bare else "\n".join(
            HEADER + [f" Directory of {_vpath(ctx, ctx.cwd)}", "", "File Not Found"])

    if pattern is None and target.is_file():           # dir on one file
        if bare:
            return target.name
        return "\n".join(HEADER + [
            f" Directory of {_vpath(ctx, target.parent)}", "", _line(target),
            f"{1:>16} File(s){target.stat().st_size:>15,} bytes",
            f"{0:>16} Dir(s)  {FREE_BYTES} bytes free"])

    out = [] if bare else list(HEADER)
    totals = {"files": 0, "bytes": 0}
    shown = []

    def visit(folder):
        kids = _children(ctx, folder)
        if pattern:
            kids = [k for k in kids if _wild_match(k.name, pattern)]
        files = [k for k in kids if k.is_file()]
        dirs = len([k for k in kids if k.is_dir()])
        size = sum(k.stat().st_size for k in files)
        totals["files"] += len(files)
        totals["bytes"] += size
        if kids or (not pattern and not recurse):
            shown.append(folder)
            if bare:
                out.extend(_vpath(ctx, k) if recurse else k.name for k in _sorted(kids))
            else:
                if len(out) > len(HEADER):
                    out.append("")
                out.extend([f" Directory of {_vpath(ctx, folder)}", ""])
                if not pattern:
                    out.append(_line(folder, "."))
                    out.append(_line(folder if folder == ctx.jail else ctx.resolve(_vpath(ctx, folder.parent)), ".."))
                    dirs += 2
                out.extend(_line(k) for k in _sorted(kids))
                out.append(f"{len(files):>16} File(s){size:>15,} bytes")
                if not recurse:
                    out.append(f"{dirs:>16} Dir(s)  {FREE_BYTES} bytes free")
        if recurse:
            for k in _sorted(_children(ctx, folder)):
                if k.is_dir():
                    visit(k)

    visit(target)
    if not shown:
        return "File Not Found" if bare else "\n".join(
            HEADER + [f" Directory of {_vpath(ctx, target)}", "", "File Not Found"])
    if recurse and not bare:
        out += ["", "     Total Files Listed:",
                f"{totals['files']:>16} File(s){totals['bytes']:>15,} bytes",
                f"{0:>16} Dir(s)  {FREE_BYTES} bytes free"]
    return "\n".join(out)


# ---------------------------------------------------------------------------
# cd
# ---------------------------------------------------------------------------
def cmd_cd(ctx, args):
    rest = " ".join(args).strip()
    if re.match(r"(?i)^/d(\s|$)", rest):
        rest = rest[2:].strip()
    if not rest:
        return ctx.display_cwd()
    target = ctx.resolve(_fix_case(ctx, rest))
    if not target.exists():
        return NOT_FOUND_PATH
    if not target.is_dir():
        return "The directory name is invalid."
    ctx.cwd = target


# ---------------------------------------------------------------------------
# type
# ---------------------------------------------------------------------------
def cmd_type(ctx, args):
    names = [a for a in args if not _is_switch(a)]
    if not names:
        return "The syntax of the command is incorrect."
    targets = []
    for name in names:
        folder, pattern = _locate(ctx, name)
        if pattern:
            if not folder.is_dir():
                return NOT_FOUND_PATH
            targets += [k for k in _sorted(_children(ctx, folder))
                        if k.is_file() and _wild_match(k.name, pattern)]
        elif folder.is_dir():
            return "Access is denied."
        elif folder.is_file():
            targets.append(folder)
        else:
            return NOT_FOUND_FILE
    if not targets:
        return NOT_FOUND_FILE
    chunks = []
    for t in targets:
        if ctx.is_locked(t):
            chunks.append("Access is denied.")
            continue
        text = t.read_text(encoding="utf-8", errors="replace").rstrip("\n")
        chunks.append(f"\n{t.name}\n\n{text}" if len(targets) > 1 else text)
    return "\n".join(chunks)


# ---------------------------------------------------------------------------
# findstr
# ---------------------------------------------------------------------------
def _join_quoted(args):
    """shlex(posix=False) splits /c:"two words" in two; glue the pieces back together."""
    out, buf = [], None
    for a in args:
        if buf is not None:
            buf += " " + a
            if a.count('"') % 2 == 1:
                out.append(buf)
                buf = None
        elif a.count('"') % 2 == 1:
            buf = a
        else:
            out.append(a)
    if buf is not None:
        out.append(buf)
    return out


def _collect(ctx, spec, recurse):
    folder, pattern = _locate(ctx, spec)
    if not folder.exists():
        return None
    if pattern is None and folder.is_file():
        return [folder]
    pattern = pattern or "*"
    found = []

    def walk(f):
        for k in _sorted(_children(ctx, f)):
            if k.is_dir():
                if recurse:
                    walk(k)
            elif _wild_match(k.name, pattern):
                found.append(k)

    walk(folder)
    return found


def _relative(ctx, path):
    """Path as findstr prints it: relative to the current folder, with backslashes."""
    try:
        return "\\".join(path.relative_to(ctx.cwd).parts)
    except ValueError:
        return _vpath(ctx, path)


def cmd_findstr(ctx, args):
    ignore_case = recurse = numbers = names_only = False
    literal = None
    positional = []
    for a in _join_quoted(args):
        low = a.lower()
        if low.startswith("/c:"):
            literal = _unquote(a[3:])
        elif _is_switch(a):
            if low == "/i":
                ignore_case = True
            elif low == "/s":
                recurse = True
            elif low == "/n":
                numbers = True
            elif low == "/m":
                names_only = True
            else:
                return "FINDSTR: Bad command line"
        else:
            positional.append(a)

    if literal is not None:
        terms, specs = [literal], positional
    elif positional:
        terms, specs = _unquote(positional[0]).split(), positional[1:]
    else:
        return "FINDSTR: Bad command line"
    if not terms or not specs:
        return "FINDSTR: Bad command line"
    if ignore_case:
        terms = [t.lower() for t in terms]

    out, files = [], []
    for spec in specs:
        got = _collect(ctx, spec, recurse)
        if got is None or (not got and not _has_wild(spec)):
            out.append(f"FINDSTR: Cannot open {_unquote(spec)}")
            continue
        files += [g for g in got if g not in files]

    prefix = recurse or len(files) > 1
    for f in files:
        label = _relative(ctx, f)
        if ctx.is_locked(f):
            out.append(f"FINDSTR: Cannot open {label}: Access is denied.")
            continue
        hit = False
        for n, line in enumerate(f.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            hay = line.lower() if ignore_case else line
            if any(t in hay for t in terms):
                hit = True
                if names_only:
                    break
                text = f"{n}:{line}" if numbers else line
                out.append(f"{label}:{text}" if prefix else text)
        if names_only and hit:
            out.append(label)
    return "\n".join(out)


COMMANDS = {"dir": cmd_dir, "cd": cmd_cd, "type": cmd_type, "findstr": cmd_findstr}
