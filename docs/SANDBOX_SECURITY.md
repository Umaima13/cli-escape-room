# Sandbox & Security Guard

Author: Muhammad Qas (24BSCS103) | Group AAQKU
Project: CLI Escape Room: Across Operating Systems

## Purpose and design
The game simulates Windows, Linux and macOS commands inside temporary directories. The sandbox is an application-level filesystem boundary, not a kernel sandbox. Each level has its own real jail and virtual home. Command handlers must use Context.resolve() before filesystem access; the shell catches AccessDenied and prints "Access denied" without stage advancement.

## Development notes
1. Audited the original resolver and five existing sandbox tests.
2. Hardened virtual path mapping, malformed input handling, Windows reserved names and alternate-stream syntax, symbolic-link resolution, and working-directory validation.
3. Added validation of level numbers, level roots, home directories and locked file paths. Preserved the existing build_level(), cleanup() and safe_resolve() interfaces.
4. Preserved the original five tests and added 21 regression/integration test methods in tests/test_sandbox.py.
5. Verified compatibility with stages-enabled core at main commit 8dcaca9f16d34c022f56b6a5fef71db6a0765438.

## Algorithm
- Validate the jail and current working directory.
- Normalize virtual paths according to the current OS mode.
- Reject malformed and unsafe path components.
- Resolve the target, including symbolic links, and check containment by path components.
- Return a safe real path or raise AccessDenied.
- Rebuild level files with the existing key on reset; validate home and locked paths.
- Delete temporary game files on exit via the existing main.py finally block.

## Results
Executed locally on Linux with Python 3.13.5:
```
python -m unittest discover tests -v
Ran 45 tests in 0.057s
OK
```
26 sandbox tests, 15 shell tests, 4 level tests; zero failures or skips in this run. All three simulated OS contexts were tested for home mapping, traversal rejection and reset. Blocked Windows shell commands did not advance the stage. This was a local run against a reconstructed stages-enabled snapshot with matching Git blob hashes for the Python source files and tests (except our expanded test file, subsequently committed).

## Coordination and limitations
- Core issue communicated to Umaima: in the tested snapshot, "dir missing" returns "File Not Found" but advances the first stage. Error-return handling belongs to the shell/command owners.
- Level owners must resolve every file access, including recursively discovered files; do not follow unvalidated directory links. Permission puzzles must check ctx.is_locked() before reading.
- The guard assumes trusted Python handlers and level builders and a private, non-concurrently modified temporary tree. It is not protection against arbitrary Python execution, malicious builders, hard links to external files, or filesystem race attacks.
- Windows and macOS modes were simulated on Linux; native Windows/macOS testing remains outstanding. Full gameplay of Linux and macOS awaits implementation of their commands.
- Windows path validation rejects reserved names and ambiguous components; case-insensitive virtual home prefixes are supported, but native filesystem case behavior is not fully emulated.

## Reproduce
Run from the repository root:
```
python -m unittest discover tests -p test_sandbox.py -v
python -m unittest discover tests -v
```
Review the feature branch via a pull request; do not push directly to main.
