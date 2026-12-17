"""Level 3: macOS recovery mission. Backup implementation by Muhammad Qas."""
import plistlib

from levels.base import LevelConfig, Stage, shows_key
from commands.unix_cmds import COMMANDS as UNIX
from commands.macos_cmds import COMMANDS as MAC

_AUDIT_PATH = "/Users/player/Library/Preferences/com.secure.audit.plist"


def build(root, key):
    home = root / "Users" / "player"
    prefs = home / "Library" / "Preferences"
    prefs.mkdir(parents=True)
    docs = home / "Documents"
    docs.mkdir()
    (docs / "Recovery.txt").write_text(
        "Recovery mission: identify the OS, locate com.secure.audit.plist, "
        "inspect the audit record and retrieve the recovery preference.\n", encoding="utf-8")
    records = {
        "com.secure.audit.plist": {"Status": "Recovery pending", "TargetDomain": "com.secure.app",
                                   "TargetKey": "SecretKey"},
        "com.secure.app.plist": {"SecretKey": key, "RecoveryEnabled": True},
        "com.secure.theme.plist": {"Theme": "Dark", "Notifications": True},
    }
    for name, data in records.items():
        (prefs / name).write_bytes(plistlib.dumps(data, fmt=plistlib.FMT_XML))


def _identified(ev):
    return ev.name == "sw_vers" and ev.output.startswith("ProductName:\tmacOS\n")


def _located(ev):
    return ev.name == "mdfind" and _AUDIT_PATH in ev.output.splitlines()


def _inspected(ev):
    return (ev.name == "plutil" and "'TargetDomain': 'com.secure.app'" in ev.output
            and "'TargetKey': 'SecretKey'" in ev.output)


LEVEL = LevelConfig(
    number=3, name="macOS",
    prompt_fmt="player@mac {cwd} % ", vhome="/Users/player", home="Users/player", windows=False,
    error_fmt="zsh: command not found: {cmd}",
    commands={**UNIX, **MAC},
    stages=[
        Stage("Final recovery mission: identify the operating system and version.", _identified),
        Stage("Use Spotlight to locate com.secure.audit.plist.", _located),
        Stage("Inspect the audit plist to discover the recovery domain and preference key.", _inspected),
        Stage("Read the recovery preference and type: unlock <key>", shows_key()),
    ],
    build=build,
)
