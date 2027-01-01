"""Read-only subprocess helper shared by package-manager adapters.

All calls use argument lists (never a shell) and a fixed C locale so command
output stays parseable regardless of the desktop language.
"""

from __future__ import annotations

import os
import subprocess
from typing import List, Optional


def run_command(args: List[str], timeout: int = 30) -> Optional[subprocess.CompletedProcess]:
    """Run ``args`` and return the completed process, or None on failure."""
    env = os.environ.copy()
    env["LC_ALL"] = "C"
    try:
        return subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
