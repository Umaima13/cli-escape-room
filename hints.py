"""Three-tier hints per stage.  Owner: Arhama
HINTS[level_number][stage_index] = (nudge, command name, exact syntax)
"""
HINTS = {
    1: [("Something on this PC keeps log files. Look around your folders.",
         "dir lists a folder and cd moves into one.",
         "Type: dir   then: cd logs"),
        ("Five log files is too many to read one by one. Let Windows search them for you.",
         "findstr searches inside files. Your notes say the important line is tagged CLUE:",
         'Type: findstr "CLUE:" *.log'),
        ("The clue names a file. Go and read it.",
         "type shows a file. Windows paths use backslashes.",
         "Type: type C:\\Users\\player\\Documents\\Private\\vault.txt")],
    2: [("Some files do not show up in a normal listing.",
         "ls has an option that also shows hidden files (names that start with a dot).",
         "Type: ls -la"),
        ("The hidden folder holds a long log. Search it instead of reading it line by line.",
         "grep searches text, and -r makes it search folders. Your notes mention NOTE:",
         "Type: grep -r NOTE ."),
        ("Look at the permissions of the key file with ls -la. A file with no permissions cannot be read.",
         "chmod changes permissions, and +r adds read permission.",
         "Type: chmod +r .private/.vault_key"),
        ("Now the key file can be opened.",
         "cat prints what is inside a file.",
         "Type: cat .private/.vault_key   then: unlock <key>")],
    3: [("Before you touch any file, find out which system this is.",
         "sw_vers prints the operating system name and its version.",
         "Type: sw_vers"),
        ("The audit file has a name you already know. macOS can search for files by name (Spotlight).",
         "mdfind is the command line for Spotlight.",
         "Type: mdfind -name com.secure.audit.plist"),
        ("The audit file is a plist. Read it to learn which app and which key you need.",
         "plutil -p prints a plist in a readable form.",
         "Type: plutil -p /Users/player/Library/Preferences/com.secure.audit.plist"),
        ("The audit record named an app and a key. Read that app's preferences.",
         "plutil -p works here too. defaults read <domain> <key> also prints one value.",
         "Type: plutil -p /Users/player/Library/Preferences/com.secure.app.plist   then: unlock <key>")],
}

# Shown after a correct unlock: what the player just learned.
DEBRIEFS = {
    1: ("You used: dir (list files and folders), cd (change folder), findstr (search inside files)\n"
        "and type (show a file). Windows paths use backslashes and ignore upper/lower case."),
    2: ("You used: ls -la (show hidden files and permissions), grep -r (search text in folders),\n"
        "chmod +r (give read permission) and cat (show a file). Linux paths use / and ARE case-sensitive."),
    3: "You used: cd, ls, and plutil -p (read a plist file properly).",
}
