from __future__ import annotations

import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from importlib import import_module
from pathlib import Path
from typing import TYPE_CHECKING, cast

sys.path.insert(0, str(Path(__file__).resolve().parent))

if TYPE_CHECKING:
    from . import publish_registry as subject
    from . import update_packages as packages
else:
    subject = import_module("publish_registry")
    packages = import_module("update_packages")

ROOT = Path(__file__).resolve().parents[2]
SERVER = packages.SERVERS[0]
LAUNCHER = b"#!/bin/sh\necho launcher\n"


def load(text: str) -> dict[str, object]:
    return cast("dict[str, object]", json.loads(text))


class BundleTest(unittest.TestCase):
    def test_holds_the_manifest_and_the_executable_launcher(self) -> None:
        with zipfile.ZipFile(io.BytesIO(subject.bundle(SERVER, "1.2.3", LAUNCHER))) as archive:
            self.assertEqual(archive.namelist(), ["manifest.json", f"server/{SERVER.name}"])
            self.assertEqual(archive.read(f"server/{SERVER.name}"), LAUNCHER)
            self.assertEqual(archive.getinfo(f"server/{SERVER.name}").external_attr >> 16 & 0o777, 0o755)
            manifest = load(archive.read("manifest.json").decode())
        server = cast("dict[str, object]", manifest["server"])
        self.assertEqual((manifest["version"], server["type"], server["entry_point"]), ("1.2.3", "binary", f"server/{SERVER.name}"))
        self.assertEqual(cast("dict[str, object]", manifest["compatibility"])["platforms"], ["darwin", "linux"])

    def test_yields_the_same_bytes_for_the_same_plugin(self) -> None:
        self.assertEqual(subject.bundle(SERVER, "1.2.3", LAUNCHER), subject.bundle(SERVER, "1.2.3", LAUNCHER))
        self.assertNotEqual(subject.bundle(SERVER, "1.2.3", LAUNCHER), subject.bundle(SERVER, "1.2.4", LAUNCHER))


class ServerJsonTest(unittest.TestCase):
    def test_points_the_registry_at_the_bundle_of_the_release(self) -> None:
        entry = load(subject.server_json(SERVER, "1.2.3", "a" * 64))
        package = cast("list[dict[str, object]]", entry["packages"])[0]
        self.assertEqual(entry["name"], f"io.github.why-first/{SERVER.name}")
        self.assertEqual(package["registryType"], "mcpb")
        self.assertEqual(package["fileSha256"], "a" * 64)
        self.assertEqual(
            package["identifier"],
            f"https://github.com/why-first/packages/releases/download/{SERVER.name}-v1.2.3/{SERVER.name}.mcpb",
        )

    def test_keeps_every_description_within_the_registry_limit(self) -> None:
        for server in packages.SERVERS:
            self.assertLessEqual(len(server.description), 100, server.name)
            self.assertIn("mcp", server.name)


class WriteEntryTest(unittest.TestCase):
    def test_writes_a_checksum_that_matches_the_committed_plugin_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            tag = subject.write_entry(ROOT, out, SERVER)
            content = (out / SERVER.name / f"{SERVER.name}.mcpb").read_bytes()
            entry = load((out / SERVER.name / "server.json").read_text(encoding="utf-8"))
            package = cast("list[dict[str, object]]", entry["packages"])[0]
            self.assertEqual(package["fileSha256"], hashlib.sha256(content).hexdigest())
            self.assertEqual(tag, f"{SERVER.name}-v{entry['version']}")


if __name__ == "__main__":
    _ = unittest.main()
