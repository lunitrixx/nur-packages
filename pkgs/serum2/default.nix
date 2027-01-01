# Xfer Serum 2 for Linux, VST3 only, from the Xfer Records beta. Not in nixpkgs.
#
# The download sits behind an Xfer account login, so the archive cannot be
# fetched: requireFile makes the build stop with the instructions below until
# the file is in the store. The library list and the layout were measured from
# the real archive (2026-11-05): ldd of Serum2.so and its moduleinfo.json.
#
# Requires glibc >= 2.38 and an AVX2 CPU.
{
  lib,
  stdenv,
  requireFile,
  autoPatchelfHook,
  libSM,
  libICE,
  libX11,
  libXext,
  libxcb,
  libxcb-util,
  libxcb-cursor,
  libxcb-keysyms,
  libxkbcommon,
  freetype,
  glib,
  cairo,
  pango,
  harfbuzz,
  fontconfig,
  expat,
  curl,
  zstd,
  callPackage,
}:
let
  versionInfo = lib.importJSON ./version.json;
  inherit (versionInfo) version;
  inherit (versionInfo.source) fileName hash;
in
stdenv.mkDerivation (finalAttrs: {
  pname = "serum2";
  inherit version;

  # The store name is the archive's file name, because the instructions in the
  # message add the file to the store under that name.
  # requireFile marks the source unfree as well. Its pname is set to the package's
  # so that a predicate naming the package (as the flake's and consumers' do)
  # allows the source too.
  src =
    (requireFile {
      name = fileName;
      inherit hash;
      message = ''
        Xfer Serum 2 for Linux is a beta behind an Xfer Records login (you must own
        Serum 2 and have an Xfer account). Download the Linux beta archive from the
        Xfer Records site (xferrecords.com, beta forum), then:

          cp <downloaded-file> ${fileName}
          nix-store --add-fixed sha256 ${fileName}

        The archive must have the hash ${hash}.
        Do not send the file itself to the repository maintainers.
      '';
    }).overrideAttrs
      { pname = "serum2"; };

  sourceRoot = ".";

  nativeBuildInputs = [
    autoPatchelfHook
  ];

  buildInputs = [
    libSM
    libICE
    libX11
    libXext
    libxcb
    libxcb-util
    libxcb-cursor
    libxcb-keysyms
    libxkbcommon
    freetype
    glib
    cairo
    pango
    harfbuzz
    fontconfig
    expat
    curl
    zstd
    (lib.getLib stdenv.cc.cc) # libstdc++, libgcc_s
  ];

  strictDeps = true;

  dontBuild = true;

  installPhase = ''
    runHook preInstall

    mkdir -p $out/lib/vst3
    cp -r Serum2.vst3 $out/lib/vst3/

    runHook postInstall
  '';

  passthru = {
    packageType = "custom";
    # The archive has to be in the store first. flake checks and ci.nix leave
    # the package out, so a build machine without the file stays green.
    requiresManualDownload = true;
    tests.ldd = callPackage ./check.nix { serum2 = finalAttrs.finalPackage; };
  };

  meta = {
    description = "Xfer Serum 2 wavetable synthesizer (VST3, Linux beta)";
    homepage = "https://xferrecords.com";
    sourceProvenance = with lib.sourceTypes; [ binaryNativeCode ];
    # Unfree, and the archive is behind a login: this repository never fetches or
    # redistributes it, the user adds it to the store (see the build message).
    license = lib.licenses.unfree;
    platforms = [ "x86_64-linux" ];
  };
})
