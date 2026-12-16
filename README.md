# Why First Packages

[![build](https://github.com/why-first/packages/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/why-first/packages/actions/workflows/ci.yml) [![license](https://img.shields.io/badge/license-Apache%202.0-3949ab.svg)](LICENSE)

The MCP servers of Why First, [Why MCP](https://github.com/why-first/why-mcp) and [Agent Feedback MCP](https://github.com/why-first/agent-feedback-mcp), as Claude Code plugins, Nix packages and MCP bundles for the MCP Registry. Pick one of the three, or the [Homebrew tap](https://github.com/why-first/homebrew-tap).

## Claude Code plugin

```text
/plugin marketplace add why-first/packages
/plugin install why-mcp@why-first
/plugin install agent-feedback-mcp@why-first
```

Nothing else to install: on its first start, the plugin downloads the server for your platform, macOS or Linux on ARM or Intel. It registers the server with Claude Code and adds the server's review skill. On NixOS, use the Nix package instead.

Claude Code does not update plugins from this marketplace on its own: turn on auto-update for `why-first` under `/plugin` → Marketplaces, or run `/plugin marketplace update why-first`.

The plugin's tools are named `mcp__plugin_why-mcp_why__*` and `mcp__plugin_agent-feedback-mcp_agent-feedback__*`. Permission rules and hooks written for a server registered by hand do not match them.

## MCP Registry

Both servers are listed in the [official MCP Registry](https://registry.modelcontextprotocol.io) as `io.github.why-first/why-mcp` and `io.github.why-first/agent-feedback-mcp`. A client that installs from the registry, or opens MCP bundles (`.mcpb`), finds the server there. Each release of this repository carries the bundle of one server version, `why-mcp.mcpb` or `agent-feedback-mcp.mcpb`, which you can also download and open yourself.

The bundle is the launcher of the plugin: on its first start it downloads the server for your platform, macOS or Linux on ARM or Intel, checks its checksum and keeps it in `~/.why-first/<server>/`. The bundle updates when you install its next version.

## Nix

On Apple Silicon Macs and on Linux:

```bash
nix profile install github:why-first/packages#why-mcp
nix profile install github:why-first/packages#agent-feedback-mcp
```

`nix profile upgrade --all` brings new releases. In a flake, for example with nix-darwin or Home Manager, add the input and its overlay, then use `pkgs.why-mcp` and `pkgs.agent-feedback-mcp`:

```nix
inputs.why-first.url = "github:why-first/packages";
inputs.why-first.inputs.nixpkgs.follows = "nixpkgs";
# …
nixpkgs.overlays = [ inputs.why-first.overlays.default ];
```

Each package has its example configuration in `share/<server>/`.

## Configuration

Configure each server, and with Nix also register it with your agent, as its install guide describes: [Why MCP](https://github.com/why-first/why-mcp#install), [Agent Feedback MCP](https://github.com/why-first/agent-feedback-mcp#install).

## Problems

Report a problem with a server in its repository, and a problem with a plugin or a package [here](https://github.com/why-first/packages/issues).
