from __future__ import annotations

import base64
import json
import sys
import tempfile
import unittest
from importlib import import_module
from pathlib import Path
from typing import TYPE_CHECKING, cast, final

sys.path.insert(0, str(Path(__file__).resolve().parent))

if TYPE_CHECKING:
    from . import update_packages as subject
else:
    subject = import_module("update_packages")


def load(text: str) -> dict[str, object]:
    return cast("dict[str, object]", json.loads(text))


def sums(name: str, tag: str) -> str:
    return "".join(f"{index:064x}  {name}-{tag}-{target}.tar.gz\n" for index, target in enumerate(subject.TARGETS, start=1))


@final
class FakeGitHub:
    def __init__(self, tags: dict[str, str]) -> None:
        self.tags = tags

    def __call__(self, url: str) -> bytes:
        for server in subject.SERVERS:
            tag = self.tags[server.name]
            api = f"https://api.github.com/repos/why-first/{server.name}"
            if url == f"{api}/releases/latest":
                return json.dumps({"tag_name": tag}).encode()
            if url == f"https://github.com/why-first/{server.name}/releases/download/{tag}/SHA256SUMS":
                return sums(server.name, tag).encode()
            for skill in server.skills:
                if url == f"{api}/contents/skills/{skill}?ref={tag}":
                    return json.dumps([{"name": "SKILL.md", "type": "file"}]).encode()
                if url == f"https://raw.githubusercontent.com/why-first/{server.name}/{tag}/skills/{skill}/SKILL.md":
                    return f"# {skill} at {tag}\n".encode()
        raise AssertionError(f"unexpected request: {url}")


class NixReleaseTest(unittest.TestCase):
    def test_converts_every_checksum_to_a_sri_hash(self) -> None:
        server = subject.SERVERS[0]
        release = load(subject.nix_release(server, "v1.2.3", subject.parse_checksums(sums(server.name, "v1.2.3"))))
        hashes = cast("dict[str, str]", release["hashes"])
        self.assertEqual(release["version"], "1.2.3")
        expected = "sha256-" + base64.b64encode(bytes.fromhex(f"{1:064x}")).decode()
        self.assertEqual(hashes["aarch64-apple-darwin"], expected)
        self.assertEqual(set(hashes), set(subject.TARGETS))

    def test_refuses_a_release_without_an_archive_for_a_platform(self) -> None:
        server = subject.SERVERS[0]
        incomplete = subject.parse_checksums(sums(server.name, "v1.2.3"))
        _ = incomplete.pop(f"{server.name}-v1.2.3-x86_64-unknown-linux-gnu.tar.gz")
        with self.assertRaises(ValueError):
            _ = subject.nix_release(server, "v1.2.3", incomplete)


class PluginTest(unittest.TestCase):
    def test_manifest_starts_the_executable_from_path(self) -> None:
        server = subject.SERVERS[0]
        manifest = load(subject.plugin_manifest(server, "1.2.3"))
        self.assertEqual(manifest["version"], "1.2.3")
        self.assertEqual(manifest["mcpServers"], {server.mcp_name: {"command": server.name}})

    def test_marketplace_lists_every_plugin_folder(self) -> None:
        plugins = cast("list[dict[str, str]]", load(subject.marketplace())["plugins"])
        self.assertEqual([plugin["source"] for plugin in plugins], [f"./plugins/{server.name}" for server in subject.SERVERS])


class UpdateTest(unittest.TestCase):
    def test_writes_files_then_reports_only_changes(self) -> None:
        tags = {server.name: "v1.0.0" for server in subject.SERVERS}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(subject.update(root, FakeGitHub(tags)), [f"{server.name} to 1.0.0" for server in subject.SERVERS])
            self.assertEqual(subject.update(root, FakeGitHub(tags)), [])
            tags["why-mcp"] = "v1.1.0"
            self.assertEqual(subject.update(root, FakeGitHub(tags)), ["why-mcp to 1.1.0"])
            skill = root / "plugins/why-mcp/skills/why-feedback-review/SKILL.md"
            self.assertEqual(skill.read_text(encoding="utf-8"), "# why-feedback-review at v1.1.0\n")
            self.assertTrue((root / ".claude-plugin/marketplace.json").is_file())


if __name__ == "__main__":
    _ = unittest.main()
