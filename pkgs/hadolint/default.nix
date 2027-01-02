# Dockerfile linter. The vendor publishes a static binary per system, built by its release workflow
# (Alpine, GHC 9.10.2), so nothing is patched or compiled here. The vendor's own Docker image copies
# the same binary. The Haskell build of nixpkgs is not used: it still has 2.15.1, and the newest
# release cannot be built from Hackage here (see the plan).
{
  lib,
  stdenvNoCC,
  fetchurl,
  runCommand,
  callPackage,
}:
let
  versionInfo = lib.importJSON ./version.json;
  inherit (versionInfo) version;
  inherit (versionInfo.source) platforms;
  system = stdenvNoCC.hostPlatform.system;
  platform = platforms.${system} or (throw "hadolint ${version} has no release binary for ${system}");
in
stdenvNoCC.mkDerivation (finalAttrs: {
  pname = "hadolint";
  inherit version;

  src = fetchurl {
    url = "https://github.com/hadolint/hadolint/releases/download/v${version}/${platform.asset}";
    inherit (platform) hash;
  };

  dontUnpack = true;
  strictDeps = true;

  installPhase = ''
    runHook preInstall
    install -Dm755 "$src" "$out/bin/hadolint"
    runHook postInstall
  '';

  passthru = {
    packageType = "modified";
    tests = {
      version = runCommand "hadolint-version" { } ''
        ${lib.getExe finalAttrs.finalPackage} --version | grep -qx 'Haskell Dockerfile Linter ${version}'
        touch $out
      '';

      # DL3007 flags an unpinned image tag: a binary that lints nothing prints no rule ID.
      lint = runCommand "hadolint-lint" { } ''
        printf 'FROM alpine:latest\n' > Dockerfile
        status=0
        report=$(${lib.getExe finalAttrs.finalPackage} Dockerfile) || status=$?
        test "$status" = 1
        printf '%s\n' "$report" | grep -q DL3007
        touch $out
      '';
    };

    # The linter reads the Dockerfile from standard input, as the vendor's image runs it (`hadolint -`).
    # A start test checks the exit code as well: a run that finds nothing must fail, not pass silently.
    startTest = callPackage ../../lib/start-test.nix {
      name = "hadolint";
      config = { };
      script = ''
        status=0
        report=$(printf 'FROM alpine:latest\n' | ${lib.getExe finalAttrs.finalPackage} -) || status=$?
        if [ "$status" != 1 ]; then
          echo "hadolint exited with $status, expected 1"
          echo "$report"
          exit 1
        fi
        case "$report" in
          *DL3007*) ;;
          *) echo "hadolint did not report DL3007"; echo "$report"; exit 1 ;;
        esac
      '';
    };
  };

  meta = {
    description = "Smarter Dockerfile linter that helps build best practice Docker images";
    homepage = "https://github.com/hadolint/hadolint";
    changelog = "https://github.com/hadolint/hadolint/releases/tag/v${finalAttrs.version}";
    license = lib.licenses.gpl3Only;
    mainProgram = "hadolint";
    platforms = lib.attrNames platforms;
    sourceProvenance = [ lib.sourceTypes.binaryNativeCode ];
    maintainers = [ ];
  };
})
