{
  pkgs ? import <nixpkgs> { },
}:
{
  muscriptor = pkgs.callPackage ./pkgs/muscriptor { };
}
