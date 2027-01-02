{
  pkgs ? import <nixpkgs> { config = import ./nixpkgs-config.nix; },
}:
{
  audiogridder = pkgs.callPackage ./pkgs/audiogridder { };
  bitwig-agent = pkgs.callPackage ./pkgs/bitwig-agent { };
  bitwig-studio6 = pkgs.callPackage ./pkgs/bitwig-studio6 { };
  crowdsec = pkgs.callPackage ./pkgs/crowdsec { };
  fontbase = pkgs.callPackage ./pkgs/fontbase { };
  hadolint = pkgs.callPackage ./pkgs/hadolint { };
  mimir = pkgs.callPackage ./pkgs/mimir { };
  muscriptor = pkgs.callPackage ./pkgs/muscriptor { };
  nats-server = pkgs.callPackage ./pkgs/nats-server { };
  php85 = pkgs.callPackage ./pkgs/php85 { };
  php86 = pkgs.callPackage ./pkgs/php86 { };
  redis = pkgs.callPackage ./pkgs/redis { };
  serum2 = pkgs.callPackage ./pkgs/serum2 { };
  toneboosters-archive = pkgs.callPackage ./pkgs/toneboosters-archive { };
}
