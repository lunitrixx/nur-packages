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
      # serum2 is the only unfree package here. Naming it keeps every other package
      # under the nixpkgs default; the consumer still has to allow it in its own config.
      pkgsFor =
        system:
        import nixpkgs {
          inherit system;
          config.allowUnfreePredicate = pkg: builtins.elem (lib.getName pkg) [ "serum2" ];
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
        // {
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

      formatter = forAllSystems (system: (pkgsFor system).nixfmt);
    };
}
