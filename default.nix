{
  pkgs ? import <nixpkgs> { config = import ./nixpkgs-config.nix; },
}:
{
  bitwig-agent = pkgs.callPackage ./pkgs/bitwig-agent { };
  bitwig-studio6 = pkgs.callPackage ./pkgs/bitwig-studio6 { };
  muscriptor = pkgs.callPackage ./pkgs/muscriptor { };
}
