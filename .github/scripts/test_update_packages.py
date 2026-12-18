from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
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

ROOT = Path(__file__).resolve().parents[2]


def load(text: str) -> dict[str, object]:
    return cast("dict[str, object]", json.loads(text))


def sums(name: str, tag: str) -> str:
    return "".join(f"{index:064x}  {name}-{tag}-{target}.tar.gz\n" for index, target in enumerate(subject.TARGETS, start=1))


def release(version: str = "1.2.3") -> subject.Release:
    checksums = {target: f"{index:064x}" for index, target in enumerate(subject.TARGETS, start=1)}
    return subject.Release(version, checksums, {"review/SKILL.md": b"# review\n"})


@final
class FakeGitHub:
    def __init__(self, tags: dict[str, str]) -> None:
        self.tags = tags
        self.skill = "# {skill} at {tag}\n"
        self.nested_skill = False

    def skill_responses(self, server: subject.Server, tag: str, skill: str) -> dict[str, bytes]:
        api = f"https://api.github.com/repos/why-first/{server.name}/contents/skills/{skill}"
        raw = f"https://raw.githubusercontent.com/why-first/{server.name}/{tag}/skills/{skill}"
        entries = [{"name": "SKILL.md", "type": "file"}]
        responses = {f"{raw}/SKILL.md": self.skill.format(skill=skill, tag=tag).encode()}
        if self.nested_skill:
            entries.append({"name": "scripts", "type": "dir"})
            responses[f"{api}/scripts?ref={tag}"] = json.dumps([{"name": "example.sh", "type": "file"}]).encode()
            responses[f"{raw}/scripts/example.sh"] = b"#!/bin/sh\n"
        responses[f"{api}?ref={tag}"] = json.dumps(entries).encode()
        return responses

    def __call__(self, url: str) -> bytes:
        for server in subject.SERVERS:
            tag = self.tags.get(server.name)
            if tag is None:
                continue
            api = f"https://api.github.com/repos/why-first/{server.name}"
            if url == f"{api}/releases/latest":
                return json.dumps({"tag_name": tag}).encode()
            if url == f"https://github.com/why-first/{server.name}/releases/download/{tag}/SHA256SUMS":
                return sums(server.name, tag).encode()
            for skill in server.skills:
                responses = self.skill_responses(server, tag, skill)
                if url in responses:
                    return responses[url]
        raise OSError(f"HTTP 404: {url}")


class NixReleaseTest(unittest.TestCase):
    def test_lists_a_sri_hash_for_every_nix_platform(self) -> None:
        data = load(subject.nix_release(subject.SERVERS[0], release()))
        hashes = cast("dict[str, str]", data["hashes"])
        self.assertEqual(data["version"], "1.2.3")
        self.assertEqual(set(hashes), set(subject.NIX_TARGETS))
        self.assertEqual(hashes["aarch64-apple-darwin"], "sha256-" + base64.b64encode(bytes.fromhex(f"{1:064x}")).decode())

    def test_refuses_a_release_without_an_archive_for_a_platform(self) -> None:
        server = subject.SERVERS[0]
        incomplete = subject.parse_checksums(sums(server.name, "v1.2.3"))
        _ = incomplete.pop(f"{server.name}-v1.2.3-x86_64-unknown-linux-musl.tar.gz")
        with self.assertRaises(ValueError):
            _ = subject.target_checksums(server, "1.2.3", incomplete)


def archives(folder: Path, server: subject.Server) -> subject.Release:
    """Write a fake release archive per target into folder and return the release with their checksums."""
    checksums: dict[str, str] = {}
    content = b'#!/bin/sh\necho "fake $*"\n'
    for target in subject.TARGETS:
        name = f"{server.name}-v1.2.3-{target}"
        with tarfile.open(folder / f"{name}.tar.gz", "w:gz") as archive:
            info = tarfile.TarInfo(f"{name}/{server.name}")
            info.size = len(content)
            info.mode = 0o755
            archive.addfile(info, io.BytesIO(content))
        checksums[target] = hashlib.sha256((folder / f"{name}.tar.gz").read_bytes()).hexdigest()
    return subject.Release("1.2.3", checksums, {})


