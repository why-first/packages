"""Start every plugin launcher twice with an empty data folder and check that its server answers."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import cast

REQUEST = (
    json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "launcher", "version": "1"}},
        }
    )
    + "\n"
)


def problems(launcher: Path) -> list[str]:
    server = launcher.name
    release = cast("dict[str, str]", json.loads(Path("nix", f"{server}.json").read_text()))
    with tempfile.TemporaryDirectory() as temporary:
        data = Path(temporary, "data")
        environment = {**os.environ, "CLAUDE_PLUGIN_DATA": str(data), release["homeVariable"]: str(Path(temporary, "home"))}
        found: list[str] = []
        for start in ("first", "second"):
            result = subprocess.run(
                [str(launcher.resolve())], input=REQUEST, capture_output=True, text=True, env=environment, timeout=240, check=False
            )
            if '"protocolVersion"' not in result.stdout:
                found.append(f"the {start} start gave no initialize answer: {result.stderr.strip()}")
            if start == "second" and "downloading" in result.stderr:
                found.append("the second start downloaded the server again")
            if start == "first" and not os.access(data / release["version"] / server, os.X_OK):
                found.append(f"no cached server below {release['version']}/ after the first start")
        return found


def main() -> int:
    launchers = sorted(Path("plugins").glob("*/bin/*"))
    if not launchers:
        print("ERROR: no launcher below plugins/", file=sys.stderr)
        return 2
    failed = False
    for launcher in launchers:
        found = problems(launcher)
        if found:
            print(f"FAIL: {launcher}", *found, sep="\n  ")
            failed = True
    return int(failed)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # A crash is a technical failure, never a FAIL verdict.
        print(f"ERROR: {type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(2) from error
