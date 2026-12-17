"""Install every packaged server version from its GitHub release with mise and start it."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import cast

OWNER = "why-first"
REQUEST = (
    json.dumps(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "mise", "version": "1"}},
        }
    )
    + "\n"
)


def problems(mise: str, server: str, release: dict[str, str]) -> list[str]:
    tool = f"github:{OWNER}/{server}@{release['version']}"
    with tempfile.TemporaryDirectory() as temporary:
        folders = {f"MISE_{name}_DIR": str(Path(temporary, name.lower())) for name in ("DATA", "CACHE", "CONFIG", "STATE")}
        environment = {**os.environ, **folders, "MISE_YES": "1", release["homeVariable"]: str(Path(temporary, "home"))}

        def run(*arguments: str, stdin: str = "") -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                [mise, *arguments], input=stdin, capture_output=True, text=True, env=environment, cwd=temporary, timeout=240, check=False
            )

        installed = run("install", tool)
        if installed.returncode != 0:
            return [f"mise install {tool} failed: {installed.stderr.strip()}"]
        found: list[str] = []
        where = Path(run("where", tool).stdout.strip())
        if not any(where.rglob("SKILL.md")):
            found.append(f"no review skill below {where}")
        started = run("exec", tool, "--", server, stdin=REQUEST)
        if '"protocolVersion"' not in started.stdout:
            found.append(f"the server gave no initialize answer: {started.stderr.strip()}")
        return found


def main() -> int:
    mise = shutil.which("mise")
    if mise is None:
        print("ERROR: mise is not on PATH", file=sys.stderr)
        return 2
    releases = sorted(Path("nix").glob("*.json"))
    if not releases:
        print("ERROR: no server in nix/", file=sys.stderr)
        return 2
    failed = False
    for path in releases:
        found = problems(mise, path.stem, cast("dict[str, str]", json.loads(path.read_text())))
        if found:
            print(f"FAIL: {path.stem}", *found, sep="\n  ")
            failed = True
    return int(failed)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:  # A crash is a technical failure, never a FAIL verdict.
        print(f"ERROR: {type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(2) from error
