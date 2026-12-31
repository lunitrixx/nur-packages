{
  pkgs ? import <nixpkgs> { config = import ./nixpkgs-config.nix; },
}:
{
  bitwig-agent = pkgs.callPackage ./pkgs/bitwig-agent { };
  muscriptor = pkgs.callPackage ./pkgs/muscriptor { };
  toneboosters-archive = pkgs.callPackage ./pkgs/toneboosters-archive { };
}
