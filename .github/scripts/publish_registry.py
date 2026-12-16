"""Build the MCPB bundle and the MCP Registry entry of each server from its Claude Code plugin.

The bundle holds the launcher of the plugin, which downloads and verifies the server on first use, so one
bundle serves every platform. The bundle is stored without compression, so that the same plugin always
yields the same bytes and the same checksum. Writes `<out>/<server>/<server>.mcpb` and
`<out>/<server>/server.json`, and prints `<server> <release tag>` per server for the workflow, which
attaches the bundle to that release of this repository and publishes the entry.
"""

import hashlib
import io
import json
import sys
import zipfile
from importlib import import_module
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from . import update_packages as packages
else:
    packages = import_module("update_packages")

OWNER = packages.OWNER
SERVERS = packages.SERVERS
Server = packages.Server

REGISTRY_SCHEMA = "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json"
# The launcher keeps the server below this folder; the bundle sets it because no Claude Code plugin runs it.
DATA_VARIABLE = "CLAUDE_PLUGIN_DATA"
FIXED_TIME = (1980, 1, 1, 0, 0, 0)


def release_tag(server: Server, version: str) -> str:
    return f"{server.name}-v{version}"


def bundle_url(server: Server, version: str) -> str:
    return f"https://github.com/{OWNER}/packages/releases/download/{release_tag(server, version)}/{server.name}.mcpb"


def bundle_manifest(server: Server, version: str) -> str:
    entry_point = f"server/{server.name}"
    manifest: dict[str, object] = {
        "manifest_version": "0.3",
        "name": server.name,
        "display_name": server.display_name,
        "version": version,
        "description": server.description,
        "author": {"name": "Why First", "url": f"https://github.com/{OWNER}"},
        "homepage": f"https://github.com/{OWNER}/{server.name}",
        "repository": {"type": "git", "url": f"https://github.com/{OWNER}/{server.name}"},
        "license": "Apache-2.0",
        "keywords": ["mcp", "coding-agents"],
        "server": {
            "type": "binary",
            "entry_point": entry_point,
            "mcp_config": {
                "command": f"${{__dirname}}/{entry_point}",
                "args": [],
                "env": {DATA_VARIABLE: f"${{HOME}}/.{OWNER}/{server.name}"},
            },
        },
        "compatibility": {"platforms": ["darwin", "linux"]},
    }
    return json.dumps(manifest, indent=2) + "\n"


def bundle(server: Server, version: str, launcher: bytes) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        for name, content, mode in (
            ("manifest.json", bundle_manifest(server, version).encode(), 0o644),
            (f"server/{server.name}", launcher, 0o755),
        ):
            info = zipfile.ZipInfo(name, FIXED_TIME)
            info.create_system = 3
            info.external_attr = (0o100000 | mode) << 16
            archive.writestr(info, content)
    return buffer.getvalue()


def server_json(server: Server, version: str, sha256: str) -> str:
    entry = {
        "$schema": REGISTRY_SCHEMA,
        "name": f"io.github.{OWNER}/{server.name}",
        "description": server.description,
        "repository": {"url": f"https://github.com/{OWNER}/{server.name}", "source": "github"},
        "version": version,
        "packages": [
            {
                "registryType": "mcpb",
                "identifier": bundle_url(server, version),
                "version": version,
                "fileSha256": sha256,
                "transport": {"type": "stdio"},
            }
        ],
    }
    return json.dumps(entry, indent=2) + "\n"


def write_entry(root: Path, out: Path, server: Server) -> str:
    folder = root / "plugins" / server.name
    manifest = cast("dict[str, object]", json.loads((folder / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")))
    version = str(manifest["version"])
    content = bundle(server, version, (folder / "bin" / server.name).read_bytes())
    target = out / server.name
    target.mkdir(parents=True, exist_ok=True)
    _ = (target / f"{server.name}.mcpb").write_bytes(content)
    _ = (target / "server.json").write_text(server_json(server, version, hashlib.sha256(content).hexdigest()), encoding="utf-8")
    return release_tag(server, version)


def main(out: str) -> int:
    for server in SERVERS:
        print(server.name, write_entry(Path(), Path(out), server))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
