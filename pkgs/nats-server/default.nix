# NATS server on the newest release in version.json, which scripts/updater keeps current. The build is the recipe of
# nixpkgs, called as it is; only the version, the source and the vendor hash are replaced here.
{
  lib,
  path,
  callPackage,
  fetchFromGitHub,
  nixosTests,
  natscli,
  coreutils,
}:
let
  versionInfo = lib.importJSON ./version.json;
  inherit (versionInfo) version;
  inherit (versionInfo.source)
    owner
    repo
    tagPrefix
    hash
    ;

  base = callPackage (path + "/pkgs/by-name/na/nats-server/package.nix") { };
  natsCli = lib.getExe natscli;
in
base.overrideAttrs (
  finalAttrs: prev: {
    inherit version;

    src = fetchFromGitHub {
      inherit owner repo hash;
      tag = "${tagPrefix}${finalAttrs.version}";
    };

    vendorHash = versionInfo.dependencyHashes.goModules;

    passthru = prev.passthru // {
      packageType = "modified";
      # The NixOS module of nixpkgs starts pkgs.nats-server. While nixpkgs has this version, that is this derivation;
      # after a bump the start test below is the check that runs this package.
      tests = {
        inherit (nixosTests) nats;
      };
      # The server as a user runs it: the NixOS module on the default port, one message published and received.
      startTest = callPackage ../../lib/start-test.nix {
        name = "nats-server";
        config = {
          # The module has no package option and always runs pkgs.nats-server, so the container gets this package
          # under that name.
          nixpkgs.overlays = [ (_final: _prev: { nats-server = finalAttrs.finalPackage; }) ];
          services.nats.enable = true;
        };
        units = [ "nats" ];
        ports = [ 4222 ];
        script = ''
          set -eu
          server=nats://127.0.0.1:4222
          subject=start-test
          received=$(${coreutils}/bin/mktemp)

          # A message sent before the subscriber is registered is lost, so the message is sent again once a
          # second until the subscriber has written it to the file.
          ${coreutils}/bin/timeout 60 ${natsCli} --server="$server" sub --count 1 "$subject" > "$received" &
          sub=$!
          attempts=0
          until grep -qx hello "$received"; do
            attempts=$((attempts + 1))
            if [ "$attempts" -ge 30 ]; then
              kill "$sub" 2>/dev/null || true
              echo "the subscriber did not receive the message"
              exit 1
            fi
            ${natsCli} --server="$server" pub "$subject" hello > /dev/null 2>&1 || true
            ${coreutils}/bin/sleep 1
          done
          wait "$sub"
        '';
      };
    };

    meta = prev.meta // {
      maintainers = [ ];
    };
  }
)
