"""Allow running via `python3 -m freellmrouter`."""

import sys
from .cli import main

if __name__ == "__main__":
    sys.exit(main())
