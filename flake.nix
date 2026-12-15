{
  description = "Why MCP and Agent Feedback MCP, the MCP servers of Why First";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs =
    { nixpkgs, ... }:
    let
      targets = {
        aarch64-darwin = "aarch64-apple-darwin";
        x86_64-darwin = "x86_64-apple-darwin";
        aarch64-linux = "aarch64-unknown-linux-gnu";
        x86_64-linux = "x86_64-unknown-linux-gnu";
      };

      # The release archives are prebuilt; on Linux they are patched to find the C library in the Nix store.
      server =
        pkgs:
        {
          name,
          description,
          exampleConfig,
        }:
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
            install -Dm644 ${exampleConfig} $out/share/${name}/${exampleConfig}
            runHook postInstall
          '';

          doInstallCheck = true;
          installCheckPhase = ''
            runHook preInstallCheck
            [ "$($out/bin/${name} --version)" = "${name} ${release.version}" ]
            runHook postInstallCheck
          '';

          meta = {
            inherit description;
            homepage = "https://github.com/why-first/${name}";
            license = pkgs.lib.licenses.asl20;
            mainProgram = name;
            platforms = builtins.attrNames targets;
            sourceProvenance = [ pkgs.lib.sourceTypes.binaryNativeCode ];
          };
        };
    in
    {
      packages = nixpkgs.lib.genAttrs (builtins.attrNames targets) (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
        in
        {
          why-mcp = server pkgs {
            name = "why-mcp";
            description = "Serves the Why of repositories to coding agents as a searchable graph";
            exampleConfig = "why.example.yaml";
          };
          agent-feedback-mcp = server pkgs {
            name = "agent-feedback-mcp";
            description = "Lets coding agents report friction after each iteration";
            exampleConfig = "feedback.example.yaml";
          };
        }
      );
    };
}
