# Grafana Mimir on the build recipe of nixpkgs, which is called as it is. The recipe takes its version and source from
# its own file, so they are overridden with version.json. The build flags follow the release Makefile of the same tag
# where the recipe differs, and each difference says why.
{
  lib,
  path,
  callPackage,
  fetchFromGitHub,
  nixosTests,
  curl,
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

  base = callPackage (path + "/pkgs/by-name/mi/mimir/package.nix") { };
in
base.overrideAttrs (
  finalAttrs: prev: {
    inherit version;

    src = fetchFromGitHub {
      inherit owner repo hash;
      tag = "${tagPrefix}${finalAttrs.version}";
    };

    # GO_TAGS of the release Makefile. The stringlabels tag selects the label implementation the release ships with,
    # and netgo keeps name resolution in Go, so the binaries behave as the release ones.
    tags = [
      "netgo"
      "stringlabels"
    ];

    # The release binaries are built with CGO_ENABLED=0 (the release target of the Makefile). The recipe keeps the
    # default of nixpkgs, which links against libc. The value is exported in preBuild: buildGoModule derives its own
    # `env`, and replacing that set would drop the GOFLAGS it sets, with -trimpath.
    preBuild = ''
      export CGO_ENABLED=0
    '';

    passthru = removeAttrs prev.passthru [ "updateScript" ] // {
      packageType = "modified";

      # nixpkgs' updateScript is not carried over: scripts/updater keeps version.json, and nix-update would write the
      # version into nixpkgs' file instead.
      tests = {
        # This test starts the NixOS module of nixpkgs with its own default package, not with this one.
        inherit (nixosTests) mimir;
      };

      # The server as a user runs it, with the NixOS module and the one-binary defaults. The check is a sample in the
      # OTLP push format that Mimir accepts as JSON: it is written, and the query must return the same value.
      startTest = callPackage ../../lib/start-test.nix {
        name = "mimir";
        config.services.mimir = {
          enable = true;
          package = finalAttrs.finalPackage;
          # The single binary runs one ingester. With the default replication factor of three, every write is refused.
          configuration.ingester.ring.replication_factor = 1;
        };
        units = [ "mimir" ];
        ports = [ 8080 ];
        script = ''
          set -eu
          curl=${lib.getExe curl}
          base=http://127.0.0.1:8080
          # Multi-tenancy is on by default, so every request names a tenant.
          tenant='X-Scope-OrgID: start-test'

          # The unit is active before the HTTP server answers, and /ready answers only once the ingester is in the ring.
          attempts=0
          until "$curl" -fsS "$base/ready" > /dev/null 2>&1; do
            attempts=$((attempts + 1))
            if [ "$attempts" -ge 120 ]; then
              echo "/ready does not answer" >&2
              exit 1
            fi
            ${coreutils}/bin/sleep 1
          done

          now=$(${coreutils}/bin/date +%s%N)
          "$curl" -fsS -H "$tenant" -H 'Content-Type: application/json' "$base/otlp/v1/metrics" --data "{
            \"resourceMetrics\": [{
              \"scopeMetrics\": [{
                \"metrics\": [{
                  \"name\": \"nur_start_test\",
                  \"gauge\": { \"dataPoints\": [{ \"timeUnixNano\": \"$now\", \"asDouble\": 42 }] }
                }]
              }]
            }]
          }" > /dev/null

          # The query waits for the sample to be visible, so the check does not depend on when the push takes effect.
          attempts=0
          until "$curl" -fsS -H "$tenant" "$base/prometheus/api/v1/query" --data-urlencode 'query=nur_start_test' \
            | grep -q '"value":\[[0-9.]*,"42"\]'; do
            attempts=$((attempts + 1))
            if [ "$attempts" -ge 60 ]; then
              echo "the written sample is not read back" >&2
              exit 1
            fi
            ${coreutils}/bin/sleep 1
          done
        '';
      };
    };

    meta = prev.meta // {
      # The description of nixpkgs ends with a space, which the table of the README shows.
      description = "Grafana Mimir provides horizontally scalable, highly available, multi-tenant, long-term storage for Prometheus.";
      mainProgram = "mimir";
      maintainers = [ ];
    };
  }
)
