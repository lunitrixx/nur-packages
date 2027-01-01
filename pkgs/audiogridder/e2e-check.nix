# End-to-end test of the audiogridder package on Linux: a real AudioGridder server and a real plugin client, with
# one remote effect from nixpkgs (lsp-plugins "Chorus Stereo").
#
# The host (e2e-host) is a small JUCE program built from the same source tarball as the plugin. It restores a plugin
# state that names the remote effect, renders a 1 kHz sine through the VST3 plugin and fails unless the output is
# non-silent and differs from the input. The plugin connects to the server over loopback (127.0.0.1:55056 for the
# server, 55088 for the client). Both run under Xvfb.
{
  lib,
  stdenv,
  testers,
  cmake,
  ninja,
  pkg-config,
  lsp-plugins,
  dejavu_fonts,
  xorg-server,
  coreutils,
  writeText,
  writeShellScript,
  audiogridder,
}:
let
  # The effect as the server lists it after its VST3 scan ("VST3-<name>-<hash>").
  effectId = "VST3-Chorus Stereo-c0d6180d";

  # One loaded plugin in the version 7 state layout (Client-side LoadedPlugin::toJson, an array by index).
  loadedPlugin = [
    "" # ID_DEPRECATED
    "Chorus Stereo" # NAME
    "" # SETTINGS: empty, the server starts the effect with its defaults
    [ ] # PRESETS
    [ ] # PARAMS (legacy)
    false # BYPASSED
    effectId # ID
    "Stereo" # LAYOUT
    0 # MONO_CHANNELS
    0 # ACTIVE_CHANNEL
    [ ] # PARAMSLIST: no parameter overrides
    1 # OVERSAMPLING_FACTOR
  ];

  state = writeText "audiogridder-e2e-state.json" (
    builtins.toJSON {
      version = 7;
      Mode = "FX";
      activeServerStr = "127.0.0.1";
      loadedPlugins = [ loadedPlugin ];
    }
  );

  serverConfig = writeText "audiogridderserver.cfg" (
    builtins.toJSON {
      AllowedClients = [ ];
      CrashReporting = false;
      ExcludePlugins = [ ];
      ID = 0;
      LV2 = false;
      Logger = true;
      ScanForPlugins = true;
      ScreenCapturingOff = true;
      Tracer = false;
      # "VST" enables the VST3 scan in the server config; "VST2" is the VST2 SDK host and stays off.
      VST = true;
      VST2 = false;
      VST3Folders = [ "${lsp-plugins}/lib/vst3" ];
      VSTNoStandardFolders = true;
      VST2Folders = [ ];
      LV2Folders = [ ];
    }
  );

  clientConfig = writeText "audiogridderplugin.cfg" (
    builtins.toJSON {
      Servers = [ "127.0.0.1" ];
      LastServer = "127.0.0.1";
      CrashReporting = false;
      Logger = true;
      Tracer = false;
    }
  );

  host = stdenv.mkDerivation {
    pname = "audiogridder-e2e-host";
    inherit (audiogridder) version src;

    # The host links the same JUCE modules as the plugin, so it takes the plugin's libraries.
    postPatch = ''
      cp -r ${./e2e-host} e2e-host
    '';

    dontUseCmakeConfigure = true;

    nativeBuildInputs = [
      cmake
      ninja
      pkg-config
    ];

    buildInputs = audiogridder.buildInputs;

    buildPhase = ''
      runHook preBuild
      cmake -S e2e-host -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
      cmake --build build
      runHook postBuild
    '';

    installPhase = ''
      runHook preInstall
      install -Dm755 build/AudioGridderE2EHost_artefacts/Release/AudioGridderE2EHost $out/bin/AudioGridderE2EHost
      runHook postInstall
    '';

    strictDeps = true;

    meta = {
      mainProgram = "AudioGridderE2EHost";
      platforms = [ "x86_64-linux" ];
    };
  };

  serverHome = "/var/lib/audiogridder-server";
  clientHome = "/var/lib/audiogridder-client";
in
testers.runNixOSTest {
  name = "audiogridder-e2e";

  nodes.machine = {
    virtualisation = {
      memorySize = 3072;
      cores = 2;
    };

    fonts.packages = [ dejavu_fonts ];

    environment.systemPackages = [
      audiogridder
      host
    ];

    users.users.audiogridder = {
      isSystemUser = true;
      group = "audiogridder";
      home = serverHome;
    };
    users.groups.audiogridder = { };

    # One display for the server and the host. The sandbox-free VM gives Xvfb a normal /tmp/.X11-unix.
    systemd.services.xvfb = {
      wantedBy = [ "multi-user.target" ];
      serviceConfig = {
        ExecStart = "${xorg-server}/bin/Xvfb :99 -screen 0 1280x1024x24 -nolisten tcp";
        Restart = "on-failure";
      };
    };

    systemd.services.audiogridder-server = {
      wantedBy = [ "multi-user.target" ];
      after = [ "xvfb.service" ];
      requires = [ "xvfb.service" ];
      environment = {
        HOME = serverHome;
        DISPLAY = ":99";
      };
      serviceConfig = {
        User = "audiogridder";
        Group = "audiogridder";
        StateDirectory = "audiogridder-server";
        ExecStartPre = writeShellScript "audiogridder-server-config" ''
          mkdir -p ${serverHome}/.audiogridder
          install -m644 ${serverConfig} ${serverHome}/.audiogridder/audiogridderserver.cfg
        '';
        ExecStart = "${lib.getExe audiogridder} -server";
        Restart = "no";
      };
    };
  };

  testScript = ''
    start_all()

    try:
        machine.wait_for_unit("xvfb.service")
        machine.wait_for_unit("audiogridder-server.service")
        machine.wait_for_open_port(55056)
        # The server writes its plugin cache when the VST3 scan of lsp-plugins is done.
        machine.wait_until_succeeds("test -s ${serverHome}/.audiogridder/audiogridderserver.cache", timeout=900)
        machine.sleep(5)

        machine.succeed("mkdir -p ${clientHome}/.audiogridder && install -m644 ${clientConfig} ${clientHome}/.audiogridder/audiogridderplugin.cfg")
        machine.succeed(
            "systemd-run --unit=e2e-host --collect --setenv=HOME=${clientHome} --setenv=DISPLAY=:99 "
            "sh -c '${coreutils}/bin/timeout 200 ${lib.getExe host} ${audiogridder}/lib/vst3/AudioGridder.vst3 ${state} "
            "> /tmp/host.log 2>&1; echo $? > /tmp/host.status'"
        )
        machine.sleep(45)
        machine.wait_until_succeeds("test -s /tmp/host.status", timeout=300)
        status = int(machine.succeed("cat /tmp/host.status").strip())
        print("host-status", status)
        print("HOST-LOG-BEGIN\n" + machine.succeed("cat /tmp/host.log") + "HOST-LOG-END")
        print("CLIENT-LOG-BEGIN\n" + machine.succeed(
            "grep -E 'loading|\\.\\.\\.ok|failed|E_TIMEOUT|error|warning' ${clientHome}/.audiogridder/log/FX/*latest.log 2>/dev/null | head -n 60 || true") + "CLIENT-LOG-END")
        if status != 0:
            raise Exception(f"host failed with status {status}")
        machine.succeed("grep -q '^PASS' /tmp/host.log")
    finally:
        # The server runs as a unit of this test only: stop it whatever the outcome.
        machine.systemctl("stop audiogridder-server.service")
        machine.systemctl("stop xvfb.service")
  '';
}
