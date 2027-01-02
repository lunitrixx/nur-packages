# Cases of lib/start-test.nix that must pass or fail. Not part of `nix flake check`: each case starts a virtual
# machine. Build one case with:
#   nix build --no-link --print-build-logs -f tests/start-test/cases.nix <case>
# The case `ok` must build; `exits`, `restarts` and `noport` must fail with the message named in
# docs/exec-plans/active/2027-01-02-start-test.md; `empty` must fail at evaluation.
{
  # The locked nixpkgs of this repository: legacyPackages of the flake holds only the packages of this repository.
  pkgs ? (builtins.getFlake (toString ../..)).inputs.nixpkgs.legacyPackages.${builtins.currentSystem},
}:
let
  startTest = pkgs.callPackage ../../lib/start-test.nix;
in
{
  ok = startTest {
    name = "redis-ok";
    config.services.redis.servers.main = {
      enable = true;
      port = 6379;
    };
    units = [ "redis-main" ];
    ports = [ 6379 ];
    script = "${pkgs.redis}/bin/redis-cli -p 6379 ping | grep -qx PONG";
  };

  # A unit that fails at once.
  exits = startTest {
    name = "exits";
    config.systemd.services.exits = {
      wantedBy = [ "multi-user.target" ];
      serviceConfig = {
        Type = "simple";
        ExecStart = "${pkgs.coreutils}/bin/false";
      };
    };
    units = [ "exits" ];
  };

  # A unit that restarts again and again: systemd's start limit is disabled so that it keeps restarting.
  restarts = startTest {
    name = "restarts";
    config.systemd.services.restarts = {
      wantedBy = [ "multi-user.target" ];
      startLimitIntervalSec = 0;
      serviceConfig = {
        Type = "simple";
        ExecStart = "${pkgs.coreutils}/bin/true";
        Restart = "always";
        RestartSec = 1;
      };
    };
    units = [ "restarts" ];
  };

  # A running unit with a port that nothing listens on.
  noport = startTest {
    name = "noport";
    config.services.redis.servers.main = {
      enable = true;
      port = 6379;
    };
    units = [ "redis-main" ];
    ports = [ 6380 ];
  };

  # A test that checks nothing.
  empty = startTest {
    name = "empty";
    config.services.redis.servers.main = {
      enable = true;
      port = 6379;
    };
  };
}
