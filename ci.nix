{
  pkgs ? import <nixpkgs> { },
}:
let
  packages = import ./default.nix { inherit pkgs; };
  # A package whose archive is fetched by hand cannot be built on CI (see its passthru).
  buildable = pkgs.lib.filterAttrs (
    _: pkg: pkgs.lib.isDerivation pkg && !(pkg.passthru.requiresManualDownload or false)
  ) packages;
in
pkgs.symlinkJoin {
  name = "nur-packages-ci";
  paths = pkgs.lib.attrValues buildable;
}
