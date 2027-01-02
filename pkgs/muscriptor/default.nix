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
  curl,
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
  web = stdenv.mkDerivation (finalAttrs: {
    pname = "muscriptor-web";
    inherit version src;

    strictDeps = true;

    pnpmRoot = "web";
    pnpmDeps = fetchPnpmDeps {
      inherit (finalAttrs) pname version src;
      inherit pnpm;
      sourceRoot = "${finalAttrs.src.name}/web";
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
  });
in
python313.pkgs.buildPythonApplication (finalAttrs: {
  pname = "muscriptor";
  inherit version src;
  pyproject = true;

  build-system = with python313.pkgs; [ hatchling ];

  # Python sets strictDeps itself (mk-python-derivation.nix), so it is not set here.
  dependencies =
    (with python313.pkgs; [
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
      uvicorn
    ])
    ++ python313.pkgs.uvicorn.optional-dependencies.standard;

  preBuild = ''
    cp -r ${web} muscriptor/web_dist
  '';

  nativeBuildInputs = [ makeWrapper ];

  # The wrapper refers to these programs by store path and the runtime needs them,
  # so they belong to the closure as build inputs; the build never runs them.
  buildInputs = [
    fluidsynth
    musescore
  ];

  makeWrapperArgs = [
    "--prefix"
    "PATH"
    ":"
    (lib.makeBinPath [ fluidsynth ])
    "--set-default"
    "MUSCRIPTOR_MUSESCORE"
    (lib.getExe' musescore "mscore")
  ];

  passthru = {
    packageType = "custom";
    inherit web;
    tinyModel = callPackage ./tiny-model.nix {
      python = python313;
      muscriptor = finalAttrs.finalPackage;
    };
    tests.serve = callPackage ./serve-check.nix {
      python = python313;
      muscriptor = finalAttrs.finalPackage;
      inherit (finalAttrs.finalPackage.passthru) tinyModel;
    };
    # The serve command of a user, with the tiny model in place of the gated weights. The web UI answers on the
    # default port; a model that failed to load stops the unit, which fails the test at once.
    startTest = callPackage ../../lib/start-test.nix {
      name = "muscriptor";
      config.systemd.services.muscriptor = {
        wantedBy = [ "multi-user.target" ];
        serviceConfig = {
          ExecStart = "${lib.getExe finalAttrs.finalPackage} serve --host 127.0.0.1 --port 8222 --device cpu --model ${finalAttrs.finalPackage.passthru.tinyModel}/tiny.safetensors";
          Restart = "no";
        };
      };
      units = [ "muscriptor" ];
      ports = [ 8222 ];
      script = "${curl}/bin/curl --fail --silent --show-error http://127.0.0.1:8222/ | grep -qi '<html'";
      memory = 4096;
    };
  };

  meta = {
    description = "Music transcription to MIDI and sheet music using a transformer language model";
    homepage = "https://github.com/muscriptor/muscriptor";
    changelog = "https://github.com/muscriptor/muscriptor/releases/tag/v${finalAttrs.version}";
    license = lib.licenses.mit;
    mainProgram = "muscriptor";
    platforms = lib.platforms.linux;
    maintainers = [ ];
  };
})
