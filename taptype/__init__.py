"""taptype — terminal typing dojo & minimal speed test."""

import sys

if sys.version_info < (3, 8):
    sys.stderr.write("taptype requires Python 3.8 or higher.\n")
    raise SystemExit(1)

__version__ = "1.2.1"
