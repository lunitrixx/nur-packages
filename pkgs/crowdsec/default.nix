# CrowdSec on the build recipe of nixpkgs, which is called as it is. The recipe takes its version, source and vendor
# hash from its own file and has no arguments for them, so they are overridden with version.json. The ldflags, the
# version check of preCheck and the changelog read finalAttrs.version and follow the override.
{
  lib,
  path,
  callPackage,
  fetchFromGitHub,
  runCommand,
}:
let
  versionInfo = lib.importJSON ./version.json;
  inherit (versionInfo) version;
  inherit (versionInfo.source) owner repo hash;
  nixpkgsCrowdsec = callPackage (path + "/pkgs/by-name/cr/crowdsec/package.nix") { };
in
nixpkgsCrowdsec.overrideAttrs (
  finalAttrs: prev: {
    inherit version;

    src = fetchFromGitHub {
      inherit owner repo hash;
      tag = "v${version}";
    };

    vendorHash = versionInfo.dependencyHashes.goModules;

    # The meta of the recipe names its maintainers and its changelog of the recipe's version. The package is
    # written out here so that neither is carried over.
    meta = {
      mainProgram = "crowdsec";
      homepage = "https://crowdsec.net/";
      changelog = "https://github.com/crowdsecurity/crowdsec/releases/tag/v${version}";
      description = "Free, open-source and collaborative IPS";
      license = lib.licenses.mit;
      maintainers = [ ];
    };

    passthru = prev.passthru // {
      packageType = "modified";

      tests = {
        # The daemon must report the version of version.json: the version is built into the binary.
        version = runCommand "crowdsec-version" { } ''
          ${lib.getExe' finalAttrs.finalPackage "crowdsec"} -version | grep -qx 'version: v${version}'
          touch $out
        '';
      };

      # The container has no network, so the setup cannot download the hub index. The daemon checks the index
      # before it starts (`crowdsec -t`), so the setup writes an empty one. The setup also registers the local
      # machine, which the local API client of cscli needs. The default acquisition reads journalctl for sshd;
      # a file glob that matches nothing is a valid source without that dependency.
      startTest = callPackage ../../lib/start-test.nix {
        name = "crowdsec";
        config =
          { config, pkgs, ... }:
          let
            cfg = config.services.crowdsec;
            inherit (cfg.settings.config) config_paths;
            cscli = lib.getExe' finalAttrs.finalPackage "cscli";
          in
          {
            services.crowdsec = {
              enable = true;
              package = finalAttrs.finalPackage;
              settings.acquisitions = [
                {
                  source = "file";
                  filenames = [ "${config_paths.data_dir}absent/*.log" ];
                  labels.type = "syslog";
                }
              ];
            };
            systemd.services.crowdsec-setup.serviceConfig.ExecStart = lib.mkForce (
              pkgs.writeShellScript "crowdsec-setup-offline" ''
                set -eu
                mkdir -p ${config_paths.hub_dir}
                printf '{}\n' > ${config_paths.index_path}
                exec ${cscli} machines add ${cfg.name} --auto \
                  --file ${cfg.settings.config.api.client.credentials_path}
              ''
            );
          };
        units = [ "crowdsec" ];
        ports = [ 8080 ];
        script = ''
          set -eu
          ${lib.getExe' finalAttrs.finalPackage "cscli"} version | grep -qx 'version: v${version}'
          ${lib.getExe' finalAttrs.finalPackage "cscli"} decisions list > /dev/null
        '';
      };
    };
  }
)
