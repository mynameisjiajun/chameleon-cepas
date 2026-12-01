"""Locate the RfidResearchGroup ChameleonUltra Python CLI and put it on sys.path.

The CLI (chameleon_com / chameleon_cmd / chameleon_enum) is vendored in
tools/_chameleon so the tools work from a fresh clone with no external setup and
survive reboots (the old code hardcoded /tmp, which is wiped on restart).

Search order:
  1. $CHAMELEON_CLI                              (explicit override)
  2. <repo>/tools/_chameleon                     (vendored copy — default)
  3. ~/ChameleonUltra/software/script            (persistent clone)
  4. /tmp/ChameleonUltra/software/script         (legacy, cleared on reboot)
"""
import os
import sys


def _candidates():
    here = os.path.dirname(os.path.abspath(__file__))
    home = os.path.expanduser("~")
    return [
        os.environ.get("CHAMELEON_CLI"),
        os.path.join(here, "_chameleon"),
        os.path.join(home, "ChameleonUltra", "software", "script"),
        "/tmp/ChameleonUltra/software/script",
    ]


def add_cli_to_path():
    """Insert the first location that actually contains the CLI; raise if none."""
    for path in _candidates():
        if path and os.path.isfile(os.path.join(path, "chameleon_com.py")):
            if path not in sys.path:
                sys.path.insert(0, path)
            return path
    tried = "\n  ".join(c for c in _candidates() if c)
    raise SystemExit(
        "Chameleon Python CLI not found. Looked in:\n  " + tried + "\n\n"
        "It should be vendored at tools/_chameleon. If that is missing, either:\n"
        "  - set CHAMELEON_CLI=/path/to/ChameleonUltra/software/script, or\n"
        "  - clone RfidResearchGroup/ChameleonUltra to ~/ChameleonUltra\n"
    )
