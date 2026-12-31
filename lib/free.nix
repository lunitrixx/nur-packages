# Decides which packages may be pushed to the public Cachix cache. A package
# qualifies when its own licence is free and no derivation in its build-time or
# run-time inputs has an unfree licence: a free package built against CUDA
# pulls CUDA into the store, and the store is what gets pushed.
{ lib }:
let
  licences = drv: lib.toList ((drv.meta or { }).license or [ ]);
  # Same reading as nixpkgs: a licence that does not say whether it is free is
  # free; many entries in lib.licenses omit the attribute.
  isFreeLicence = licence: licence.free or true;

  # Only derivations that declare an unfree licence block a package. Source
  # fetchers, patches and setup hooks declare no licence and must not block.
  declaresUnfree = drv: lib.any (licence: !(isFreeLicence licence)) (licences drv);

  inputAttrs = [
    "buildInputs"
    "nativeBuildInputs"
    "propagatedBuildInputs"
    "propagatedNativeBuildInputs"
  ];
  inputs = drv: lib.filter lib.isDerivation (lib.concatMap (attr: drv.${attr} or [ ]) inputAttrs);

  # nixpkgs refuses to evaluate the drvPath of an unfree derivation, and a
  # derivation that uses one has no drvPath either. Such nodes are keyed by
  # name, so the walk can continue through them and still reach the unfree
  # inputs that block them.
  node =
    drv:
    let
      path = builtins.tryEval drv.drvPath;
    in
    {
      key =
        if path.success then builtins.unsafeDiscardStringContext path.value else "unevaluable:${drv.name}";
      inherit drv;
    };

  # The walk stops at an unfree derivation: it blocks the package already and
  # its own inputs do not matter.
  closure =
    drv:
    builtins.genericClosure {
      startSet = [ (node drv) ];
      operator = item: if declaresUnfree item.drv then [ ] else map node (inputs item.drv);
    };

  # A package without a licence is not free: its licence cannot be checked.
  declaredFree = drv: licences drv != [ ] && lib.all isFreeLicence (licences drv);

  blockers = drv: map (item: item.drv) (lib.filter (item: declaresUnfree item.drv) (closure drv));

  isFree = drv: declaredFree drv && blockers drv == [ ];

  freeDerivations = attrs: lib.filterAttrs (_: drv: lib.isDerivation drv && isFree drv) attrs;
in
{
  inherit
    isFree
    blockers
    freeDerivations
    ;
}
