"""Unix commands shared by Linux and macOS: pwd, ls, cd, cat, grep, find.  Owner: Arhama"""
from commands import todo

cmd_pwd = todo("Arhama", "pwd")
cmd_ls = todo("Arhama", "ls")
cmd_cd = todo("Arhama", "cd")
cmd_cat = todo("Arhama", "cat")
cmd_grep = todo("Arhama", "grep")
cmd_find = todo("Arhama", "find")
cmd_chmod = todo("Arhama", "chmod")   # simulated: chmod +r removes a file from state.locked_files

COMMANDS = {"pwd": cmd_pwd, "ls": cmd_ls, "cd": cmd_cd,
            "cat": cmd_cat, "grep": cmd_grep, "find": cmd_find, "chmod": cmd_chmod}
