{
  pkgs ? import <nixpkgs> { config = import ./nixpkgs-config.nix; },
  packages ? import ./default.nix { inherit pkgs; },
}:
let
  free = import ./lib/free.nix { inherit (pkgs) lib; };
  freePackages = free.freeDerivations packages;
in
pkgs.symlinkJoin {
  name = "nur-packages-ci";
  paths = pkgs.lib.attrValues freePackages;
  # Exposes the selected set for the licence test; the build does not use it.
  passthru.packages = freePackages;
}
