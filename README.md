# CLI Escape Room: Across Operating Systems

A Python game that teaches basic command-line skills across **Windows -> Linux -> macOS**.
All commands are simulated inside a temporary sandbox; the host shell is never used.

## Run
```
python3 main.py        # Kali / Linux / macOS
python main.py         # Windows
```
Requires Python 3.9+, standard library only.

## Test
```
python3 -m unittest discover tests
```

## Game commands
`hint`, `mission`, `status`, `reset`, `unlock <key>`, `exit`, plus the OS commands of the current level.

## Team and file ownership
| Member | Files |
|---|---|
| Umaima Junaid | `main.py`, `shell.py`, `state.py`, `context.py`, `levels/base.py` |
| Abdullah Zubair | `sandbox.py`, `tests/test_sandbox.py` |
| Kazim | `commands/windows_cmds.py`, `levels/level1_windows.py` |
| Arhama Batool | `commands/unix_cmds.py`, `levels/level2_linux.py`, `hints.py` |
| Muhammad Qas | `commands/macos_cmds.py`, `levels/level3_macos.py` |

See `docs/INTERFACE.md` for the rules every command and level file must follow.
