# FontBase is published only as an AppImage. The AppImage is unpacked so that its desktop entry and icon can be
# installed: the wrapper alone gives no launcher. The version and the AppImage hash come from version.json, which
# scripts/updater reads from the vendor's update feed.
{
  lib,
  callPackage,
  fetchurl,
  appimageTools,
  xwininfo,
  util-linux,
}:
let
  versionInfo = lib.importJSON ./version.json;
  inherit (versionInfo) version;
  inherit (versionInfo.source) urlTemplate hash;
  pname = "fontbase";
  mainProgram = "fontbase";
  src = fetchurl {
    url = builtins.replaceStrings [ "{version}" ] [ version ] urlTemplate;
    inherit hash;
  };
  appimageContents = appimageTools.extract {
    inherit pname version src;
  };
  # The package refers to itself in its start test, so the test has to be a recursive binding.
  package = appimageTools.wrapType2 {
    inherit pname version src;
    # The desktop entry starts AppRun, which is not on the PATH of a user; it is pointed at the wrapper instead.
    extraInstallCommands = ''
      install -m 444 -D ${appimageContents}/fontbase-app.desktop $out/share/applications/${pname}.desktop
      substituteInPlace $out/share/applications/${pname}.desktop --replace-fail 'Exec=AppRun' 'Exec=${mainProgram}'
      install -m 444 -D ${appimageContents}/fontbase-app.png $out/share/icons/hicolor/512x512/apps/${pname}.png
    '';
    passthru = {
      packageType = "custom";
      # A process that runs may still show no window, so the test waits for the main window in the container's X
      # server. Electron refuses to run as root, so the program runs as the normal user of the test. The vendor's
      # desktop entry passes --no-sandbox as well, so the test starts the program the way a user does.
      startTest = callPackage ../../lib/start-test.nix {
        name = "fontbase";
        graphical = true;
        config.environment.systemPackages = [
          package
          xwininfo
        ];
        script = ''
          set -eu
          export DISPLAY=:99
          log=/tmp/fontbase-start.log
          # The working directory is the user's: the sandbox cannot start from a directory of root.
          cd /home/tester
          ${util-linux}/bin/runuser -u tester -- env DISPLAY=:99 HOME=/home/tester \
            ${lib.getExe package} --no-sandbox > "$log" 2>&1 &
          pid=$!

          found=
          for _ in $(seq 1 120); do
            if ${lib.getExe xwininfo} -root -tree | grep -q '"FontBase"'; then
              found=1
              break
            fi
            sleep 1
          done
          if [ -z "$found" ]; then
            ${lib.getExe xwininfo} -root -tree >&2 || true
            cat "$log" >&2
            exit 1
          fi
          kill "$pid" 2>/dev/null || true
        '';
      };
    };
    meta = {
      inherit mainProgram;
      description = "Font management and productivity tool";
      homepage = "https://fontba.se";
      license = lib.licenses.unfree;
      sourceProvenance = with lib.sourceTypes; [ binaryNativeCode ];
      platforms = [ "x86_64-linux" ];
      maintainers = [ ];
    };
  };
in
package
