"""Linux level (Level 2) and the shared Unix commands.  Owner: Arhama"""
import io
import os
import unittest
from contextlib import redirect_stdout

from context import Context
from levels import LEVELS
from sandbox import Sandbox
from shell import EscapeShell
from state import GameState, make_key


class LinuxLevelTests(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.state = GameState(keys=[make_key() for _ in LEVELS])
        self.sh = EscapeShell(Context(self.state), self.sb, LEVELS)
        self.run_cmd(f"unlock {self.state.keys[0]}")     # go to level 2
        self.assertEqual(self.state.level_index, 1)

    def tearDown(self):
        self.sb.cleanup()

    def run_cmd(self, line):
        buf = io.StringIO()
        with redirect_stdout(buf):
            stop = self.sh.onecmd(line)
            self.sh.postcmd(stop, line)
        return buf.getvalue()

    # ---- OS check / prompt ----
    def test_windows_commands_rejected(self):
        self.assertIn("bash: dir: command not found", self.run_cmd("dir"))
        self.assertIn("bash: type: command not found", self.run_cmd("type notes.txt"))
        self.assertIn("bash: findstr: command not found", self.run_cmd("findstr a b"))

    def test_commands_are_case_sensitive(self):
        self.assertIn("command not found", self.run_cmd("LS"))

    def test_prompt_and_pwd(self):
        self.assertEqual(self.sh.prompt, "player@linux:~$ ")
        self.assertEqual(self.run_cmd("pwd").strip(), "/home/player")
        self.run_cmd("cd documents")
        self.assertEqual(self.sh.prompt, "player@linux:~/documents$ ")
        self.assertIn("/home/player/documents", self.run_cmd("pwd"))

    # ---- ls ----
    def test_ls_hides_dotfiles(self):
        out = self.run_cmd("ls")
        self.assertIn("notes.txt", out)
        self.assertNotIn(".private", out)
        self.assertNotIn(".bashrc", out)

    def test_ls_la(self):
        out = self.run_cmd("ls -la")
        self.assertIn(".private", out)
        self.assertRegex(out, r"drwx------\s+\d+ player player\s+4096 Nov 20 09:30 \.private")
        self.assertIn("total", out)
        self.assertRegex(out, r"drwxr-xr-x\s+\d+ root\s+root\s+4096 Nov 20 09:30 \.\.\n")
        listing = out.split("\n\n[Stage")[0]
        self.assertEqual(self.run_cmd("ls -al"), listing + "\n")      # flag order does not matter

    def test_ls_options(self):
        self.assertIn("ls: invalid option -- 'z'", self.run_cmd("ls -z"))
        self.assertIn("No such file or directory", self.run_cmd("ls nothing"))
        self.assertIn("report.txt", self.run_cmd("ls documents"))
        self.assertEqual(self.run_cmd("ls -1 documents").split(), ["meeting.txt", "report.txt", "todo.txt"])
        out = self.run_cmd("ls documents/*.txt")
        self.assertIn("documents/report.txt", out)

    def test_ls_locked_file_shows_no_permissions(self):
        out = self.run_cmd("ls -la .private")
        self.assertRegex(out, r"----------\s+1 player player\s+\d+ Nov 20 09:30 \.vault_key")

    # ---- cd ----
    def test_cd(self):
        self.run_cmd("cd documents")
        self.run_cmd("cd ..")
        self.assertEqual(self.sh.prompt, "player@linux:~$ ")
        self.run_cmd("cd documents")
        self.run_cmd("cd")
        self.assertEqual(self.sh.prompt, "player@linux:~$ ")
        self.run_cmd("cd documents")
        self.run_cmd("cd ~")
        self.assertEqual(self.sh.prompt, "player@linux:~$ ")
        self.assertIn("No such file or directory", self.run_cmd("cd nowhere"))
        self.assertIn("Not a directory", self.run_cmd("cd notes.txt"))

    def test_cd_dash(self):
        self.assertIn("OLDPWD not set", self.run_cmd("cd -"))
        self.run_cmd("cd documents")
        self.assertEqual(self.run_cmd("cd -").strip(), "/home/player")

    # ---- guard ----
    def test_guard(self):
        for c in ("cd ..", "cd /", "cd /etc", "cd ~/../..", "cat /etc/passwd", "ls /",
                  "ls ../..", "grep root /etc/passwd", "grep -r root /", "find /", "find ..",
                  "chmod +r /etc/passwd", "cat ../../etc/shadow"):
            self.assertIn("Access denied", self.run_cmd(c), c)
        self.assertEqual(self.sh.prompt, "player@linux:~$ ")

    def test_guard_symlink_out(self):
        outside = self.sb.root / "outside"
        outside.mkdir()
        (outside / "secret.txt").write_text("host secret")
        try:
            os.symlink(outside, self.sh.ctx.jail / "evil", target_is_directory=True)
        except NotImplementedError:
            self.skipTest("symlinks unavailable")
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314:
                self.skipTest("Windows symlink privilege unavailable")
            raise
        self.assertIn("Access denied", self.run_cmd("cd evil"))
        self.assertIn("Access denied", self.run_cmd("cat evil/secret.txt"))
        self.assertNotIn("evil", self.run_cmd("ls"))
        self.assertNotIn("host secret", self.run_cmd("grep -r secret ."))
        self.assertNotIn("evil", self.run_cmd("find ."))

    # ---- cat ----
    def test_cat(self):
        self.assertIn("Hidden names start with a dot", self.run_cmd("cat notes.txt"))
        self.assertIn("No such file or directory", self.run_cmd("cat nope"))
        self.assertIn("Is a directory", self.run_cmd("cat documents"))
        self.assertIn("Quarterly report", self.run_cmd("cat documents/*.txt"))

    def test_cat_locked_file(self):
        self.assertIn("Permission denied", self.run_cmd("cat .private/.vault_key"))
        self.assertNotIn(self.state.keys[1], self.run_cmd("cat .private/.vault_key"))

    # ---- grep ----
    def test_grep_single_and_multi(self):
        one = self.run_cmd("grep dot notes.txt")
        self.assertTrue(one.startswith("Hidden names"))
        multi = self.run_cmd("grep -r the .")
        self.assertIn("./documents/meeting.txt:Meeting at 3pm", multi)   # file name prefix with -r
        self.assertIn("./projects/todo.md:- finish the OS lab game", multi)

    def test_grep_options(self):
        self.assertIn("Quarterly", self.run_cmd("grep -i quarterly documents/report.txt"))
        self.assertEqual(self.run_cmd("grep quarterly documents/report.txt"), "")
        self.assertRegex(self.run_cmd("grep -n dot notes.txt"), r"^3:")
        self.assertEqual(self.run_cmd("grep -c e documents/meeting.txt").strip(), "2")
        self.assertIn("notes.txt", self.run_cmd("grep -rl dot ."))
        self.assertIn("Usage: grep", self.run_cmd("grep"))
        self.assertIn("invalid option", self.run_cmd("grep -z x notes.txt"))
        self.assertIn("No such file", self.run_cmd("grep x nope.txt"))
        self.assertIn("Is a directory", self.run_cmd("grep x documents"))

    def test_grep_recursive_reports_locked_file(self):
        out = self.run_cmd("grep -r NOTE .")
        self.assertIn("grep: ./.private/.vault_key: Permission denied", out)
        self.assertIn("NOTE:", out)

    def test_grep_without_path_recurses_from_cwd(self):
        out = self.run_cmd("grep -r NOTE")
        self.assertIn(".private/access.log:", out)
        self.assertNotIn("./", out.split(":")[0])

    def test_grep_glob(self):
        out = self.run_cmd("grep NOTE .private/*.log")
        self.assertIn("NOTE:", out)

    # ---- find ----
    def test_find(self):
        self.assertIn("./.private/old_key.txt", self.run_cmd('find . -name "*.txt"').splitlines())
        self.assertEqual(self.run_cmd("find documents -type f").splitlines(),
                         ["documents/meeting.txt", "documents/report.txt", "documents/todo.txt"])
        self.assertIn("./documents", self.run_cmd("find . -type d -name documents"))
        self.assertIn("./.private/readme.txt", self.run_cmd('find . -iname "README.TXT"'))
        self.assertEqual(self.run_cmd("find . -maxdepth 1 -type d").splitlines()[0], ".")
        self.assertIn("unknown predicate", self.run_cmd("find . -foo"))
        self.assertIn("No such file or directory", self.run_cmd("find nowhere"))

    # ---- chmod ----
    def test_chmod_unlocks_and_relocks(self):
        key = self.state.keys[1]
        self.run_cmd("chmod +r .private/.vault_key")
        self.assertIn(key, self.run_cmd("cat .private/.vault_key"))
        self.assertNotIn("Permission denied", self.run_cmd("ls -la .private") )
        self.run_cmd("chmod -r .private/.vault_key")
        self.assertIn("Permission denied", self.run_cmd("cat .private/.vault_key"))
        self.run_cmd("chmod 644 .private/.vault_key")
        self.assertIn(key, self.run_cmd("cat .private/.vault_key"))

    def test_chmod_variants_and_errors(self):
        for mode in ("u+r", "a+r", "+r", "444", "644", "u=rw"):
            self.run_cmd("chmod -r .private/.vault_key")
            self.run_cmd(f"chmod {mode} .private/.vault_key")
            self.assertNotIn("Permission denied", self.run_cmd("cat .private/.vault_key"), mode)
        self.run_cmd("chmod -r .private/.vault_key")
        self.run_cmd("chmod +x .private/.vault_key")             # does not grant read
        self.assertIn("Permission denied", self.run_cmd("cat .private/.vault_key"))
        self.assertIn("invalid mode", self.run_cmd("chmod banana notes.txt"))
        self.assertIn("missing operand", self.run_cmd("chmod"))
        self.assertIn("missing operand after", self.run_cmd("chmod +r"))
        self.assertIn("cannot access 'nope'", self.run_cmd("chmod +r nope"))

    def test_reset_relocks_file(self):
        self.run_cmd("chmod +r .private/.vault_key")
        self.run_cmd("reset")
        self.assertIn("Permission denied", self.run_cmd("cat .private/.vault_key"))

    # ---- stages ----
    def test_full_solution(self):
        self.assertEqual(self.state.stage_index, 0)
        self.run_cmd("ls")                                        # no hidden files shown: no progress
        self.assertEqual(self.state.stage_index, 0)
        self.run_cmd("ls -la")
        self.assertEqual(self.state.stage_index, 1)
        self.run_cmd("grep -r NOTE .")
        self.assertEqual(self.state.stage_index, 2)
        self.run_cmd("cat .private/.vault_key")                   # still locked: no progress
        self.assertEqual(self.state.stage_index, 2)
        self.run_cmd("chmod +r .private/.vault_key")
        self.assertEqual(self.state.stage_index, 3)
        out = self.run_cmd("cat .private/.vault_key")
        self.assertIn("Stage 4/4 complete", out)
        self.assertTrue(self.state.all_stages_done)
        self.assertIn("Next Level Unlocked", self.run_cmd(f"unlock {self.state.keys[1]}"))

    def test_failed_commands_do_not_advance(self):
        self.run_cmd("dir")
        self.run_cmd("ls nowhere")
        self.run_cmd("cd /")
        self.run_cmd("grep -r zzz .")
        self.run_cmd("chmod +r nope")
        self.assertEqual(self.state.stage_index, 0)

    def test_chmod_failure_does_not_complete_stage_three(self):
        self.run_cmd("ls -la")
        self.run_cmd("grep -r NOTE .")
        self.run_cmd("chmod +r notes.txt")        # succeeds, but the key file is still locked
        self.assertEqual(self.state.stage_index, 2)
        self.run_cmd("chmod +r nope")
        self.assertEqual(self.state.stage_index, 2)

    def test_decoy_and_wrong_key(self):
        self.assertIn("Incorrect", self.run_cmd("unlock KEY{00dead}"))

    def test_reset_rebuilds_deleted_hidden_folder(self):
        import shutil
        shutil.rmtree(self.sh.ctx.jail / ".private")
        self.run_cmd("reset")
        self.assertIn(".private", self.run_cmd("ls -a"))


class MacosSharedCommandTests(unittest.TestCase):
    """Linux and macOS share unix_cmds.py: macOS must get zsh-style errors, not bash."""

    def setUp(self):
        self.sb = Sandbox()
        self.state = GameState(keys=[make_key() for _ in LEVELS])
        self.sh = EscapeShell(Context(self.state), self.sb, LEVELS)
        for i in (0, 1):
            self.run_cmd(f"unlock {self.state.keys[i]}")

    def tearDown(self):
        self.sb.cleanup()

    def run_cmd(self, line):
        buf = io.StringIO()
        with redirect_stdout(buf):
            stop = self.sh.onecmd(line)
            self.sh.postcmd(stop, line)
        return buf.getvalue()

    def test_zsh_style(self):
        self.assertIn("cd: no such file or directory: nowhere", self.run_cmd("cd nowhere"))
        self.assertIn("zsh: command not found: dir", self.run_cmd("dir"))
        self.assertIn("staff", self.run_cmd("ls -la"))
        self.run_cmd("cd Library/Preferences")
        self.assertIn("com.secure.app.plist", self.run_cmd("ls"))


if __name__ == "__main__":
    unittest.main()
