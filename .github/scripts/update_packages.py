"""Point the Nix packages and Claude Code plugins at the latest published release of each server.

The hashes come from the SHA256SUMS asset of the release, so no archive is downloaded. The skills of a
plugin are copied from the release tag of its server. Prints "<server> to <version>" for every server
whose files changed.
"""

import base64
import json
import os
import sys
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from http.client import HTTPResponse

OWNER = "why-first"
CHECKSUM_FIELDS = 2  # A SHA256SUMS line is "<hex>  <file>".
TARGETS = ("aarch64-apple-darwin", "x86_64-apple-darwin", "aarch64-unknown-linux-gnu", "x86_64-unknown-linux-gnu")


@dataclass(frozen=True)
class Server:
    name: str
    mcp_name: str
    description: str
    skills: tuple[str, ...]


SERVERS = (
    Server("why-mcp", "why", "Serves the Why of repositories to coding agents as a searchable graph", ("why-feedback-review",)),
    Server(
        "agent-feedback-mcp",
        "agent-feedback",
        "Lets coding agents report friction after each iteration",
        ("agent-feedback-review",),
    ),
)

Fetch = Callable[[str], bytes]


def github_get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with cast("HTTPResponse", urllib.request.urlopen(request, timeout=30)) as response:
        return response.read()


def parse_checksums(text: str) -> dict[str, str]:
    checksums: dict[str, str] = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) == CHECKSUM_FIELDS:
            digest, file = fields
            checksums[file.lstrip("*")] = digest
    return checksums


def nix_release(server: Server, tag: str, checksums: dict[str, str]) -> str:
    hashes: dict[str, str] = {}
    for target in TARGETS:
        file = f"{server.name}-{tag}-{target}.tar.gz"
        if file not in checksums:
            raise ValueError(f"{server.name} {tag}: SHA256SUMS lists no {file}")
        hashes[target] = "sha256-" + base64.b64encode(bytes.fromhex(checksums[file])).decode()
    return json.dumps({"version": tag.removeprefix("v"), "hashes": hashes}, indent=2) + "\n"


def plugin_manifest(server: Server, version: str) -> str:
    manifest = {
        "name": server.name,
        "version": version,
        "description": server.description,
        "author": {"name": "Why First"},
        "homepage": f"https://github.com/{OWNER}/{server.name}",
        "repository": f"https://github.com/{OWNER}/packages",
        "license": "Apache-2.0",
        "mcpServers": {server.mcp_name: {"command": server.name}},
    }
    return json.dumps(manifest, indent=2) + "\n"


def marketplace() -> str:
    catalog = {
        "name": OWNER,
        "owner": {"name": "Why First"},
        "metadata": {"description": "MCP servers and review skills of Why First"},
        "plugins": [{"name": server.name, "source": f"./plugins/{server.name}", "description": server.description} for server in SERVERS],
    }
    return json.dumps(catalog, indent=2) + "\n"


def latest_tag(server: Server, fetch: Fetch) -> str:
    release = cast("dict[str, object]", json.loads(fetch(f"https://api.github.com/repos/{OWNER}/{server.name}/releases/latest")))
    tag = release.get("tag_name")
    if not isinstance(tag, str):
        raise TypeError(f"{server.name}: the latest release has no tag")
    return tag


def skill_files(server: Server, tag: str, skill: str, fetch: Fetch) -> dict[str, bytes]:
    listing = cast(
        "list[dict[str, object]]",
        json.loads(fetch(f"https://api.github.com/repos/{OWNER}/{server.name}/contents/skills/{skill}?ref={tag}")),
    )
    files: dict[str, bytes] = {}
    for entry in listing:
        if entry.get("type") != "file":
            raise ValueError(f"{server.name} {tag}: skills/{skill} holds a folder, which the copy does not support")
        name = str(entry["name"])
        files[name] = fetch(f"https://raw.githubusercontent.com/{OWNER}/{server.name}/{tag}/skills/{skill}/{name}")
    return files


def server_files(server: Server, tag: str, fetch: Fetch) -> dict[Path, bytes]:
    checksums = parse_checksums(fetch(f"https://github.com/{OWNER}/{server.name}/releases/download/{tag}/SHA256SUMS").decode())
    plugin = Path("plugins") / server.name
    files = {
        Path("nix") / f"{server.name}.json": nix_release(server, tag, checksums).encode(),
        plugin / ".claude-plugin" / "plugin.json": plugin_manifest(server, tag.removeprefix("v")).encode(),
    }
    for skill in server.skills:
        for name, content in skill_files(server, tag, skill, fetch).items():
            files[plugin / "skills" / skill / name] = content
    return files


def write_if_changed(path: Path, content: bytes) -> bool:
    if path.exists() and path.read_bytes() == content:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    _ = path.write_bytes(content)
    return True


def update(root: Path, fetch: Fetch) -> list[str]:
    _ = write_if_changed(root / ".claude-plugin" / "marketplace.json", marketplace().encode())
    changed: list[str] = []
    for server in SERVERS:
        tag = latest_tag(server, fetch)
        written = [write_if_changed(root / path, content) for path, content in server_files(server, tag, fetch).items()]
        if any(written):
            changed.append(f"{server.name} to {tag.removeprefix('v')}")
    return changed


def main() -> int:
    for change in update(Path(), github_get):
        print(change)
    return 0


if __name__ == "__main__":
    sys.exit(main())
