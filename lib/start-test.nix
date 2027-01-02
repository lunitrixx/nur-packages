# Starts a package in a native NixOS container and fails unless it runs. A package passes its own arguments in
# passthru.startTest; scripts/start/index.py builds that test.
#
# The test is a NixOS test with one small virtual machine, which starts one declarative container `app` with the
# package. The container is ephemeral and has a private network, so nothing is written to the machine's state.
# The test runs inside the Nix build sandbox, without root and without network on the host.
#
# callPackage fills a missing argument from nixpkgs with the same name: pkgs.units is a real package. Every option
# is therefore read from the argument set, with its own default, and not taken as a formal argument.
{
  lib,
  testers,
  writeShellScript,
  bash,
  xorg-server,
  ...
}@args:
let
  name = args.name;
  config = args.config;
  units = args.units or [ ];
  ports = args.ports or [ ];
  script = args.script or null;
  graphical = args.graphical or false;
  memory = args.memory or 2048;
  diskSize = args.diskSize or 4096;
  checkScript = if script == null then null else writeShellScript "start-check-${name}" script;
  # A program that needs a display gets one: a virtual X server on :99, and a normal user to run the program as.
  # DISPLAY is global, so the program needs no option of its own for it.
  graphicalModule = {
    systemd.globalEnvironment.DISPLAY = ":99";
    systemd.services.xvfb = {
      wantedBy = [ "multi-user.target" ];
      serviceConfig = {
        ExecStart = "${xorg-server}/bin/Xvfb :99 -screen 0 1280x1024x24 -nolisten tcp";
        Restart = "on-failure";
      };
    };
    users.users.tester.isNormalUser = true;
  };
in
# A test that checks nothing passes whether or not the package runs, so it is refused at evaluation time.
if units == [ ] && ports == [ ] && script == null then
  throw "start test ${name} checks nothing: give units, ports or script"
else
  testers.runNixOSTest {
    name = "start-${name}";

    nodes.machine = {
      virtualisation.memorySize = memory;
      virtualisation.diskSize = diskSize;
      # The check script is a store path of its own; the machine needs it in its store to run it.
      virtualisation.additionalPaths = lib.optional (checkScript != null) checkScript;

      containers.app = {
        ephemeral = true;
        privateNetwork = true;
        hostAddress = "10.231.136.1";
        localAddress = "10.231.136.2";
        config = {
          imports = [ config ] ++ lib.optional graphical graphicalModule;
        };
      };
    };

    testScript =
      let
        startCheck = lib.optionalString (checkScript != null) ''
          def run_start_check():
              status, out = machine.execute("nixos-container run app -- ${checkScript}")
              if status != 0:
                  raise Exception(f"the start check of ${name} failed with status {status}\n{out}")
        '';
        checks =
          map (unit: "check_unit(${builtins.toJSON unit})") units
          ++ map (port: "check_port(${toString port})") ports
          ++ lib.optional (checkScript != null) "run_start_check()";
      in
      ''
        import shlex
        import time

        def in_app(*argv):
            return machine.execute("nixos-container run app -- " + " ".join(shlex.quote(a) for a in argv))

        def unit_state(unit):
            status, out = in_app("systemctl", "show", unit, "-p", "ActiveState", "-p", "NRestarts", "-p", "ActiveEnterTimestampMonotonic")
            return dict(line.split("=", 1) for line in out.splitlines() if "=" in line)

        def journal(unit):
            _, out = in_app("journalctl", "-u", unit, "-n", "30", "--no-pager")
            return out

        # A unit that fails is reported at once. A unit that is inactive for half a minute never started, and one
        # that is neither active nor inactive (starting, restarting) gets two minutes before the test gives up.
        def wait_active(unit):
            start = time.monotonic()
            inactive_since = None
            while True:
                state = unit_state(unit)
                active = state.get("ActiveState", "unknown")
                if active == "active":
                    return state
                if active == "failed":
                    raise Exception(f"unit {unit} failed in the container\n{journal(unit)}")
                if active == "inactive":
                    inactive_since = inactive_since or time.monotonic()
                    if time.monotonic() - inactive_since > 30:
                        raise Exception(f"unit {unit} is inactive in the container and does not start\n{journal(unit)}")
                else:
                    inactive_since = None
                if time.monotonic() - start > 120:
                    raise Exception(f"unit {unit} is not active after 120 s, last state {state}\n{journal(unit)}")
                time.sleep(1)

        # A restart changes ActiveEnterTimestampMonotonic and NRestarts, so comparing the whole state catches both.
        def check_unit(unit):
            first = wait_active(unit)
            time.sleep(10)
            second = unit_state(unit)
            if second != first:
                raise Exception(f"unit {unit} is not stable: {first} became {second} within ten seconds\n{journal(unit)}")

        # Bash's /dev/tcp is the only probe here that needs no extra program in the container.
        def check_port(port):
            deadline = time.monotonic() + 60
            while True:
                status, _ = in_app("${bash}/bin/bash", "-c", f"exec 3<>/dev/tcp/127.0.0.1/{port}")
                if status == 0:
                    return
                if time.monotonic() > deadline:
                    raise Exception(f"nothing listens on port {port} inside the container after 60 s")
                time.sleep(1)

        ${startCheck}
        machine.wait_for_unit("multi-user.target")
        machine.succeed("nixos-container start app")
        ${lib.concatStringsSep "\n" checks}
        print("start test ${name}: every check passed")
      '';
  }
