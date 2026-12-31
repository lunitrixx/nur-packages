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
      pkgsFor = system: import nixpkgs { inherit system; };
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
      checks = forAllSystems (
        system:
        let
          pkgs = pkgsFor system;
        in
        lib.listToAttrs (
          lib.concatLists (
            lib.mapAttrsToList (
              name: pkg:
              lib.mapAttrsToList (test: drv: lib.nameValuePair "${name}-${test}" drv) (pkg.tests or { })
            ) self.packages.${system}
          )
        )
        // {
          formatting = (treefmtFor system).check ./.;

          scripts-unit-tests =
            pkgs.runCommand "scripts-unit-tests" { nativeBuildInputs = [ pkgs.python3 ]; }
              ''
                cd ${./scripts}
                python3 -m unittest discover -s updater -p 'test_*.py'
                python3 -m unittest discover -s list -p 'test_*.py'
                touch $out
              '';
        }
      );

      formatter = forAllSystems treefmtFor;
    };
}
