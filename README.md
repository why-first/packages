# Why First Packages

[![build](https://github.com/why-first/packages/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/why-first/packages/actions/workflows/ci.yml) [![license](https://img.shields.io/badge/license-Apache%202.0-3949ab.svg)](LICENSE)

The MCP servers of Why First, [Why MCP](https://github.com/why-first/why-mcp) and [Agent Feedback MCP](https://github.com/why-first/agent-feedback-mcp), as Claude Code plugins, MCP bundles and Nix packages, on macOS and Linux. With Homebrew, use the [tap](https://github.com/why-first/homebrew-tap). New releases arrive here usually within a day.

## Claude Code plugin

```text
/plugin marketplace add why-first/packages
/plugin install why-mcp@why-first
/plugin install agent-feedback-mcp@why-first
```

The plugin registers the server with Claude Code and adds its review skill. On its first start and after each new server version, it downloads the server for your platform, macOS or Linux on ARM or Intel.

Claude Code does not update plugins from this marketplace on its own. Turn on auto-update for `why-first` under `/plugin` → Marketplaces, or update by hand and restart Claude Code:

```bash
claude plugin marketplace update why-first
claude plugin update why-mcp@why-first
claude plugin update agent-feedback-mcp@why-first
```

The plugin's tools are named `mcp__plugin_why-mcp_why__*` and `mcp__plugin_agent-feedback-mcp_agent-feedback__*`. Permission rules and hooks written for a server registered by hand do not match them.

## MCP bundle

Both servers are listed in the [official MCP Registry](https://registry.modelcontextprotocol.io) as `io.github.why-first/why-mcp` and `io.github.why-first/agent-feedback-mcp`, as MCP bundles (`.mcpb`). You can also download a bundle from the [releases](https://github.com/why-first/packages/releases) and open it in a client that installs MCP bundles, such as Claude Desktop. On its first start, the bundle downloads the server for your platform, checks its checksum and keeps it in `~/.cache/why-first/<server>/`. To update, install the bundle of the next version.

## Nix

On Apple Silicon Macs and on Linux:

```bash
nix profile add github:why-first/packages#why-mcp
nix profile add github:why-first/packages#agent-feedback-mcp
```

`nix profile upgrade why-mcp agent-feedback-mcp` brings new releases. In a flake, for example with nix-darwin or Home Manager, add the input and its overlay, then use `pkgs.why-mcp` and `pkgs.agent-feedback-mcp`:

```nix
inputs.why-first.url = "github:why-first/packages";
inputs.why-first.inputs.nixpkgs.follows = "nixpkgs";
# …
nixpkgs.overlays = [ inputs.why-first.overlays.default ];
```

Each package has its example configuration in `share/<server>/`.

## Configuration

The Nix package also installs the review skill below `share/<server>/skills` of the profile; copy or link it into your agent's skills folder. Configure each server, and with Nix also register it with your agent, as its install guide describes: [Why MCP](https://github.com/why-first/why-mcp#install), [Agent Feedback MCP](https://github.com/why-first/agent-feedback-mcp#install).

## Problems

Report a problem with a server in its repository, and a problem with installing it [here](https://github.com/why-first/packages/issues).
