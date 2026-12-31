{
  lib,
  stdenv,
  fetchFromGitHub,
  fetchPnpmDeps,
  pnpmConfigHook,
  pnpm_10,
  pnpmBuildHook,
  nodejs_22,
  python313,
  makeWrapper,
  fluidsynth,
  musescore,
  callPackage,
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

  src = fetchFromGitHub {
    inherit owner repo hash;
    tag = "${tagPrefix}${version}";
  };

  pnpm = pnpm_10;

  # The Vite build of web/ writes to ../muscriptor/web_dist, which the Python
  # wheel ships as package data (see [tool.hatch.build] in pyproject.toml).
  web = stdenv.mkDerivation {
    pname = "muscriptor-web";
    inherit version src;

    pnpmRoot = "web";
    pnpmDeps = fetchPnpmDeps {
      pname = "muscriptor-web";
      inherit version src pnpm;
      sourceRoot = "${src.name}/web";
      fetcherVersion = 5;
      hash = versionInfo.pnpmDepsHash;
    };

    nativeBuildInputs = [
      nodejs_22
      pnpm
      pnpmConfigHook
      pnpmBuildHook
    ];

    # Empty means no GA4 measurement ID is inlined: analytics stays disabled.
    VITE_GA_MEASUREMENT_ID = "";
    # packageManager pins pnpm 10.20.0; pnpm would fetch that exact release
    # from the registry, which the sandbox does not have. nixpkgs' pnpm_10 is
    # used instead, and it reads the same pnpm-lock.yaml format.
    npm_config_manage_package_manager_versions = "false";

    dontPnpmInstall = true;

    installPhase = ''
      runHook preInstall
      cp -r muscriptor/web_dist $out
      runHook postInstall
    '';
  };

  python = python313;
  package = python.pkgs.buildPythonApplication {
    pname = "muscriptor";
    inherit version src;
    pyproject = true;

    build-system = with python.pkgs; [ hatchling ];

    dependencies =
      with python.pkgs;
      [
        torch
        numpy
        einops
        mido
        packaging
        safetensors
        huggingface-hub
        typer
        fastapi
        httpx
        python-multipart
        soundfile
        beat-this
      ]
      ++ uvicorn.optional-dependencies.standard
      ++ [ python.pkgs.uvicorn ];

    preBuild = ''
      cp -r ${web} muscriptor/web_dist
    '';

    nativeBuildInputs = [ makeWrapper ];

    makeWrapperArgs = [
      "--prefix"
      "PATH"
      ":"
      (lib.makeBinPath [ fluidsynth ])
      "--set-default"
      "MUSCRIPTOR_MUSESCORE"
      "${musescore}/bin/mscore"
    ];

    passthru = {
      packageType = "custom";
      inherit web;
      tests.serve = callPackage ./serve-check.nix {
        inherit python;
        muscriptor = package;
      };
    };

    meta = {
      description = "Music transcription to MIDI and sheet music using a transformer language model";
      homepage = "https://github.com/muscriptor/muscriptor";
      changelog = "https://github.com/muscriptor/muscriptor/releases/tag/v${version}";
      license = lib.licenses.mit;
      mainProgram = "muscriptor";
    };
  };
in
package
