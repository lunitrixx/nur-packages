# AudioGridder, x86_64-linux only: a network audio server and a VST3, CLAP and LV2 plugin client that offloads plugins
# to a remote machine. The upstream is a fork of apohl79/audiogridder.
#
# Built from the release source tarball with the upstream CMake build (CMakeLists.txt in the tarball), not from the
# tag archive: the tarball bundles JUCE and clap-juce-extensions, which the tag archive does not contain.
#
# nixpkgs ships JUCE 8 only, so JUCE comes from the tarball. FFmpeg and WebP are linked dynamically from nixpkgs
# (AG_ENABLE_DYNAMIC_LINKING); the upstream CI uses prebuilt static dependencies instead.
#
# Licence: the sources are MIT. The bundled JUCE is AGPLv3 or commercially licensed; see the source's
# JUCE/LICENSE.md. The package takes the AGPLv3 option, which is a free licence, so no unfree predicate is needed.
{
  lib,
  stdenv,
  fetchurl,
  cmake,
  ninja,
  pkg-config,
  autoPatchelfHook,
  symlinkJoin,
  boost,
  ffmpeg-headless,
  libwebp,
  alsa-lib,
  freetype,
  fontconfig,
  libGL,
  libX11,
  libXcomposite,
  libXcursor,
  libXext,
  libXi,
  libXinerama,
  libXrandr,
  libXrender,
  libXtst,
  libxcb,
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
  assetName = lib.replaceStrings [ "{version}" ] [ version ] versionInfo.source.asset;

  ffmpegRoot = symlinkJoin {
    name = "audiogridder-ffmpeg-root";
    paths = [
      (lib.getDev ffmpeg-headless)
      (lib.getLib ffmpeg-headless)
      (lib.getDev libwebp)
      (lib.getLib libwebp)
    ];
  };
  gccTools = lib.getBin stdenv.cc.cc;
in
stdenv.mkDerivation (finalAttrs: {
  pname = "audiogridder";
  inherit version;

  src = fetchurl {
    url = "https://github.com/${owner}/${repo}/releases/download/${tag}/${assetName}";
    inherit hash;
  };

  # The server's CPU monitor thread (Server/Source/CPUInfo.cpp) never sleeps on Linux: the loop spins a full
  # core while the server runs. The patch makes it wait like the other platforms.
  patches = [
    ./cpuinfo-linux-sleep.patch
    # The audio thread prepares the chain, but the command loop may add plugins first: the warm-up loop then
    # never advances with a block size of 0. Prepare in init() and guard the loop.
    ./prepare-before-plugins.patch
  ];

  # The Linux post-build strip calls /usr/bin/strip, which does not exist in the sandbox.
  # The plugin looks for its tray app under /usr/local/share on Linux. Without it, the plugin
  # opens a "tray not found" alert, which crashes in a headless session.
  # Point the lookup at the tray app installed in this output.
  postPatch = ''
    substituteInPlace CMakeLists.txt --replace-fail "/usr/bin/strip" "\''${CMAKE_STRIP}"
    substituteInPlace Plugin/Source/PluginProcessor.cpp --replace-fail \
      'path << "/local/share/audiogridder/AudioGridderPluginTray";' \
      'path = "${placeholder "out"}/libexec/audiogridder/AudioGridderPluginTray";'
  '';

  nativeBuildInputs = [
    cmake
    ninja
    pkg-config
    autoPatchelfHook
  ];

  buildInputs = [
    boost
    ffmpeg-headless
    libwebp
    alsa-lib
    freetype
    fontconfig
    libGL
    libX11
    libXcomposite
    libXcursor
    libXext
    libXi
    libXinerama
    libXrandr
    libXrender
    libXtst
    libxcb
  ];

  cmakeFlags = [
    (lib.cmakeBool "AG_WITH_PLUGIN" true)
    (lib.cmakeBool "AG_WITH_SERVER" true)
    (lib.cmakeBool "AG_WITH_TESTS" false)
    (lib.cmakeBool "AG_WITH_TRACEREADER" false)
    (lib.cmakeBool "AG_ENABLE_DYNAMIC_LINKING" true)
    (lib.cmakeBool "AG_ENABLE_SENTRY" false)
    (lib.cmakeBool "AG_VST2_PLUGIN_ENABLED" false)
    (lib.cmakeBool "AG_AAX_PLUGIN_ENABLED" false)
    (lib.cmakeBool "AG_LV2_PLUGIN_ENABLED" true)
    (lib.cmakeBool "AG_CLAP_PLUGIN_ENABLED" true)
    (lib.cmakeFeature "FFMPEG_ROOT" "${ffmpegRoot}")
    # The plugins are built with -flto. Static archives need the LTO-aware
    # archiver, otherwise the JUCE objects inside SharedCode.a are invisible to
    # the linker ("undefined reference to juce::String::~String").
    (lib.cmakeFeature "CMAKE_AR" "${gccTools}/bin/gcc-ar")
    (lib.cmakeFeature "CMAKE_RANLIB" "${gccTools}/bin/gcc-ranlib")
    (lib.cmakeFeature "CMAKE_NM" "${gccTools}/bin/gcc-nm")
  ];

  # Copies from the build tree. The Linux strip step also writes unstripped copies to ./debug, skipped here.
  installPhase = ''
    runHook preInstall

    mkdir -p $out/bin $out/libexec/audiogridder $out/lib/vst3 $out/lib/clap $out/lib/lv2
    find . -path ./debug -prune -o -name AudioGridderServer -type f -exec install -m755 -t $out/bin {} +
    find . -path ./debug -prune -o -name AudioGridderPluginTray -type f -exec install -m755 -t $out/libexec/audiogridder {} +
    find . -path ./debug -prune -o -name '*.vst3' -type d -exec cp -r -t $out/lib/vst3 {} +
    find . -path ./debug -prune -o -name '*.clap' -type f -exec install -m755 -t $out/lib/clap {} +
    find . -path ./debug -prune -o -name '*.lv2' -type d -exec cp -r -t $out/lib/lv2 {} +

    runHook postInstall
  '';

  strictDeps = true;

  passthru = {
    packageType = "custom";
    tests = {
      smoke = callPackage ./check.nix { audiogridder = finalAttrs.finalPackage; };
      e2e = callPackage ./e2e-check.nix { audiogridder = finalAttrs.finalPackage; };
    };
    # The server needs a display even in -server mode (its splash window), so it runs under the virtual X server
    # of the start test, as a normal user. Its port answers once the plugin list is loaded.
    startTest = callPackage ../../lib/start-test.nix {
      name = "audiogridder";
      graphical = true;
      config.systemd.services.audiogridder-server = {
        wantedBy = [ "multi-user.target" ];
        after = [ "xvfb.service" ];
        requires = [ "xvfb.service" ];
        serviceConfig = {
          User = "tester";
          ExecStart = "${lib.getExe finalAttrs.finalPackage} -server";
          Restart = "no";
        };
      };
      units = [
        "xvfb"
        "audiogridder-server"
      ];
      ports = [ 55056 ];
      memory = 3072;
    };
  };

  meta = {
    description = "Network audio server and VST3/CLAP/LV2 plugin client that offloads plugins to a remote machine";
    homepage = "https://github.com/MistaMin/audiogridder";
    changelog = "https://github.com/MistaMin/audiogridder/blob/${tag}/CHANGELOG.md";
    # MIT for the sources (COPYING); AGPL-3.0 for the bundled JUCE (JUCE/LICENSE.md), the option taken here.
    license = with lib.licenses; [
      mit
      agpl3Only
    ];
    platforms = [ "x86_64-linux" ];
    mainProgram = "AudioGridderServer";
    maintainers = [ ];
  };
})
