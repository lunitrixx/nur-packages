# PHP 8.5 on the newest 8.5 release in version.json, which scripts/updater keeps
# current without waiting for the nixpkgs channel. The PHP build is nixpkgs'
# generic.nix, called with our version and hash; only the deltas below are here.
{
  lib,
  stdenv,
  llvmPackages,
  path,
  callPackage,
  runCommand,
}:
let
  versionInfo = lib.importJSON ./version.json;
  inherit (versionInfo) version;
  inherit (versionInfo.source) hash;

  base = callPackage (path + "/pkgs/development/interpreters/php/generic.nix") {
    stdenv = if stdenv.cc.isClang then llvmPackages.stdenv else stdenv;
    inherit version hash;
    # buildPecl in this nixpkgs drops internalDeps from the extension, so generic.nix
    # does not load session before redis and redis.so fails with an undefined
    # php_session_register_module when session is not enabled before it.
    packageOverrides = _: prev: {
      extensions = prev.extensions // {
        redis = prev.extensions.redis.overrideAttrs { internalDeps = [ prev.extensions.session ]; };
      };
    };
  };

  php = base.withExtensions (
    { all, ... }:
    with all;
    [
      bcmath
      calendar
      curl
      ctype
      dom
      exif
      fileinfo
      filter
      ftp
      gd
      gettext
      gmp
      iconv
      intl
      ldap
      mbstring
      mysqli
      mysqlnd
      openssl
      pcntl
      pdo
      pdo_mysql
      pdo_odbc
      pdo_pgsql
      pdo_sqlite
      pgsql
      posix
      readline
      session
      simplexml
      sockets
      soap
      sodium
      sysvsem
      sqlite3
      tokenizer
      xmlreader
      xmlwriter
      zip
      zlib
    ]
  );

  phpBin = lib.getExe' php "php";

  # The version is a regex here, so its dots are escaped.
  versionPattern = lib.replaceStrings [ "." ] [ "\\." ] version;

  # withExtensions returns a buildEnv whose overrideAttrs rebuilds PHP, so the
  # tests and the package type are attached with // instead of overrideAttrs.
  tests = {
    version = runCommand "php85-version" { } ''
      ${phpBin} -v | head -n 1 | grep -E '^PHP ${versionPattern} \(cli\)'
      touch $out
    '';

    modules = runCommand "php85-modules" { } ''
      ${phpBin} -m > modules
      for ext in Core curl mbstring openssl pdo_pgsql zlib; do
        grep -qx "$ext" modules
      done
      touch $out
    '';

    apcu =
      let
        withApcu = php.withExtensions ({ all, enabled, ... }: enabled ++ [ all.apcu ]);
      in
      runCommand "php85-apcu" { } ''
        ${lib.getExe' withApcu "php"} -m | grep -qx apcu
        touch $out
      '';

    # Without session enabled before it, redis.so does not load: see the override above.
    redis =
      let
        withRedis = php.withExtensions ({ all, ... }: [ all.redis ]);
      in
      runCommand "php85-redis" { } ''
        ${lib.getExe' withRedis "php"} -m > modules 2> warnings
        grep -qx redis modules
        grep -qx session modules
        test ! -s warnings
        touch $out
      '';
  };
in
php
// {
  passthru = php.passthru // {
    packageType = "modified";
    inherit tests;
  };
  inherit tests;
}
