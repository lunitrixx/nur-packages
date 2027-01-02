# PHP 8.5 on the newest 8.5 release in version.json, which scripts/updater keeps current without waiting for the
# nixpkgs channel. The line itself is built by lib/php.nix; this file names only its version.json.
{ callPackage }:
callPackage ../../lib/php.nix {
  versionFile = ./version.json;
}
