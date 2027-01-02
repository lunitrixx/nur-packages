# The nixpkgs configuration of this repository's packages. Only the packages
# named here may be unfree; every other package keeps the default policy.
{
  allowUnfreePredicate =
    pkg:
    builtins.elem (pkg.pname or "") [
      "bitwig-studio6"
      "fontbase"
      "serum2"
      "toneboosters-archive"
    ];
}
