"""Read-only macOS command simulations; never invoke the host OS."""
import plistlib
import re
from pathlib import PurePosixPath
from pprint import pformat
from xml.parsers.expat import ExpatError

from sandbox import AccessDenied

_VERSION = {"ProductName": "macOS", "ProductVersion": "14.6", "BuildVersion": "23G80"}


def cmd_sw_vers(ctx, args):
    if not args:
        return "\n".join(f"{k}:\t{v}" for k, v in _VERSION.items())
    options = {"-productName": "ProductName", "-productVersion": "ProductVersion",
               "-buildVersion": "BuildVersion"}
    if len(args) == 1 and args[0] in options:
        return _VERSION[options[args[0]]]
    return "Usage: sw_vers [-productName | -productVersion | -buildVersion]"


def _read_plist(ctx, operand):
    path = ctx.resolve(operand)
    if not path.is_file():
        return None, "Property list not found or not a file."
    if ctx.is_locked(path):
        return None, "Permission denied."
    try:
        with path.open("rb") as stream:
            return plistlib.load(stream), None
    except (plistlib.InvalidFileException, ValueError, TypeError, OverflowError, ExpatError):
        return None, "Invalid property list."
    except OSError:
        return None, "Unable to read property list."


def cmd_plutil(ctx, args):
    if len(args) == 1 and not args[0].startswith("-"):
        option, operand = "-lint", args[0]
    elif len(args) == 2 and args[0] in ("-p", "-lint"):
        option, operand = args
    else:
        return "Usage: plutil [-p | -lint] file.plist"
    data, error = _read_plist(ctx, operand)
    if error:
        return "plutil: " + error
    return "OK" if option == "-lint" else pformat(data, sort_dicts=True)


def cmd_defaults(ctx, args):
    if len(args) not in (2, 3) or args[0] != "read":
        return "Usage: defaults read domain [key]"
    domain = args[1]
    if any(ch in domain for ch in "/\\:") or ".." in domain:
        raise AccessDenied("Invalid preference domain")
    if not re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)+", domain):
        return "defaults: invalid preference domain."
    data, error = _read_plist(ctx, "~/Library/Preferences/" + domain + ".plist")
    if error:
        return "defaults: " + error
    if not isinstance(data, dict):
        return "defaults: preference domain is not a dictionary."
    if len(args) == 2:
        return pformat(data, sort_dicts=True)
    if args[2] not in data:
        return "defaults: preference key not found."
    value = data[args[2]]
    return value if isinstance(value, str) else pformat(value, sort_dicts=True)


def _virtual(ctx, path):
    return str(PurePosixPath(ctx.level.vhome).joinpath(*path.relative_to(ctx.jail).parts))


def cmd_mdfind(ctx, args):
    """Small Spotlight simulation: literal case-insensitive filename search."""
    usage = "Usage: mdfind [-onlyin directory] [-name] text"
    scope, term, seen_scope, seen_name = "~", None, False, False
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "-onlyin" and not seen_scope and i + 1 < len(args):
            scope, seen_scope = args[i + 1], True
            i += 2
        elif arg == "-name" and not seen_name and i + 1 < len(args) and term is None:
            term, seen_name = args[i + 1], True
            i += 2
        elif not arg.startswith("-") and term is None:
            term = arg
            i += 1
        else:
            return usage
    if not term or term.startswith("-"):
        return usage
    root = ctx.resolve(scope)
    if not root.is_dir():
        return "mdfind: search scope is not a directory."
    pending, visited, matches = [root], set(), set()
    while pending:
        folder = pending.pop()
        if folder in visited:
            continue
        visited.add(folder)
        for entry in sorted(folder.iterdir(), key=lambda p: p.name):
            if entry.is_symlink():
                continue
            path = ctx.resolve(_virtual(ctx, entry))
            if path.is_dir():
                pending.append(path)
            elif path.is_file() and term.casefold() in entry.name.casefold():
                matches.add(_virtual(ctx, path))
    return "\n".join(sorted(matches))


COMMANDS = {"plutil": cmd_plutil, "defaults": cmd_defaults,
            "mdfind": cmd_mdfind, "sw_vers": cmd_sw_vers}
