# macOS Level — Final Recovery Mission

Backup implementation contributed by Muhammad Qas (24BSCS103), Group AAQKU.

## Design
The final level simulates macOS in a private temporary game filesystem. The player identifies the operating system, locates an audit property list, reads its recovery instructions, and retrieves the randomized escape key from application preferences.

| Stage | Example command |
| --- | --- |
| Identify system | `sw_vers` |
| Find audit record | `mdfind -name com.secure.audit.plist` |
| Inspect record | `plutil -p ~/Library/Preferences/com.secure.audit.plist` |
| Retrieve key | `defaults read com.secure.app SecretKey` |

Finish with `unlock <key>` using the actual generated key. Each stage has three hints. Reset recreates the files using the same key and retains stage progress, consistent with the core engine.

## Supported command subset
- sw_vers: simulated version information and individual version options.
- mdfind: literal case-insensitive filename search, optional -onlyin directory and -name text. No real Spotlight indexing.
- plutil: read-only inspection and validation of XML or binary plists using Python plistlib.
- defaults: read-only lookup of a reverse-DNS preference domain, with optional key.
- Shared Unix commands come from commands/unix_cmds.py.

## Security
No host command execution or host preference access. File paths are validated through Context.resolve; plist reads respect simulated locked files. Search skips symbolic links and returns virtual paths. This is an application-level game sandbox, not kernel isolation.

## Verification
Run `python -m unittest discover tests -v` from the repository root. The 12 macOS regression tests and 13 other tests in the available local snapshot passed on Linux. The local snapshot did not include the complete current team test suite; rerun all tests after integrating PR #3. Native Windows/macOS execution remains unverified.

## Integration
Review with Umaima and coordinate the macOS-only changes in hints.py with Arhama. Shared Unix commands and Windows/Linux level implementations are pending in PR #3. Preserve the existing unlock behavior and do not claim that every stage is mandatory before unlock; the core engine accepts a correct key at any stage.
