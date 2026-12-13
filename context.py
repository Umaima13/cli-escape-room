"""Context object handed to every command function.  Owner: Umaima"""
from sandbox import safe_resolve


class Context:
    def __init__(self, state):
        self.state = state
        self.level = None
        self.jail = None
        self.cwd = None

    def set_level(self, level, jail):
        self.level, self.jail, self.cwd = level, jail, jail

    def resolve(self, path):
        """Guarded path lookup. Raises AccessDenied. Use this in every command."""
        return safe_resolve(self.jail, self.cwd, path,
                            self.level.vhome, self.level.windows)

    def is_locked(self, path):
        """True if the permission puzzle has locked this (resolved) file."""
        return str(path) in self.state.locked_files

    def display_cwd(self):
        rel = self.cwd.relative_to(self.jail).parts
        if self.level.windows:
            return self.level.vhome.replace("/", "\\") + "".join("\\" + x for x in rel)
        return "~" + "".join("/" + x for x in rel)

    def prompt(self):
        return self.level.prompt_fmt.format(cwd=self.display_cwd())
