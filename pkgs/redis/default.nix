# Redis on the newest release in version.json, which scripts/updater keeps current. The build, the patch and the
# checks are nixpkgs' package.nix, called as it is; only the version and the source are replaced here.
{
  lib,
  path,
  callPackage,
  fetchFromGitHub,
  nixosTests,
  systemd,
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

  base = callPackage (path + "/pkgs/by-name/re/redis/package.nix") { };
in
base.overrideAttrs (
  finalAttrs: prev: {
    inherit version;

    src = fetchFromGitHub {
      inherit owner repo hash;
      tag = "${tagPrefix}${finalAttrs.version}";
    };

    passthru = {
      packageType = "modified";
      serverBin = "redis-server";
      # nixpkgs' updateScript is not carried over: scripts/updater keeps version.json, and nix-update would
      # write the version into nixpkgs' file instead.
      tests = {
        inherit (nixosTests) redis;
        # The full unit suite of the release. It runs only here, because it takes far longer than the build.
        unitTests = finalAttrs.finalPackage.overrideAttrs (old: {
          doCheck = true;
          # integration/psync2-reg kills redis-benchmark 20 seconds after it starts. On this machine the benchmark
          # finishes its 10 million requests in about 17 seconds, so the kill finds no process and the suite aborts.
          # nixpkgs skips its timing-sensitive tests the same way; the test stays in the suite everywhere else.
          checkPhase =
            builtins.replaceStrings
              [ "--skipunit integration/failover" ]
              [
                "--skipunit integration/failover \\\n      --skipunit integration/psync2-reg"
              ]
              old.checkPhase;
        });
      };
      # The server as a user runs it: the NixOS module with this package, on the default port. The check writes a
      # key, saves it, restarts the service and reads the key back, so a restart that loses data fails the test.
      startTest = callPackage ../../lib/start-test.nix {
        name = "redis";
        config.services.redis = {
          package = finalAttrs.finalPackage;
          servers."".enable = true;
          # The kernel setting belongs to the host: a container cannot write it, and the check does not need it.
          vmOverCommit = false;
        };
        units = [ "redis" ];
        ports = [ 6379 ];
        script = ''
          set -eu
          cli=${lib.getExe' finalAttrs.finalPackage "redis-cli"}

          # The unit is active before the port answers, so the first PING may have to wait for a moment.
          wait_for_pong() {
            attempts=0
            until [ "$("$cli" PING 2>/dev/null)" = PONG ]; do
              attempts=$((attempts + 1))
              if [ "$attempts" -ge 60 ]; then
                return 1
              fi
              ${coreutils}/bin/sleep 1
            done
          }

          wait_for_pong
          "$cli" SET start-test survived
          # SAVE writes the dump now; without it the key would only reach the disk on the save schedule.
          "$cli" SAVE
          ${systemd}/bin/systemctl restart redis.service
          wait_for_pong
          test "$("$cli" GET start-test)" = survived
        '';
      };
    };

    meta = prev.meta // {
      maintainers = [ ];
    };
  }
)
