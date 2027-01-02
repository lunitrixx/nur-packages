{
  description = "Nix packages that nixpkgs does not have, nixpkgs packages adjusted and packages patched for other platforms";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs =
    { self, nixpkgs }:
    let
      inherit (nixpkgs) lib;
      systems = [
        "x86_64-linux"
        "aarch64-linux"
      ];
      forAllSystems = lib.genAttrs systems;
      pkgsFor =
        system:
        import nixpkgs {
          inherit system;
          config = import ./nixpkgs-config.nix;
        };
      # One treefmt for `nix fmt` and the formatting check, so both always agree.
      treefmtFor =
        system:
        let
          pkgs = pkgsFor system;
        in
        pkgs.treefmt.withConfig {
          name = "treefmt";
          runtimeInputs = [
            pkgs.nixfmt
            pkgs.ruff
          ];
          settings = {
            on-unmatched = "info";
            global.excludes = [ "docs/vendor-blueprints/**" ];
            formatter.nixfmt = {
              command = "nixfmt";
              includes = [ "*.nix" ];
            };
            formatter.ruff = {
              command = "ruff";
              options = [ "format" ];
              includes = [ "*.py" ];
            };
          };
        };
    in
    {
      legacyPackages = forAllSystems (system: import ./default.nix { pkgs = pkgsFor system; });

      packages = forAllSystems (
        system: lib.filterAttrs (_: lib.isDerivation) self.legacyPackages.${system}
      );

      overlays.default = import ./overlays;

      # Every package's passthru.tests becomes a check named <package>-<test>.
      # Packages whose archive is fetched by hand cannot build on a checker.
      checks = forAllSystems (
        system:
        let
          pkgs = pkgsFor system;
          automatic = lib.filterAttrs (
            _: pkg: !(pkg.passthru.requiresManualDownload or false)
          ) self.packages.${system};
        in
        lib.listToAttrs (
          lib.concatLists (
            lib.mapAttrsToList (
              name: pkg:
              lib.mapAttrsToList (test: drv: lib.nameValuePair "${name}-${test}" drv) (pkg.tests or { })
            ) automatic
          )
        )
        # A package without tests is built as a check of its own, so the flake
        # check builds it even when ci.nix leaves it out of the cache.
        // lib.mapAttrs (_: pkg: pkg) (lib.filterAttrs (_: pkg: (pkg.tests or { }) == { }) automatic)
        // {
          formatting = (treefmtFor system).check ./.;

          # The table is rendered from the same metadata expression that index.py
          # evaluates; the packages are not built, only their attributes read.
          readme-current =
            let
              packagesJson = pkgs.writeText "packages.json" (
                builtins.toJSON (import ./scripts/list/extract.nix self.packages.${system})
              );
            in
            pkgs.runCommand "readme-current" { nativeBuildInputs = [ pkgs.python3 ]; } ''
              python3 ${./.}/scripts/list/index.py --check --packages-json ${packagesJson}
              touch $out
            '';

          scripts-unit-tests =
            pkgs.runCommand "scripts-unit-tests" { nativeBuildInputs = [ pkgs.python3 ]; }
              ''
                cd ${./scripts}
                python3 -m unittest discover -s updater -p 'test_*.py'
                python3 -m unittest discover -s list -p 'test_*.py'
                python3 -m unittest discover -s start -p 'test_*.py'
                touch $out
              '';
          # The public Cachix cache receives only what ci.nix selects.
          ci-free-only = import ./tests/free.nix { inherit pkgs; };
        }
      );

      formatter = forAllSystems treefmtFor;

      devShells = forAllSystems (
        system:
        let
          pkgs = pkgsFor system;
        in
        {
          default = pkgs.mkShell {
            packages = [
              pkgs.python3
              pkgs.nix
              pkgs.git
              (treefmtFor system)
              pkgs.ruff
              pkgs.nixfmt
            ];
            # The hook is versioned in .githooks; this points git at it only inside this
            # repository, and setting it again is a no-op.
            shellHook = ''
              top=$(git rev-parse --show-toplevel 2>/dev/null || true)
              if [ -n "$top" ] && [ -x "$top/.githooks/pre-commit" ]; then
                git -C "$top" config core.hooksPath .githooks
              fi
            '';
          };
        }
      );
    };
}
