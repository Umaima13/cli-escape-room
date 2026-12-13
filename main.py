"""Entry point: python3 main.py   (Windows: python main.py).  Owner: Umaima"""
from context import Context
from levels import LEVELS
from sandbox import Sandbox
from shell import EscapeShell
from state import GameState, make_key


def main():
    sandbox = Sandbox()                      # temp folder, deleted in finally
    try:
        state = GameState(keys=[make_key() for _ in LEVELS])
        EscapeShell(Context(state), sandbox, LEVELS).start()
    except KeyboardInterrupt:
        print("\nGame interrupted.")
    finally:
        sandbox.cleanup()


if __name__ == "__main__":
    main()
