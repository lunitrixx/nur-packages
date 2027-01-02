# PHP 8.6 on the newest 8.6 release in version.json, which scripts/updater keeps current without waiting for the
# nixpkgs channel. The line itself is built by lib/php.nix; this file names its version.json and its deviation.
{ callPackage }:
callPackage ../../lib/php.nix {
  versionFile = ./version.json;
  extensionOverrides = extensions: {
    # nixpkgs marks redis broken for PHP 8.6, but its release 6.4.0 builds against 8.6.1 and loads without a warning
    # (the extensions test of lib/php.nix checks the load), so the flag is cleared here.
    redis = extensions.redis.overrideAttrs (old: {
      meta = old.meta // {
        broken = false;
      };
    });
  };
}
