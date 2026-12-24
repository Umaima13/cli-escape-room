"""Command function format (same for everybody):

    def cmd_name(ctx, args):      # args = list of words after the command
        path = ctx.resolve(args[0])   # ALWAYS use ctx.resolve for paths (the guard)
        return "text to print"        # or None

Each commands file exports a COMMANDS dict: {"dir": cmd_dir, ...}
"""

class CommandError(Exception):
    """Raised when a command cannot be executed."""
    pass
class NotImplementedCommand(Exception):
    """Raised by placeholders. The shell prints the message and does NOT count it
    as progress (no stage advance)."""


def todo(owner, name):
    """Placeholder so the game runs before a command is written."""
    def _stub(ctx, args):
        raise NotImplementedCommand(f"[TODO {owner}] '{name}' is not implemented yet.")
    return _stub
