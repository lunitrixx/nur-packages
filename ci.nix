{
  pkgs ? import <nixpkgs> { config = import ./nixpkgs-config.nix; },
}:
let
  packages = import ./default.nix { inherit pkgs; };
in
pkgs.symlinkJoin {
  name = "nur-packages-ci";
  paths = pkgs.lib.attrValues (pkgs.lib.filterAttrs (_: pkgs.lib.isDerivation) packages);
}
