"""Level 1: Windows.  Owner: Kazim

Puzzle (proposal 5.5):  explore -> search the noisy logs with findstr -> read the key.

  Stage 1  find the logs folder           (cd logs   or   dir logs)
  Stage 2  search the logs for CLUE:      (findstr "CLUE:" *.log)
  Stage 3  read the file the clue names   (type Documents\\Private\\vault.txt)  -> key shown

Stage conditions look at what the command PRINTED, not just which command ran, because
the shell counts any command that does not raise as "successful" (even `dir nothing`).
"""
import calendar
import os
import random

from levels.base import LevelConfig, Stage, shows_key
from commands.windows_cmds import COMMANDS

_EPOCH = calendar.timegm((2026, 11, 20, 9, 30, 0))   # fixed time stamps: dir looks the same every build
CLUE_TAG = "CLUE:"

_LOG_LINES = {
    "app.log": [
        "[INFO] Application started",
        "[INFO] Loaded configuration from settings.ini",
        "[WARN] Cache is older than 7 days, rebuilding",
        "[INFO] User session opened for player",
        "[INFO] Auto-save completed",
        "[WARN] Slow response from update server",
        "[INFO] Preferences saved",
        "[INFO] Session closed",
    ],
    "system.log": [
        "[INFO] System boot completed",
        "[INFO] Disk check passed on drive C:",
        "[WARN] Key rotation skipped: scheduler disabled",
        "[INFO] Windows Update: no new updates",
        "[INFO] Service 'Spooler' started",
        "[INFO] Service 'Themes' started",
        "[WARN] Low battery warning dismissed",
        "[INFO] Time synchronised with time.windows.com",
    ],
    "error.log": [
        "[ERROR] Failed to open settings.bak (file not found)",
        "[ERROR] Printer 'Office-2' is offline",
        "[ERROR] Access denied reading C:\\Windows\\Temp\\old.tmp",
        "[WARN] Retrying connection in 30 seconds",
        "[ERROR] Registry key HKCU\\Software\\Demo not found",
        "[ERROR] Crash report upload failed",
        "[INFO] Error handler reset",
        "[WARN] Product key check delayed",
    ],
    "network.log": [
        "[INFO] Wi-Fi connected: HITMS-Lab",
        "[INFO] DHCP lease renewed",
        "[WARN] Packet loss detected (3%)",
        "[INFO] DNS cache flushed",
        "[INFO] Firewall rule updated",
        "[WARN] Unknown device joined the network",
        "[INFO] VPN disconnected",
        "[INFO] Wi-Fi roaming complete",
    ],
    "install.log": [
        "[INFO] Installer started: Python 3.12",
        "[INFO] Extracting files",
        "[INFO] Creating shortcuts",
        "[WARN] License key not entered, running in trial mode",
        "[INFO] Registering file types",
        "[INFO] Installation complete",
        "[INFO] Installer exit code 0",
        "[INFO] Cleanup finished",
    ],
}


def _log_body(name, rng):
    """24 time-stamped lines of noise. system.log also hides the one tagged clue line."""
    lines, minute, second = [], rng.randint(0, 20), rng.randint(0, 59)
    for _ in range(24):
        second += rng.randint(3, 40)
        minute, second = minute + second // 60, second % 60
        hour, minute = 9 + minute // 60, minute % 60
        lines.append(f"2026-11-20 {hour:02d}:{minute:02d}:{second:02d} {rng.choice(_LOG_LINES[name])}")
    if name == "system.log":
        lines.insert(14, "2026-11-20 10:42:07 [NOTICE] " + CLUE_TAG +
                     " admin credentials were moved to Documents\\Private\\vault.txt")
    return "\n".join(lines) + "\n"


def _put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build(root, key):
    """Write the level's real files. Run again by `reset`, so it recreates everything."""
    home = root / "Users" / "player"
    rng = random.Random(1337)          # same decoy text on every build -> reset is exact

    _put(home / "notes.txt",
         "Admin handover notes\n"
         "--------------------\n"
         "The vault password was moved last week and I forgot where.\n"
         "Every important change gets written to the logs folder.\n"
         "Those entries are tagged CLUE: so you can find them fast.\n")
    _put(home / "Desktop" / "readme.txt",
         "Welcome to the escape room.\n"
         "Your mission: find the secret key hidden on this computer.\n"
         "Type 'hint' if you get stuck. Windows commands only!\n")
    _put(home / "Desktop" / "todo.txt",
         "- buy printer paper\n- call IT about the Wi-Fi\n- find that vault password\n")
    _put(home / "Downloads" / "setup_notes.txt",
         "python-installer.exe downloaded OK.\nNothing important in here.\n")
    _put(home / "Documents" / "report_draft.txt",
         "Quarterly report - DRAFT\nTODO: add charts, fix the numbers on page 2.\n")
    _put(home / "Documents" / "Private" / "vault.txt", f"Secret Key: {key}\n")
    _put(home / "Documents" / "Private" / "vault_old.txt",
         "Expired key: KEY{00dead}\nThis key no longer works.\n")
    for name in _LOG_LINES:
        _put(home / "logs" / name, _log_body(name, rng))

    for p in [root, *root.rglob("*")]:
        os.utime(p, (_EPOCH, _EPOCH))


def _explored(ev):
    """Stage 1: the player is inside logs, or listed it with dir."""
    if ev.ctx.cwd.name.lower() == "logs":
        return True
    if ev.name == "dir":
        return any(l.startswith(" Directory of") and l.lower().endswith("\\logs")
                   for l in ev.output.splitlines())
    return False


def _found_clue(ev):
    """Stage 2: findstr actually printed the tagged line."""
    return ev.name == "findstr" and CLUE_TAG in ev.output


LEVEL = LevelConfig(
    number=1, name="Windows",
    prompt_fmt="{cwd}> ", vhome="C:/Users/player", home="Users/player", windows=True,
    error_fmt=("'{cmd}' is not recognized as an internal or external command,\n"
               "operable program or batch file."),
    commands=COMMANDS,
    stages=[
        Stage("Explore your folders and find the one that holds the log files.", _explored),
        Stage("The logs are full of noise. Search them with findstr for the line tagged CLUE:",
              _found_clue),
        Stage("Follow the clue: read the file it names to get the secret key, "
              "then type: unlock <key>", shows_key()),
    ],
    build=build,
)
