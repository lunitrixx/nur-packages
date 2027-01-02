# nur-packages

Nix packages that nixpkgs does not have (`custom`), nixpkgs packages adjusted (`modified`) and packages patched for
another platform (`support`). The repository is usable as a flake input, as an overlay and as a
[NUR](https://github.com/nix-community/NUR) repository (`nur.repos.lunitrixx.<package>`).

## Usage

As a flake input:

```nix
{
  inputs.nur-packages.url = "github:lunitrixx/nur-packages";
  inputs.nur-packages.inputs.nixpkgs.follows = "nixpkgs";

  outputs = { self, nixpkgs, nur-packages, ... }: {
    # nixosConfigurations / packages ... use
    # nur-packages.packages.${system}.muscriptor
  };
}
```

As an overlay, which also makes the packages follow the `nixpkgs` configuration of the consumer (for example
`config.cudaSupport`):

```nix
nixpkgs.overlays = [ nur-packages.overlays.default ];
```

`toneboosters-archive` is proprietary (`unfree`). Nixpkgs refuses to build it unless the consumer allows it, for
example by name:

```nix
nixpkgs.config.allowUnfreePredicate = pkg: builtins.elem (lib.getName pkg) [ "toneboosters-archive" ];
```

Build and run one package directly:

```sh
nix build github:lunitrixx/nur-packages#muscriptor
nix run github:lunitrixx/nur-packages#muscriptor -- --help
```

## Packages

<!-- packages:start -->
| Name | Type | Version | Description | Licence |
| --- | --- | --- | --- | --- |
| `audiogridder` | custom | 1.3.6 | Network audio server and VST3/CLAP/LV2 plugin client that offloads plugins to a remote machine | MIT AND AGPL-3.0-only |
| `bitwig-agent` | custom | 0.10.3 | Independent community CLI and MCP bridge for Bitwig Studio, with its controller extension | MIT AND Apache-2.0 |
| `bitwig-studio6` | modified | 6.1.10 | Digital audio workstation | unfree |
| `crowdsec` | modified | 1.8.3 | Free, open-source and collaborative IPS | MIT |
| `fontbase` | custom | 2026.7.4 | Font management and productivity tool | unfree |
| `hadolint` | modified | 2.20.0 | Smarter Dockerfile linter that helps build best practice Docker images | GPL-3.0-only |
| `mimir` | modified | 3.2.8 | Grafana Mimir provides horizontally scalable, highly available, multi-tenant, long-term storage for Prometheus. | AGPL-3.0-only |
| `muscriptor` | custom | 0.4.0 | Music transcription to MIDI and sheet music using a transformer language model | MIT |
| `nats-server` | modified | 2.15.4 | High-Performance server for NATS | Apache-2.0 |
| `php85` | modified | 8.5.14 | HTML-embedded scripting language | PHP-3.01 |
| `php86` | modified | 8.6.1 | HTML-embedded scripting language | PHP-3.01 |
| `redis` | modified | 8.12.2 | Open source, advanced key-value store | AGPL-3.0-only |
| `serum2` | custom | 2.1.5-beta-2026-10-31 (manual) | Xfer Serum 2 wavetable synthesizer (VST3, Linux beta) | unfree |
| `toneboosters-archive` | custom | 2.1.8 | ToneBoosters Archive - collection of 17 professional audio plugins (VST2, VST3, standalone) | unfree |
<!-- packages:end -->

`serum2` is unfree and its archive sits behind a vendor login, so CI does not build it and the file has to be added to
the Nix store by hand; the build message gives the commands. A consumer allows it by name
(`nixpkgs.config.allowUnfreePredicate`) or with `allowUnfree`.

## Binary cache

The `check` workflow pushes the packages it builds to the public [Cachix](https://cachix.org) cache `lunitrixx`
(<https://lunitrixx.cachix.org>), once the flake check and the builds have succeeded: on pull requests from this
repository and on the daily run. Forks never push. The cache holds only free packages: a package with an unfree licence, a package without a
licence, and any package that depends on an unfree derivation is never pushed.

Use it as a substituter:

```nix
{
  nix.settings = {
    substituters = [ "https://lunitrixx.cachix.org" ];
    trusted-public-keys = [ "lunitrixx.cachix.org-1:8Sm7bQDWU+CDDIjh8XVb6A3/52pO28T9y+cNYMMm+n4=" ];
  };
}
```

Or for a single command, without changing the configuration:

```sh
nix build --option extra-substituters https://lunitrixx.cachix.org \
  --option extra-trusted-public-keys lunitrixx.cachix.org-1:8Sm7bQDWU+CDDIjh8XVb6A3/52pO28T9y+cNYMMm+n4= \
  github:lunitrixx/nur-packages#muscriptor
```

## Development

- Packaging rules for every package, with the nixpkgs manual sections they follow: [docs/PACKAGING.md](docs/PACKAGING.md).
- Enter `nix develop` once to get the pre-commit hook: it formats the tree and regenerates the package table above.
- `nix fmt` formats the whole tree without arguments (Nix with nixfmt, Python with ruff). `nix flake check` fails on an
  unformatted file. The `.editorconfig` holds the indentation and line endings the formatters produce.
- `nix flake check` builds every package and runs its checks.
- `nix-env -f . -qa '*' --meta --xml --option restrict-eval true --option allow-import-from-derivation true -I nixpkgs=<locked nixpkgs> -I "$PWD" --arg pkgs 'import <nixpkgs> {}' >/dev/null`
  is the evaluation the NUR runs. The `-I "$PWD"` is needed in restricted evaluation for the repository's own files.
- `python3 scripts/updater/index.py [--check] [package...]` moves `pkgs/<name>/version.json` to the newest GitHub release; packages with a `manual` source are skipped.
- `python3 scripts/list/index.py` regenerates the package table above.
- `npx --yes --package=renovate@45.47.1 -- renovate-config-validator renovate.json` checks the Renovate configuration.

## Licence

The repository's own files are released under the [MIT licence](LICENSE). Every package states the licence of the
software it packages in `meta.license`; that software keeps its own licence terms.
