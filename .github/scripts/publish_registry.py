"""Build the MCPB bundle and the MCP Registry entry of each server from its Claude Code plugin.

The bundle holds the launcher of the plugin, which downloads and verifies the server on first use, so one
bundle serves every platform. It carries the version of the server, not the packaging revision of the plugin,
and is stored without compression, so that the same plugin always yields the same bytes. A published bundle
never changes: with `--keep`, a bundle already in the output folder, downloaded from its release, is kept and
its checksum goes into the entry. Writes `<out>/<server>/<server>.mcpb` and `<out>/<server>/server.json`, and
prints `<server> <release tag>` per server for the workflow, which attaches the bundle to that release of this
repository and publishes the entry.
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

REGISTRY_SCHEMA = "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json"
# The launcher keeps the server below the folder this variable names. Claude Code sets it for a plugin; the bundle sets it itself.
DATA_VARIABLE = "CLAUDE_PLUGIN_DATA"
FIXED_TIME = (1980, 1, 1, 0, 0, 0)


def release_tag(server: packages.Server, version: str) -> str:
    return f"{server.name}-v{version}"


def bundle_url(server: packages.Server, version: str) -> str:
    return f"https://github.com/{packages.OWNER}/packages/releases/download/{release_tag(server, version)}/{server.name}.mcpb"


def bundle_manifest(server: packages.Server, version: str) -> str:
    entry_point = f"server/{server.name}"
    manifest: dict[str, object] = {
        "manifest_version": "0.3",
        "name": server.name,
        "display_name": server.display_name,
        "version": version,
        "description": server.description,
        "author": {"name": "Why First", "url": f"https://github.com/{packages.OWNER}"},
        "homepage": f"https://github.com/{packages.OWNER}/{server.name}",
        "repository": {"type": "git", "url": f"https://github.com/{packages.OWNER}/{server.name}"},
        "license": "Apache-2.0",
        "keywords": ["mcp", "coding-agents"],
        "server": {
            "type": "binary",
            "entry_point": entry_point,
            "mcp_config": {
                "command": f"${{__dirname}}/{entry_point}",
                "args": [],
                "env": {DATA_VARIABLE: f"${{HOME}}/.cache/{packages.OWNER}/{server.name}"},
            },
        },
        "compatibility": {"platforms": ["darwin", "linux"]},
    }
    return json.dumps(manifest, indent=2) + "\n"


def bundle(server: packages.Server, version: str, launcher: bytes) -> bytes:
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


def server_json(server: packages.Server, version: str, sha256: str) -> str:
    entry = {
        "$schema": REGISTRY_SCHEMA,
        "name": f"io.github.{packages.OWNER}/{server.name}",
        "description": server.description,
        "repository": {"url": f"https://github.com/{packages.OWNER}/{server.name}", "source": "github"},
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


def write_entry(root: Path, out: Path, server: packages.Server, *, keep: bool = False) -> str:
    folder = root / "plugins" / server.name
    manifest = cast("dict[str, object]", json.loads((folder / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")))
    version = str(manifest["version"]).partition("+")[0]
    target = out / server.name
    target.mkdir(parents=True, exist_ok=True)
    path = target / f"{server.name}.mcpb"
    if not (keep and path.exists()):
        _ = path.write_bytes(bundle(server, version, (folder / "bin" / server.name).read_bytes()))
    sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
    _ = (target / "server.json").write_text(server_json(server, version, sha256), encoding="utf-8")
    return release_tag(server, version)


def main(out: str, *, keep: bool) -> int:
    for server in packages.SERVERS:
        print(server.name, write_entry(Path(), Path(out), server, keep=keep))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], keep="--keep" in sys.argv[2:]))