def run_launcher(folder: Path, found: subject.Release) -> subprocess.CompletedProcess[str]:
    server = subject.SERVERS[0]
    script = folder / "launcher"
    _ = script.write_text(subject.launcher(server, found, folder.as_uri()), encoding="utf-8")
    environment = {**os.environ, "CLAUDE_PLUGIN_DATA": str(folder / "data")}
    return subprocess.run(["/bin/sh", str(script), "--version"], capture_output=True, text=True, env=environment, check=False)


class LauncherTest(unittest.TestCase):
    def test_downloads_once_then_starts_the_executable(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            found = archives(folder, subject.SERVERS[0])
            first = run_launcher(folder, found)
            self.assertEqual((first.returncode, first.stdout), (0, "fake --version\n"))
            self.assertIn("downloading 1.2.3", first.stderr)
            second = run_launcher(folder, found)
            self.assertEqual((second.returncode, second.stdout, second.stderr), (0, "fake --version\n", ""))
            self.assertEqual([path.name for path in (folder / "data").iterdir()], ["1.2.3"])

    def test_removes_other_versions_after_a_download(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "data/1.0.0").mkdir(parents=True)
            self.assertEqual(run_launcher(folder, archives(folder, subject.SERVERS[0])).returncode, 0)
            self.assertEqual([path.name for path in (folder / "data").iterdir()], ["1.2.3"])

    def test_refuses_a_download_that_does_not_match_its_checksum(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            _ = archives(folder, subject.SERVERS[0])
            result = run_launcher(folder, subject.Release("1.2.3", dict.fromkeys(subject.TARGETS, "0" * 64), {}))
            self.assertEqual(result.returncode, 1)
            self.assertIn("does not match its checksum", result.stderr)
            self.assertFalse((folder / "data/1.2.3" / subject.SERVERS[0].name).exists())


class PluginTest(unittest.TestCase):
    def test_manifest_starts_the_bundled_launcher(self) -> None:
        server = subject.SERVERS[0]
        manifest = load(subject.plugin_manifest(server, "1.2.3"))
        self.assertEqual(manifest["version"], "1.2.3")
        self.assertEqual(manifest["mcpServers"], {server.mcp_name: {"command": f"${{CLAUDE_PLUGIN_ROOT}}/bin/{server.name}"}})

    def test_marketplace_lists_every_plugin_folder(self) -> None:
        plugins = cast("list[dict[str, str]]", load(subject.marketplace())["plugins"])
        self.assertEqual([plugin["source"] for plugin in plugins], [f"./plugins/{server.name}" for server in subject.SERVERS])


def plugin_version(root: Path, name: str) -> object:
    return load((root / f"plugins/{name}/.claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]


def tags() -> dict[str, str]:
    return {server.name: "v1.0.0" for server in subject.SERVERS}


class UpdateTest(unittest.TestCase):
    def test_copies_nested_skill_files_and_removes_them_when_the_release_drops_them(self) -> None:
        github = FakeGitHub(tags())
        github.nested_skill = True
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _changes, errors = subject.update(root, github)
            self.assertEqual(errors, [])
            scripts = root / "plugins/agent-feedback-mcp/skills/agent-feedback-review/scripts"
            self.assertEqual((scripts / "example.sh").read_bytes(), b"#!/bin/sh\n")
            github.nested_skill = False
            _changes, errors = subject.update(root, github)
            self.assertEqual(errors, [])
            self.assertFalse(scripts.exists())

    def test_writes_files_then_reports_only_changes(self) -> None:
        github = FakeGitHub(tags())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            expected = ["regenerate the marketplace", *(f"update {server.name} to 1.0.0" for server in subject.SERVERS)]
            self.assertEqual(subject.update(root, github), (expected, []))
            self.assertEqual(subject.update(root, github), ([], []))
            github.tags["why-mcp"] = "v1.1.0"
            self.assertEqual(subject.update(root, github), (["update why-mcp to 1.1.0"], []))
            skill = root / "plugins/why-mcp/skills/why-feedback-review/SKILL.md"
            self.assertEqual(skill.read_text(encoding="utf-8"), "# why-feedback-review at v1.1.0\n")
            self.assertTrue(os.access(root / "plugins/why-mcp/bin/why-mcp", os.X_OK))

    def test_bumps_the_packaging_revision_when_a_plugin_changes_within_a_release(self) -> None:
        github = FakeGitHub(tags())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _ = subject.update(root, github)
            github.skill = "# {skill} at {tag}, corrected\n"
            self.assertEqual(subject.update(root, github), (["regenerate why-mcp", "regenerate agent-feedback-mcp"], []))
            self.assertEqual(plugin_version(root, "why-mcp"), "1.0.0+1")
            github.tags["why-mcp"] = "v1.1.0"
            _ = subject.update(root, github)
            self.assertEqual(plugin_version(root, "why-mcp"), "1.1.0")

    def test_removes_files_the_release_no_longer_has(self) -> None:
        github = FakeGitHub(tags())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _ = subject.update(root, github)
            stale = root / "plugins/why-mcp/skills/why-feedback-review/old.md"
            _ = stale.write_text("old\n", encoding="utf-8")
            _ = subject.update(root, github)
            self.assertFalse(stale.exists())

    def test_updates_the_other_servers_when_one_release_is_broken(self) -> None:
        github = FakeGitHub(tags())
        del github.tags["why-mcp"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            changes, errors = subject.update(root, github)
            self.assertEqual(changes, ["regenerate the marketplace", "update agent-feedback-mcp to 1.0.0"])
            self.assertEqual(len(errors), 1)
            self.assertTrue(errors[0].startswith("why-mcp: "))
            self.assertFalse((root / "plugins/why-mcp").exists())

    def test_removes_a_server_that_left_the_list(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "plugins/gone-mcp").mkdir(parents=True)
            (root / "nix").mkdir()
            _ = (root / "nix/gone-mcp.json").write_text("{}\n", encoding="utf-8")
            changes, _errors = subject.update(root, FakeGitHub(tags()))
            self.assertIn("remove gone-mcp", changes)
            self.assertFalse((root / "plugins/gone-mcp").exists())
            self.assertFalse((root / "nix/gone-mcp.json").exists())


class CommittedFilesTest(unittest.TestCase):
    def test_match_the_generator_for_their_release(self) -> None:
        self.assertEqual((ROOT / ".claude-plugin/marketplace.json").read_text(encoding="utf-8"), subject.marketplace())
        self.assertEqual(sorted(path.name for path in (ROOT / "plugins").iterdir()), sorted(server.name for server in subject.SERVERS))
        for server in subject.SERVERS:
            folder = ROOT / "plugins" / server.name
            committed = subject.read_tree(folder)
            launcher = committed[Path("bin") / server.name].decode()
            checksums = dict(re.findall(r"target=(\S+) sha256=([0-9a-f]{64})", launcher))
            version = load(committed[Path(".claude-plugin/plugin.json")].decode())["version"]
            skills = {str(path.relative_to("skills")): content for path, content in committed.items() if path.parts[0] == "skills"}
            found = subject.Release(str(version).partition("+")[0], checksums, skills)
            self.assertEqual(committed, subject.plugin_files(server, found, str(version)), f"regenerate {server.name}")
            nix = (ROOT / "nix" / f"{server.name}.json").read_text(encoding="utf-8")
            self.assertEqual(nix, subject.nix_release(server, found), f"regenerate {server.name}")
            self.assertTrue(os.access(folder / "bin" / server.name, os.X_OK), f"{server.name}: launcher not executable")


if __name__ == "__main__":
    _ = unittest.main()
