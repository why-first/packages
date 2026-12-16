"""Validate the marketplace and every plugin with Claude Code, treating warnings as errors.

One warning is accepted: claude.ai refuses plugins with a bin/ folder. This marketplace is added in
Claude Code, which loads bin/, and the launcher must be there so that the skills find the server.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import cast

ACCEPTED_WARNING_PATHS = {"bin"}


def findings(report: dict[str, object]) -> list[str]:
    sections = [cast("dict[str, object]", report["manifest"]), *cast("list[dict[str, object]]", report.get("contents", []))]
    found: list[str] = []
    for section in sections:
        errors = cast("list[dict[str, object]]", section["errors"])
        warnings = cast("list[dict[str, object]]", section["warnings"])
        found.extend(f"error {error.get('path')}: {error.get('message')}" for error in errors)
        found.extend(
            f"warning {warning.get('path')}: {warning.get('message')}"
            for warning in warnings
            if warning.get("path") not in ACCEPTED_WARNING_PATHS
        )
    return found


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
        result = subprocess.run(
            [claude, "plugin", "validate", "--strict", "--json", str(target)], capture_output=True, text=True, check=False
        )
        problems = findings(cast("dict[str, object]", json.loads(result.stdout)))
        if problems:
            print(f"FAIL: {target}", *problems, sep="\n  ")
            failed = True
    return int(failed)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # A crash is a technical failure, never a FAIL verdict.
        print(f"ERROR: {type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(2) from error
