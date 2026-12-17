"""Evaluate the flake for every system and build its packages, with their install checks, for this one."""

import shutil
import subprocess
import sys
from pathlib import Path


def main() -> int:
    nix = shutil.which("nix")
    if nix is None:
        print("ERROR: nix is not on PATH", file=sys.stderr)
        return 2
    packages = sorted(path.stem for path in Path("nix").glob("*.json"))
    if not packages:
        print("ERROR: no package in nix/", file=sys.stderr)
        return 2
    steps = (
        ("evaluation", [nix, "flake", "check", "--all-systems", "--no-build"]),
        ("build", [nix, "build", "--no-link", *(f".#{package}" for package in packages)]),
    )
    for step, command in steps:
        if subprocess.run(command, check=False).returncode != 0:
            print(f"FAIL: nix {step} of {', '.join(packages)}")
            return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # A crash is a technical failure, never a FAIL verdict.
        print(f"ERROR: {type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(2) from error
