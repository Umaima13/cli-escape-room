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
    3: [("Start by identifying this operating system.",
         "sw_vers displays the simulated macOS version.",
         "Type: sw_vers"),
        ("Spotlight can locate a file by its name.",
         "Use mdfind -name with the audit plist filename.",
         "Type: mdfind -name com.secure.audit.plist"),
        ("The audit file contains the target preference domain and key name.",
         "plutil -p prints a property list in readable form.",
         "Type: plutil -p ~/Library/Preferences/com.secure.audit.plist"),
        ("Read the preference named in the audit record.",
         "defaults read takes a domain and an optional preference key.",
         "Type: defaults read com.secure.app SecretKey   then: unlock <key>")],
}

# Shown after a correct unlock: what the player just learned.
DEBRIEFS = {
    1: "You used: dir (list files), type (show a file), cd (change folder).",
    2: "You used: ls -la (show hidden files), cat (show a file), grep (search text).",
    3: ("You used: sw_vers (identify macOS), mdfind (Spotlight filename search), "
        "plutil (inspect property lists), and defaults read (read preferences)."),
}
