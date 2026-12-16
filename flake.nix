{
  description = "Why MCP and Agent Feedback MCP, the MCP servers of Why First";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs =
    { nixpkgs, ... }:
    let
      # Nixpkgs no longer evaluates for Intel Macs; they use the Claude Code plugin or Homebrew.
      targets = {
        aarch64-darwin = "aarch64-apple-darwin";
        aarch64-linux = "aarch64-unknown-linux-gnu";
        x86_64-linux = "x86_64-unknown-linux-gnu";
      };
      names = [
        "why-mcp"
        "agent-feedback-mcp"
      ];
      initialize = builtins.toJSON {
        jsonrpc = "2.0";
        id = 1;
        method = "initialize";
        params = {
          protocolVersion = "2025-06-18";
          capabilities = { };
          clientInfo = {
            name = "nix";
            version = "1";
          };
        };
      };

      # The release archives are prebuilt; on Linux they are patched to find the C library in the Nix store.
      server =
        pkgs: name:
        let
          release = nixpkgs.lib.importJSON ./nix/${name}.json;
          target = targets.${pkgs.stdenv.hostPlatform.system};
        in
        pkgs.stdenv.mkDerivation {
          pname = name;
          inherit (release) version;

          src = pkgs.fetchurl {
            url = "https://github.com/why-first/${name}/releases/download/v${release.version}/${name}-v${release.version}-${target}.tar.gz";
            hash = release.hashes.${target};
          };

          nativeBuildInputs = pkgs.lib.optionals pkgs.stdenv.hostPlatform.isLinux [ pkgs.autoPatchelfHook ];
          buildInputs = pkgs.lib.optionals pkgs.stdenv.hostPlatform.isLinux [ pkgs.stdenv.cc.cc.lib ];

          dontConfigure = true;
          dontBuild = true;

          installPhase = ''
            runHook preInstall
            install -Dm755 ${name} $out/bin/${name}
            install -Dm644 ${release.exampleConfig} $out/share/${name}/${release.exampleConfig}
            runHook postInstall
          '';

          doInstallCheck = true;
          installCheckPhase = ''
            runHook preInstallCheck
            export ${release.homeVariable}=$TMPDIR
            echo '${initialize}' | $out/bin/${name} | grep -q '"protocolVersion"'
            runHook postInstallCheck
          '';

          meta = {
            inherit (release) description;
            homepage = "https://github.com/why-first/${name}";
            license = pkgs.lib.licenses.asl20;
            mainProgram = name;
            platforms = builtins.attrNames targets;
            sourceProvenance = [ pkgs.lib.sourceTypes.binaryNativeCode ];
          };
        };

      servers = pkgs: nixpkgs.lib.genAttrs names (server pkgs);
    in
    {
      packages = nixpkgs.lib.genAttrs (builtins.attrNames targets) (system: servers nixpkgs.legacyPackages.${system});

      overlays.default = final: _prev: servers final;
    };
}
