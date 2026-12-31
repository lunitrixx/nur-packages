{
  lib,
  fetchFromGitHub,
  fetchurl,
  python3Packages,
  git,
  librsvg,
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
  tag = "${tagPrefix}${version}";

  src = fetchFromGitHub {
    inherit
      owner
      repo
      hash
      tag
      ;
  };

  # The Java extension is the release asset the upstream installer downloads
  # too. Building it needs the proprietary Bitwig API jars of each host version,
  # which this repository cannot fetch, so the artifact upstream verifies is used.
  extension = fetchurl {
    url = "https://github.com/${owner}/${repo}/releases/download/${tag}/${versionInfo.extension.asset}";
    hash = versionInfo.extension.hash;
  };
in
python3Packages.buildPythonApplication (finalAttrs: {
  pname = "bitwig-agent";
  inherit version src;
  pyproject = true;

  build-system = with python3Packages; [ hatchling ];

  # The audio extra (numpy, scipy, soundfile): without it the offline audio tools
  # report unsupported_platform, so it is installed with the package.
  dependencies = with python3Packages; [
    mcp
    mido
    pydantic
    wcwidth
    numpy
    scipy
    soundfile
  ];

  nativeCheckInputs =
    (with python3Packages; [
      pytestCheckHook
      hypothesis
      # The coverage gate test runs the diff-cover command.
      diff-cover
    ])
    ++ [
      git
      librsvg
    ];

  # The hook runs after the install, but the tests start the installed
  # commands by name, so the output directory must be on PATH.
  preCheck = ''
    export PATH="$out/bin:$PATH"
  '';

  # These two check the packaging and release tooling of the upstream
  # repository, which the installed package does not contain. The rest runs
  # without a Bitwig host; pyproject.toml already excludes the local_resource tests.
  disabledTestPaths = [
    "tests/test_aur_workflow.py"
    "tests/test_release.py"
  ];

  # The harness writes the account name as <user> into the transcript it records
  # (scripts/native/transcript.py), and it takes the name from passwd, not from
  # the environment. Run as root, as in an act job container, the name is "root",
  # which is also the JSON key of the project key's root note, so the recording
  # no longer matches its fixture. Builds as a build user pass; the name cannot be
  # set from here without patching upstream, so the test is left out everywhere.
  disabledTests = [
    "test_a_scenario_records_every_exchange_and_gives_a_readback_verdict_the_record_commits"
  ];

  pythonImportsCheck = [ "bitwig_agent" ];

  postInstall = ''
    install -Dm644 ${extension} $out/share/bitwig-agent/BitwigAgent.bwextension
  '';

  passthru = {
    packageType = "custom";
    tests.smoke = callPackage ./check.nix {
      bitwig-agent = finalAttrs.finalPackage;
      expectedExtensionHash = versionInfo.extension.hash;
      inherit version;
    };
  };

  meta = {
    description = "Independent community CLI and MCP bridge for Bitwig Studio, with its controller extension";
    homepage = "https://github.com/BANANASJIM/bitwig-agent";
    changelog = "https://github.com/BANANASJIM/bitwig-agent/releases/tag/${tag}";
    # The Python package is MIT. The extension bundles Google Gson under
    # Apache-2.0 (THIRD_PARTY_NOTICE.md), so both licences apply.
    license = with lib.licenses; [
      mit
      asl20
    ];
    mainProgram = "bitwig-agent";
    platforms = lib.platforms.linux;
    maintainers = [ ];
    # The extension is a zip of Java class files, which is bytecode, not native code.
    sourceProvenance = with lib.sourceTypes; [
      fromSource
      binaryBytecode
    ];
  };
})
