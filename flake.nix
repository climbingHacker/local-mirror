{
  description = "AI video analysis tool";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
  };

  outputs =
    { self, nixpkgs }:
    let
      system = "x86_64-linux";
      pkgs = nixpkgs.legacyPackages.${system};
      pythonEnv = with pkgs; [
        (python314.withPackages (
          ps: with ps; [
            mysql-connector-python
            flask
            python-gnupg
            requests
          ]
        ))
        ffmpeg
      ];

      local-mirror-pkg = pkgs.writeShellApplication {
        name = "local-mirror";
        runtimeInputs = pythonEnv;
        text = ''
          export PYTHONPATH="./''${PYTHONPATH:+:$PYTHONPATH}"
          exec python3 ${./main.py} "$@"
        '';
      };

    in
    {
      devShells.${system} = rec {
        python = pkgs.mkShell {
          packages = pythonEnv ++ [
            pkgs.uv
            pkgs.python314Packages.pipx
          ];
        };
        default = python;
      };

      apps.${system} = rec {
        local-mirror = {
          type = "app";
          program = "${local-mirror-pkg}/bin/local-mirror";
        };
        default = local-mirror;
      };
    };
}
