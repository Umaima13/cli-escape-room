"""Three-tier hints per stage.  Owner: Arhama
HINTS[level_number][stage_index] = (nudge, command name, exact syntax)
"""
HINTS = {
    1: [("You cannot use what you cannot see. Look at what is in this folder.",
         "The command dir lists files and folders.",
         "Type: dir"),
        ("One of the files looks like a clue. Read its content.",
         "The command type shows what is inside a file.",
         "Type: type clue.txt")],
    2: [("Some files do not show up in a normal listing.",
         "ls has an option that also shows hidden files, and cat reads a file.",
         "Type: ls -la   then: cat .secret.txt")],
    3: [("Settings of macOS apps live in the Library folder.",
         "cd moves into folders, and plutil reads plist files properly.",
         "Type: cd Library/Preferences   then: plutil -p com.secure.app.plist")],
}

# Shown after a correct unlock: what the player just learned.
DEBRIEFS = {
    1: "You used: dir (list files), type (show a file), cd (change folder).",
    2: "You used: ls -la (show hidden files), cat (show a file), grep (search text).",
    3: "You used: cd, ls, and plutil -p (read a plist file properly).",
}
