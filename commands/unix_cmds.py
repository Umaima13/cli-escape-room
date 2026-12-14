"""Unix commands shared by Linux and macOS: pwd, ls, cd, cat, grep, find, chmod.  Owner: Arhama

Simulated in Python; the host shell is never used.  Follows docs/INTERFACE.md:
every real path comes from ctx.resolve() and AccessDenied is not caught here.

The shell does no globbing and has no pipes, so `*.log` style arguments are expanded
here (_expand), against the folder that ctx.resolve() returned.

Permission puzzle: a "locked" file (state.locked_files) behaves like mode 000.
cat/grep print "Permission denied" for it, `ls -l` shows ----------, and
`chmod +r file` removes it from the locked set (real chmod bits are ignored when the
game runs as root, which is common on Kali).
"""
import calendar
import fnmatch
import re
import time
from pathlib import PurePosixPath


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _mac(ctx):
    return ctx.level.name == "macOS"


def _vpath(ctx, real):
    rel = real.relative_to(ctx.jail).parts
    return str(PurePosixPath(ctx.level.vhome).joinpath(*rel))


def _expand(ctx, arg):
    """Shell-style globbing for the last path part. Returns [(text, real path or None)]."""
    if not any(c in arg for c in "*?["):
        return [(arg, ctx.resolve(arg))]
    cut = arg.rfind("/")
    dirpart, pat = arg[:cut + 1], arg[cut + 1:]
    folder = ctx.resolve(dirpart or ".")
    if not folder.is_dir():
        return [(arg, None)]
    names = sorted(c.name for c in _children(ctx, folder)
                   if fnmatch.fnmatchcase(c.name, pat)
                   and (pat.startswith(".") or not c.name.startswith(".")))
    if not names:
        return [(arg, None)]                       # unmatched glob stays literal, like bash
    return [(dirpart + n, ctx.resolve(dirpart + n)) for n in names]


def _children(ctx, folder):
    children = []
    for entry in folder.iterdir():
        if entry.is_symlink() or getattr(entry, "is_junction", lambda: False)():
            continue
        target = ctx.resolve(_vpath(ctx, entry))
        if target == entry and (target.is_file() or target.is_dir()):
            children.append(target)
    return sorted(children, key=lambda p: p.name)


def _read(path):
    return path.read_text(encoding="utf-8", errors="replace")


# ---------------------------------------------------------------------------
# pwd, cd
# ---------------------------------------------------------------------------
def cmd_pwd(ctx, args):
    return _vpath(ctx, ctx.cwd)


def cmd_cd(ctx, args):
    if len(args) > 1:
        return "bash: cd: too many arguments" if not _mac(ctx) else "cd: too many arguments"
    where = args[0] if args else "~"
    if where == "-":
        old = getattr(ctx, "oldpwd", None)
        if old is None or not (old == ctx.jail or ctx.jail in old.parents):
            return "bash: cd: OLDPWD not set" if not _mac(ctx) else "cd: no such file or directory: -"
        target = ctx.resolve(_vpath(ctx, old))
    else:
        target = ctx.resolve(where)
    if not target.exists():
        return (f"cd: no such file or directory: {where}" if _mac(ctx)
                else f"bash: cd: {where}: No such file or directory")
    if not target.is_dir():
        return (f"cd: not a directory: {where}" if _mac(ctx)
                else f"bash: cd: {where}: Not a directory")
    ctx.oldpwd = ctx.cwd
    ctx.cwd = target
    return _vpath(ctx, target) if where == "-" else None


# ---------------------------------------------------------------------------
# ls
# ---------------------------------------------------------------------------
_LS_FLAGS = "alA1hFtrSR"


def _perms(ctx, p, is_dotdir=False):
    if p.is_dir():
        hidden = p.name.startswith(".") and p.name not in (".", "..") and not is_dotdir
        return "drwx------" if hidden else "drwxr-xr-x"
    if ctx.is_locked(p):
        return "----------"
    return "-rw-r--r--"


