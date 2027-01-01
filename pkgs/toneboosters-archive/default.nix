{
  lib,
  stdenv,
  fetchurl,
  autoPatchelfHook,
  alsa-lib,
  fontconfig,
  freetype,
  curl,
  libGL,
  callPackage,
}:
let
  versionInfo = lib.importJSON ./version.json;
  inherit (versionInfo) version;
  inherit (versionInfo.source)
    urlTemplate
    userAgent
    hash
    ;

  # The vendor publishes no release tag, only a changelog page that links the
  # archive. Its download site answers the default user agent with 403.
  src = fetchurl {
    url = builtins.replaceStrings [ "{version}" ] [ version ] urlTemplate;
    inherit hash;
    curlOptsList = [
      "--user-agent"
      userAgent
    ];
  };

  package = stdenv.mkDerivation (finalAttrs: {
    pname = "toneboosters-archive";
    inherit version src;

    strictDeps = true;
    sourceRoot = ".";

    nativeBuildInputs = [ autoPatchelfHook ];

    buildInputs = [
      alsa-lib
      fontconfig
      freetype
      curl
      libGL
      # The plugins link the C++ runtime that the compiler ships.
      (lib.getLib stdenv.cc.cc)
    ];

    dontBuild = true;

    installPhase = ''
      runHook preInstall

      mkdir -p $out/bin $out/lib/vst $out/lib/vst3

      cp vst/*.so $out/lib/vst/

      for dir in vst3/*.vst3; do
        cp -r "$dir" $out/lib/vst3/
      done

      for f in app/*; do
        name=''${f#app/}
        cp "$f" "$out/bin/$name"
        chmod +x "$out/bin/$name"
      done

      runHook postInstall
    '';

    passthru = {
      packageType = "custom";
      tests.smoke = callPackage ./check.nix {
        toneboosters-archive = finalAttrs.finalPackage;
      };
    };

    meta = {
      description = "ToneBoosters Archive - collection of 17 professional audio plugins (VST2, VST3, standalone)";
      homepage = "https://www.toneboosters.com";
      changelog = versionInfo.source.url;
      sourceProvenance = [ lib.sourceTypes.binaryNativeCode ];
      # Proprietary, so it is allowed by name only (see nixpkgs-config.nix).
      license = lib.licenses.unfree;
      platforms = [ "x86_64-linux" ];
      maintainers = [ ];
      mainProgram = "TB_Equalizer_v4";
    };
  });
in
package
