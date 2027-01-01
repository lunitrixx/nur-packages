# Licence guard for the public Cachix cache. The fixtures are test-only and never
# part of default.nix; they show that the filter in lib/free.nix and ci.nix keeps
# unfree packages and free packages that depend on them out of the pushed set.
{ pkgs }:
let
  inherit (pkgs) lib;
  free = import ../lib/free.nix { inherit lib; };
  ci = import ../ci.nix {
    inherit pkgs;
    packages = {
      inherit
        example-free
        example-unfree
        example-on-unfree
        example-unlicensed
        ;
    };
  };

  fixture =
    name: licence: inputs:
    pkgs.runCommand name (
      {
        meta = lib.optionalAttrs (licence != null) { license = licence; };
      }
      // lib.optionalAttrs (inputs != [ ]) { buildInputs = inputs; }
    ) "touch $out";

  example-free = fixture "example-free" lib.licenses.mit [ ];
  example-unfree = fixture "example-unfree" lib.licenses.unfree [ ];
  example-on-unfree = fixture "example-on-unfree" lib.licenses.mit [ example-unfree ];
  example-unlicensed = fixture "example-unlicensed" null [ ];

  checks = [
    {
      ok = free.isFree example-free;
      msg = "example-free is not counted as free";
    }
    {
      ok = !free.isFree example-unfree;
      msg = "example-unfree is counted as free";
    }
    {
      ok = !free.isFree example-on-unfree;
      msg = "example-on-unfree is counted as free although it depends on example-unfree";
    }
    {
      ok = !free.isFree example-unlicensed;
      msg = "example-unlicensed is counted as free without a licence";
    }
    {
      ok = builtins.attrNames ci.passthru.packages == [ "example-free" ];
      msg = "ci.nix pushes ${lib.concatStringsSep ", " (builtins.attrNames ci.passthru.packages)} instead of example-free only";
    }
  ];

  failures = map (check: check.msg) (lib.filter (check: !check.ok) checks);
in
if failures == [ ] then
  pkgs.runCommand "ci-free-only" { } "touch $out"
else
  throw (lib.concatStringsSep "\n" failures)
