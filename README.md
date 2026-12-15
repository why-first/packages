# Packages

[![build](https://github.com/why-first/packages/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/why-first/packages/actions/workflows/ci.yml) [![update](https://github.com/why-first/packages/actions/workflows/update-packages.yml/badge.svg?branch=main)](https://github.com/why-first/packages/actions/workflows/update-packages.yml) [![license](https://img.shields.io/badge/license-Apache%202.0-3949ab.svg)](https://opensource.org/licenses/Apache-2.0)

Install the MCP servers of Why First with Nix, and add them with their review skills to Claude Code as plugins.

| Server | What it does |
| --- | --- |
| [Why MCP](https://github.com/why-first/why-mcp) (`why-mcp`) | Serves the Why of your repositories to coding agents. |
| [Agent Feedback MCP](https://github.com/why-first/agent-feedback-mcp) (`agent-feedback-mcp`) | Lets coding agents report friction after each iteration. |

For Homebrew, use the [Why First tap](https://github.com/why-first/homebrew-tap).

## Nix

The flake packages the published release archives for macOS and Linux, on ARM and Intel:

```bash
nix run github:why-first/packages#why-mcp -- --version
nix profile install github:why-first/packages#why-mcp github:why-first/packages#agent-feedback-mcp
```

In your own flake, add the input and use `inputs.why-first.packages.${system}.why-mcp`:

```nix
inputs.why-first.url = "github:why-first/packages";
inputs.why-first.inputs.nixpkgs.follows = "nixpkgs";
```

The example configuration of each server is in `share/<server>/` of its package.

## Claude Code

The marketplace holds one plugin per server. A plugin registers the server with Claude Code and brings its review skill:

```text
/plugin marketplace add why-first/packages
/plugin install why-mcp@why-first
/plugin install agent-feedback-mcp@why-first
```

The plugin starts the executable by name, so install it first, with Homebrew or Nix, and make sure it is on the `PATH` Claude Code sees. Register a server either through its plugin or by hand as its README describes, not both. Configure the servers as their READMEs describe; your configuration and data stay in your home directory.

## How the packages stay current

A workflow checks for new releases once a day. It takes each platform's checksum from the release's `SHA256SUMS`, updates the Nix packages and the plugin versions, and copies the review skills from the release tag, so a new release arrives here within a day.

## Development

```bash
mise install && mise run setup
mise exec -- please sync --yes
```

`.github/scripts/update_packages.py` generates the packages and plugins; see [AGENTS.md](AGENTS.md).

## License

[Apache License 2.0](LICENSE)
