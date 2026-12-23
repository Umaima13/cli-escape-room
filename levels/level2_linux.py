"""Level 2: Linux.  Owner: Arhama

Puzzle (proposal 5.5):  hidden folder -> grep -> locked file -> read the key.

  Stage 1  reveal hidden files            (ls -la)          shows the .private folder
  Stage 2  search the long log            (grep -r NOTE .)  prints the NOTE: line
  Stage 3  fix the file's permissions     (chmod +r .private/.vault_key)
  Stage 4  read the key                   (cat .private/.vault_key)  -> key shown

The key file starts LOCKED (like mode 000). build() returns it so the shell stores it in
state.locked_files; `cat`/`grep` print "Permission denied" until `chmod +r` removes it.
"""
import calendar
import os
import random

from levels.base import LevelConfig, Stage, shows_key
from commands.unix_cmds import COMMANDS

_EPOCH = calendar.timegm((2026, 11, 20, 9, 30, 0))     # fixed time stamps -> same ls -l every build
NOTE_TAG = "NOTE:"

_LOG_LINES = [
    "sshd[812]: Accepted publickey for player from 10.0.0.5 port 50122",
    "sshd[812]: pam_unix(sshd:session): session opened for user player",
    "CRON[1033]: (player) CMD (/usr/bin/backup.sh)",
    "kernel: eth0: link becomes ready",
    "systemd[1]: Started Daily apt download activities",
    "sudo: player : TTY=pts/0 ; PWD=/home/player ; COMMAND=/usr/bin/apt update",
    "sshd[914]: Failed password for invalid user admin from 203.0.113.9",
    "systemd[1]: Reloading configuration",
    "NetworkManager[455]: dhcp4: lease renewed",
    "sshd[920]: Connection closed by 203.0.113.9 port 44312 [preauth]",
]


def _log_body(rng):
    lines, minute, second = [], rng.randint(0, 20), rng.randint(0, 59)
    for _ in range(26):
        second += rng.randint(3, 40)
        minute, second = minute + second // 60, second % 60
        hour, minute = 9 + minute // 60, minute % 60
        lines.append(f"Nov 20 {hour:02d}:{minute:02d}:{second:02d} linux {rng.choice(_LOG_LINES)}")
    lines.insert(16, "Nov 20 10:42:07 linux admin: " + NOTE_TAG +
                 " the vault key is in .private/.vault_key but its permissions were removed."
                 " Fix them with chmod.")
    return "\n".join(lines) + "\n"


def _put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def build(root, key):
    """Write the level's real files; return the files that start locked."""
    home = root / "home" / "player"
    rng = random.Random(2026)          # same decoy text on every build -> reset is exact

    _put(home / "notes.txt",
         "Reminder to self:\n"
         "I keep my private things in a folder that does not show up in a normal listing.\n"
         "Hidden names start with a dot.\n")
    _put(home / ".bashrc", "# ~/.bashrc\nalias ll='ls -l'\nexport EDITOR=nano\n")
    _put(home / ".profile", "# ~/.profile\nexport PATH=\"$HOME/bin:$PATH\"\n")
    _put(home / "documents" / "report.txt", "Quarterly report\nDraft - numbers still missing.\n")
    _put(home / "documents" / "todo.txt", "- renew the domain\n- back up the laptop\n- tidy ~/downloads\n")
    _put(home / "documents" / "meeting.txt", "Meeting at 3pm in the lab.\nBring the signed forms.\n")
    _put(home / "downloads" / "readme.txt", "Downloaded files go here.\nNothing important.\n")
    _put(home / "projects" / "hello.py", "print('hello, world')\n")
    _put(home / "projects" / "todo.md", "# Projects\n- finish the OS lab game\n")

    _put(home / ".private" / "access.log", _log_body(rng))
    _put(home / ".private" / "readme.txt", "Private area. Authorised users only.\n")
    _put(home / ".private" / "old_key.txt", "Expired key: KEY{00dead}\nThis key no longer works.\n")
    vault = home / ".private" / ".vault_key"
    _put(vault, f"Secret Key: {key}\n")

    for p in [root, *root.rglob("*")]:
        os.utime(p, (_EPOCH, _EPOCH))
    return [vault]


def _revealed_hidden(ev):
    """Stage 1: a listing that actually shows the hidden .private folder."""
    return ev.name == "ls" and ".private" in ev.output.split()


def _found_note(ev):
    """Stage 2: grep printed the NOTE: line."""
    return ev.name == "grep" and NOTE_TAG in ev.output


def _fixed_permissions(ev):
    """Stage 3: chmod succeeded (no error text) and the key file is no longer locked."""
    vault = ev.ctx.jail / ".private" / ".vault_key"
    return ev.name == "chmod" and not ev.output and not ev.ctx.is_locked(vault)


LEVEL = LevelConfig(
    number=2, name="Linux",
    prompt_fmt="player@linux:{cwd}$ ", vhome="/home/player", home="home/player", windows=False,
    error_fmt="bash: {cmd}: command not found",
    commands=COMMANDS,
    stages=[
        Stage("Something is hidden in your home folder. Show ALL files, including hidden ones.",
              _revealed_hidden),
        Stage("The hidden folder holds a long log. Search it for the line marked NOTE:",
              _found_note),
        Stage("The note says the key file is locked. Fix its permissions so you can read it.",
              _fixed_permissions),
        Stage("Read the key file, then type: unlock <key>", shows_key()),
    ],
    build=build,
)
