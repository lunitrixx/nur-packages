# The metadata of every package that the README table shows. index.py evaluates
# it through `nix eval`, and the readme-current check imports it at evaluation time,
# so both see the same values.
#
# meta.license is one licence or a list of them: a list is shown with " AND ",
# because every listed licence applies.
pkgs:
builtins.mapAttrs (_: pkg: {
  type = pkg.passthru.packageType or "";
  version = pkg.version or "";
  manual = pkg.passthru.requiresManualDownload or false;
  description = pkg.meta.description or "";
  license =
    let
      licenses = pkg.meta.license or [ ];
      list = if builtins.isList licenses then licenses else [ licenses ];
    in
    builtins.concatStringsSep " AND " (map (l: l.spdxId or l.shortName or "") list);
}) pkgs
