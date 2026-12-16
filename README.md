# Why First Packages

[![build](https://github.com/why-first/packages/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/why-first/packages/actions/workflows/ci.yml) [![license](https://img.shields.io/badge/license-Apache%202.0-3949ab.svg)](https://opensource.org/licenses/Apache-2.0)

Nix packages and Claude Code plugins for the MCP servers of Why First. For Homebrew, see the [Why First tap](https://github.com/why-first/homebrew-tap).

## Why MCP

Serves the Why of your repositories to coding agents. See [why-mcp](https://github.com/why-first/why-mcp) for configuration.

```bash
nix profile install github:why-first/packages#why-mcp
```

```text
/plugin marketplace add why-first/packages
/plugin install why-mcp@why-first
```

## Agent Feedback MCP

Lets coding agents report friction after each iteration. See [agent-feedback-mcp](https://github.com/why-first/agent-feedback-mcp) for configuration.

```bash
nix profile install github:why-first/packages#agent-feedback-mcp
```

```text
/plugin marketplace add why-first/packages
/plugin install agent-feedback-mcp@why-first
```

## Claude Code plugins

A plugin registers its server with Claude Code and adds its review skill. It starts the server by name, so install the executable first and make sure it is on the `PATH` Claude Code sees.
