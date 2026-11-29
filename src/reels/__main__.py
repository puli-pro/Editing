"""Allow `python -m reels ...` when the console script is not on PATH."""

from reels.cli import main

raise SystemExit(main())
