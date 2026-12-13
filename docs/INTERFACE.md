# Interface rules (agree once, follow always)

## 1. Command functions
```python
def cmd_name(ctx, args):         # args = list of words after the command name
    path = ctx.resolve(args[0])  # ALWAYS use ctx.resolve() for any path (the cd guard)
    return "text to print"       # or None
```
- Never use `open()`, `Path(...)`, `os.*` on a raw user string. Only on what `ctx.resolve()` returns.
- `ctx.resolve()` raises `AccessDenied`; the shell prints "Access denied". Do not catch it.
- Change folder by setting `ctx.cwd = target` (only `cd` does this).
- Each commands file exports `COMMANDS = {"name": function}`.

## 2. Level files
Export `LEVEL` (a `LevelConfig`, see `levels/base.py`) and `build(root, key)`.
- `build` writes the level's files under `root`, and puts `key` in the right clue file.
- The same `build(root, key)` is run again by `reset`, so it must recreate everything.
- `build` may RETURN a list of real Paths that start locked (permission puzzle); the shell stores them in `state.locked_files`. Commands check `ctx.is_locked(path)`.
- Debrief text lives in `hints.py` (`DEBRIEFS`), not in the level file.
- Add more stages by extending `missions` and `hints.HINTS[level][stage]` (3 hints each).

## 3. Context (`ctx`)
`ctx.resolve(path)`, `ctx.cwd`, `ctx.jail`, `ctx.display_cwd()`, `ctx.state`, `ctx.level`.

## 4. Git rules
- Work on your own branch: `feature/<what>`. No direct pushes to `main`.
- `git pull origin main` before you start. Small commits: `area: what changed`.
- Touch only your own files. Need a change in someone else's file? Ask the owner.
- Every PR needs one review from another member.
