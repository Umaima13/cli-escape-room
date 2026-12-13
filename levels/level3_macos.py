"""Level 3: macOS.  Owner: Qas
Placeholder content - make the plist look like real XML.
"""
from levels.base import LevelConfig, Stage, shows_key
from commands.unix_cmds import COMMANDS as UNIX
from commands.macos_cmds import COMMANDS as MAC


def build(root, key):
    home = root / "Users" / "player"
    prefs = home / "Library" / "Preferences"
    prefs.mkdir(parents=True)
    (prefs / "com.secure.app.plist").write_text(
        f'<plist><dict><key>SecretKey</key><string>{key}</string></dict></plist>\n',
        encoding="utf-8")
    (home / "Documents").mkdir()


LEVEL = LevelConfig(
    number=3, name="macOS",
    prompt_fmt="player@mac {cwd} % ", vhome="/Users/player", home="Users/player", windows=False,
    error_fmt="zsh: command not found: {cmd}",
    commands={**UNIX, **MAC},
    stages=[
        Stage("Find the key stored in an app's plist file, then type: unlock <key>", shows_key()),
    ],
    build=build,
)
