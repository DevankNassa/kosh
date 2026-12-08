"""Entry point of the desktop app (Kosh.exe / Kosh.app / Kosh); see kosh.spec."""

import sys

from kosh.launcher import main

if __name__ == "__main__":
    sys.exit(main())
