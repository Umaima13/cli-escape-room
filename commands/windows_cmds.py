"""Windows commands: dir, cd, type, findstr.  Owner: Kazim
dir, cd and type are small reference examples - extend them (options, errors, formatting).
"""
from commands import todo


def cmd_dir(ctx, args):
    target = ctx.resolve(args[0] if args else ".")
    if not target.is_dir():
        return "File Not Found"
    lines = []
    for p in sorted(target.iterdir(), key=lambda x: x.name.lower()):
        lines.append(("<DIR>  " if p.is_dir() else "       ") + p.name)
    return "\n".join(lines)


def cmd_type(ctx, args):
    if not args:
        return "The syntax of the command is incorrect."
    f = ctx.resolve(args[0])
    if not f.is_file():
        return "The system cannot find the file specified."
    return f.read_text(encoding="utf-8")


def cmd_cd(ctx, args):
    if not args:
        return ctx.display_cwd()
    target = ctx.resolve(args[0])
    if not target.is_dir():
        return "The system cannot find the path specified."
    ctx.cwd = target


cmd_findstr = todo("Kazim", "findstr")

COMMANDS = {"dir": cmd_dir, "cd": cmd_cd, "type": cmd_type, "findstr": cmd_findstr}