def _long_line(ctx, p, shown_name, owner, group):
    st = p.stat()
    t = time.gmtime(st.st_mtime)
    size = 4096 if p.is_dir() else st.st_size
    links = 2 + sum(1 for c in _children(ctx, p) if c.is_dir()) if p.is_dir() else 1
    date = f"{time.strftime('%b', t)} {t.tm_mday:2d} {t.tm_hour:02d}:{t.tm_min:02d}"
    return (f"{_perms(ctx, p)} {links:>2} {owner:<6} {group:<6} {size:>5} {date} {shown_name}")


def _columns(names, width=80):
    lines, cur = [], ""
    for n in names:
        if cur and len(cur) + 2 + len(n) > width:
            lines.append(cur)
            cur = n
        else:
            cur = f"{cur}  {n}" if cur else n
    if cur:
        lines.append(cur)
    return "\n".join(lines)


def _blocks(p):
    return 4 if p.is_dir() else ((p.stat().st_size + 4095) // 4096) * 4


def cmd_ls(ctx, args):
    flags, targets = set(), []
    for a in args:
        if a.startswith("--"):
            return f"ls: unrecognized option '{a}'\nTry 'ls --help' for more information."
        if a.startswith("-") and len(a) > 1:
            for ch in a[1:]:
                if ch not in _LS_FLAGS:
                    return f"ls: invalid option -- '{ch}'\nTry 'ls --help' for more information."
                flags.add(ch)
        else:
            targets.append(a)
    group = "staff" if _mac(ctx) else "player"
    errors, blocks = [], []

    def owner_of(p):
        return ("root", "root" if not _mac(ctx) else "wheel") if p == ctx.jail.parent \
            else ("player", group)

    def render(folder_entries, long_fmt):
        """folder_entries: [(shown name, real path)] -> text"""
        if long_fmt:
            total = sum(_blocks(p) for _, p in folder_entries)
            rows = [_long_line(ctx, p, n, *(("root", "wheel" if _mac(ctx) else "root") if n == ".." and p == ctx.jail else owner_of(p))) for n, p in folder_entries]
            return "\n".join([f"total {total}"] + rows)
        names = [n for n, _ in folder_entries]
        return "\n".join(names) if "1" in flags else _columns(names)

    long_fmt = "l" in flags
    items = []
    for t in (targets or ["."]):
        for text, real in _expand(ctx, t):
            if real is None or not real.exists():
                errors.append(f"ls: cannot access '{text}': No such file or directory")
            else:
                items.append((text, real))

    files = [(t, r) for t, r in items if not r.is_dir()]
    dirs = [(t, r) for t, r in items if r.is_dir()]
    if files:
        rows = [_long_line(ctx, r, t, *owner_of(r)) for t, r in files] if long_fmt else None
        blocks.append("\n".join(rows) if rows else
                      ("\n".join(t for t, _ in files) if "1" in flags else _columns([t for t, _ in files])))
    for text, folder in dirs:
        entries = _children(ctx, folder)
        if "a" not in flags and "A" not in flags:
            entries = [e for e in entries if not e.name.startswith(".")]
        entries = sorted(entries, key=lambda p: p.name.lower() if "a" not in flags else p.name)
        listed = [(e.name, e) for e in entries]
        if "a" in flags:
            parent = folder if folder == ctx.jail else ctx.resolve(_vpath(ctx, folder.parent))
            listed = [(".", folder), ("..", parent)] + listed
        if "F" in flags:
            listed = [(n + ("/" if p.is_dir() and n not in (".", "..") else ""), p) for n, p in listed]
        body = render(listed, long_fmt)
        head = f"{text}:\n" if len(items) > 1 else ""
        blocks.append(head + body if body else head.rstrip("\n"))
    out = errors + [b for b in blocks if b]
    return "\n\n".join(out) if len(items) > 1 and not errors else "\n".join(out)


# ---------------------------------------------------------------------------
# cat
# ---------------------------------------------------------------------------
def cmd_cat(ctx, args):
    number = False
    names = []
    for a in args:
        if a == "-n":
            number = True
        elif a.startswith("-") and len(a) > 1:
            return f"cat: invalid option -- '{a.lstrip('-')}'\nTry 'cat --help' for more information."
        else:
            names.append(a)
    if not names:
        return None
    out = []
    for name in names:
        for text, real in _expand(ctx, name):
            if real is None or not real.exists():
                out.append(f"cat: {text}: No such file or directory")
            elif real.is_dir():
                out.append(f"cat: {text}: Is a directory")
            elif ctx.is_locked(real):
                out.append(f"cat: {text}: Permission denied")
            else:
                body = _read(real).rstrip("\n")
                if number:
                    body = "\n".join(f"{i:>6}\t{l}" for i, l in enumerate(body.splitlines(), 1))
                out.append(body)
    return "\n".join(out)


# ---------------------------------------------------------------------------
# grep
# ---------------------------------------------------------------------------
_GREP_USAGE = "Usage: grep [OPTION]... PATTERNS [FILE]...\nTry 'grep --help' for more information."


def cmd_grep(ctx, args):
    flags, rest, i = set(), [], 0
    pattern = None
    while i < len(args):
        a = args[i]
        if a == "--":
            rest += args[i + 1:]
            break
        if a == "-e" and i + 1 < len(args):
            pattern = args[i + 1]
            i += 2
            continue
        if a.startswith("--"):
            return f"grep: unrecognized option '{a}'\n{_GREP_USAGE}"
        if a.startswith("-") and len(a) > 1:
            for ch in a[1:]:
                if ch not in "irRnlcvw":
                    return f"grep: invalid option -- '{ch}'\n{_GREP_USAGE}"
                flags.add("r" if ch == "R" else ch)
        else:
            rest.append(a)
        i += 1
    if pattern is None:
        if not rest:
            return _GREP_USAGE
        pattern, rest = rest[0], rest[1:]

    body = pattern
    if "w" in flags:
        body = rf"(?<!\w)(?:{pattern})(?!\w)"
    try:
        rx = re.compile(body, re.I if "i" in flags else 0)
    except re.error:
        return "grep: Invalid regular expression"

    recurse = "r" in flags
    specs = rest or (["."] if recurse else [])
    if not specs:
        return "grep: no input file given (this game has no pipes). Try: grep PATTERN FILE"
    implicit_dot = not rest

    targets, out = [], []
    for spec in specs:
        for text, real in _expand(ctx, spec):
            if real is None or not real.exists():
                out.append(f"grep: {text}: No such file or directory")
            elif real.is_dir() and not recurse:
                out.append(f"grep: {text}: Is a directory")
            else:
                targets.append((text, real))

    prefix = recurse or len(targets) > 1

    def files_under(text, real):
        if not real.is_dir():
            yield text, real
            return
        for c in _children(ctx, real):
            shown = c.name if (implicit_dot and text == ".") else f"{text.rstrip('/')}/{c.name}"
            if c.is_dir():
                yield from files_under(shown, c)
            else:
                yield shown, c

    for text, real in targets:
        for shown, f in files_under(text, real):
            if ctx.is_locked(f):
                out.append(f"grep: {shown}: Permission denied")
                continue
            count, hit = 0, False
            for n, line in enumerate(_read(f).splitlines(), 1):
                matched = bool(rx.search(line)) != ("v" in flags)
                if not matched:
                    continue
                count += 1
                hit = True
                if "l" in flags or "c" in flags:
                    if "l" in flags:
                        break
                    continue
                head = f"{shown}:" if prefix else ""
                out.append(f"{head}{n}:{line}" if "n" in flags else f"{head}{line}")
            if "l" in flags and hit:
                out.append(shown)
            elif "c" in flags:
                out.append(f"{shown}:{count}" if prefix else str(count))
    return "\n".join(out)


# ---------------------------------------------------------------------------
# find
# ---------------------------------------------------------------------------
def cmd_find(ctx, args):
    starts, i = [], 0
    while i < len(args) and not args[i].startswith("-"):
        starts.append(args[i])
        i += 1
    name_pat = iname_pat = ftype = None
    maxdepth = None
    while i < len(args):
        a = args[i]
        if a in ("-name", "-iname", "-type", "-maxdepth"):
            if i + 1 >= len(args):
                return f"find: missing argument to `{a}'"
            val = args[i + 1]
            if a == "-name":
                name_pat = val
            elif a == "-iname":
                iname_pat = val.lower()
            elif a == "-type":
                if val not in ("f", "d"):
                    return f"find: Unknown argument to -type: {val}"
                ftype = val
            else:
                if not val.isdigit():
                    return f"find: Invalid argument `{val}' to option `-maxdepth'"
                maxdepth = int(val)
            i += 2
        elif a == "-print":
            i += 1
        else:
            return f"find: unknown predicate `{a}'"

    def keep(p):
        if ftype == "f" and not p.is_file():
            return False
        if ftype == "d" and not p.is_dir():
            return False
        if name_pat is not None and not fnmatch.fnmatchcase(p.name, name_pat):
            return False
        if iname_pat is not None and not fnmatch.fnmatchcase(p.name.lower(), iname_pat):
            return False
        return True

    out = []

    def walk(shown, real, depth):
        if keep(real):
            out.append(shown)
        if real.is_dir() and (maxdepth is None or depth < maxdepth):
            for c in _children(ctx, real):
                walk(f"{shown.rstrip('/')}/{c.name}", c, depth + 1)

    for s in (starts or ["."]):
        real = ctx.resolve(s)
        if not real.exists():
            out.append(f"find: ‘{s}’: No such file or directory")
        else:
            walk(s, real, 0)
    return "\n".join(out)


# ---------------------------------------------------------------------------
# chmod  (simulated: only the owner's READ bit matters, it unlocks/locks the file)
# ---------------------------------------------------------------------------
def _owner_read(mode):
    """True = read granted, False = read removed, None = owner read not touched."""
    if re.fullmatch(r"[0-7]{3,4}", mode):
        return bool(int(mode[-3]) & 4)
    result = None
    for clause in mode.split(","):
        m = re.fullmatch(r"([ugoa]*)([+\-=])([rwxXst]*)", clause)
        if not m:
            raise ValueError(mode)
        who, op, perms = m.groups()
        if "u" in (who or "a") or "a" in (who or "a"):
            if op == "+" and "r" in perms:
                result = True
            elif op == "-" and "r" in perms:
                result = False
            elif op == "=":
                result = "r" in perms
    return result


def cmd_chmod(ctx, args):
    rest = [a for a in args if a not in ("-R", "-v", "-f", "-c")]
    if not rest:
        return "chmod: missing operand\nTry 'chmod --help' for more information."
    mode, names = rest[0], rest[1:]
    try:
        change = _owner_read(mode)
    except ValueError:
        return f"chmod: invalid mode: ‘{mode}’\nTry 'chmod --help' for more information."
    if not names:
        return f"chmod: missing operand after ‘{mode}’\nTry 'chmod --help' for more information."
    out = []
    for name in names:
        for text, real in _expand(ctx, name):
            if real is None or not real.exists():
                out.append(f"chmod: cannot access '{text}': No such file or directory")
            elif real.is_file() and change is True:
                ctx.state.locked_files.discard(str(real))
            elif real.is_file() and change is False:
                ctx.state.locked_files.add(str(real))
    return "\n".join(out) or None


COMMANDS = {"pwd": cmd_pwd, "ls": cmd_ls, "cd": cmd_cd,
            "cat": cmd_cat, "grep": cmd_grep, "find": cmd_find, "chmod": cmd_chmod}
