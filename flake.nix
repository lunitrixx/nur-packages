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
        # A package without tests is built as a check of its own, so the flake
        # check builds it even when ci.nix leaves it out of the cache.
        // lib.mapAttrs (_: pkg: pkg) (
          lib.filterAttrs (_: pkg: (pkg.tests or { }) == { }) self.packages.${system}
        )
        // {
          scripts-unit-tests =
            pkgs.runCommand "scripts-unit-tests" { nativeBuildInputs = [ pkgs.python3 ]; }
              ''
                cd ${./scripts}
                python3 -m unittest discover -s updater -p 'test_*.py'
                python3 -m unittest discover -s list -p 'test_*.py'
                touch $out
              '';
          # The public Cachix cache receives only what ci.nix selects.
          ci-free-only = import ./tests/free.nix { inherit pkgs; };
        }
      );

      formatter = forAllSystems (system: (pkgsFor system).nixfmt);
    };
}
