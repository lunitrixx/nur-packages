# One PHP release line: the build, the extensions and the tests that every line of this repository has in common.
# A package passes its version.json and, where its line needs it, extensionOverrides: a function from the extension
# set to the extensions it replaces, applied after the overrides shared by all lines.
#
# The PHP build is nixpkgs' generic.nix, called with the version and hash of version.json. Nothing of the build is
# copied here: an upstream fix of generic.nix reaches every line with the next nixpkgs update.
{
  lib,
  stdenv,
  llvmPackages,
  path,
  callPackage,
  runCommand,
  versionFile,
  extensionOverrides ? _: { },
}:
let
  versionInfo = lib.importJSON versionFile;
  inherit (versionInfo) version;
  inherit (versionInfo.source) hash;

  # The attribute and derivation names of one line, for example php86.
  line = "php${lib.replaceStrings [ "." ] [ "" ] (lib.versions.majorMinor version)}";

  # Shared by every line. buildPecl in nixpkgs drops internalDeps from the derivation, so buildEnv neither loads
  # session before redis nor adds it, and redis.so fails with an undefined php_session_register_module.
  sharedExtensionOverrides = extensions: {
    redis = extensions.redis.overrideAttrs { internalDeps = [ extensions.session ]; };
  };

  base = callPackage (path + "/pkgs/development/interpreters/php/generic.nix") {
    stdenv = if stdenv.cc.isClang then llvmPackages.stdenv else stdenv;
    inherit version hash;
    packageOverrides =
      _: prev:
      let
        shared = prev.extensions // sharedExtensionOverrides prev.extensions;
      in
      {
        extensions = shared // extensionOverrides shared;
      };
  };

  # withExtensions returns a buildEnv whose overrideAttrs rebuilds PHP, so the tests and the package type are
  # attached with // instead of overrideAttrs.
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

  tests = {
    version = runCommand "${line}-version" { } ''
      ${phpBin} -v | head -n 1 | grep -E '^PHP ${versionPattern} \(cli\)'
      touch $out
    '';

    modules = runCommand "${line}-modules" { } ''
      ${phpBin} -m > modules
      for ext in Core curl mbstring openssl pdo_pgsql zlib; do
        grep -qx "$ext" modules
      done
      touch $out
    '';

    # A warning at startup means an extension did not load, and the extension is then missing from the list.
    extensions =
      let
        withExtra = php.withExtensions (
          { all, ... }: [
            all.redis
            all.imagick
            all.apcu
          ]
        );
      in
      runCommand "${line}-extensions" { } ''
        ${lib.getExe' withExtra "php"} -m > modules 2> warnings
        for ext in apcu imagick redis session; do
          grep -qx "$ext" modules
        done
        test ! -s warnings
        touch $out
      '';
  };

  # The unit shows that php-fpm of this line runs as a service. The script shows that the interpreter reports the
  # version of version.json, so a package built from another release fails the check.
  startTest = callPackage ./start-test.nix {
    name = line;
    config = {
      users.users.php = {
        isSystemUser = true;
        group = "php";
      };
      users.groups.php = { };
      services.phpfpm = {
        phpPackage = php;
        pools.app = {
          user = "php";
          settings = {
            "pm" = "static";
            "pm.max_children" = 1;
          };
        };
      };
    };
    units = [ "phpfpm-app" ];
    script = ''
      test "$(${phpBin} -r 'echo PHP_VERSION;')" = "${version}"
    '';
  };
in
php
// {
  passthru = php.passthru // {
    packageType = "modified";
    inherit tests startTest;
  };
  inherit tests startTest;
}
