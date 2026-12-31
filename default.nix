{
  pkgs ? import <nixpkgs> { },
}:
{
  bitwig-agent = pkgs.callPackage ./pkgs/bitwig-agent { };
  muscriptor = pkgs.callPackage ./pkgs/muscriptor { };
}
