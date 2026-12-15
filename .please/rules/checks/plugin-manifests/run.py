"""Validate the marketplace and every plugin with Claude Code, treating warnings as errors."""

import shutil
import subprocess
import sys
from pathlib import Path


def main() -> int:
    claude = shutil.which("claude")
    if claude is None:
        print("ERROR: claude is not on PATH", file=sys.stderr)
        return 2
    plugins = sorted(path for path in Path("plugins").iterdir() if path.is_dir())
    if not plugins:
        print("ERROR: no plugin in plugins/", file=sys.stderr)
        return 2
    failed = False
    for target in [Path(), *plugins]:
        result = subprocess.run([claude, "plugin", "validate", "--strict", str(target)], capture_output=True, text=True, check=False)
        if result.returncode != 0:
            print(f"FAIL: {target}\n{result.stdout}{result.stderr}")
            failed = True
    return int(failed)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # A crash is a technical failure, never a FAIL verdict.
        print(f"ERROR: {type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(2) from error
