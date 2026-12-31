{
  pkgs ? import <nixpkgs> { },
}:
{
  audiogridder = pkgs.callPackage ./pkgs/audiogridder { };
  bitwig-agent = pkgs.callPackage ./pkgs/bitwig-agent { };
  muscriptor = pkgs.callPackage ./pkgs/muscriptor { };
}
