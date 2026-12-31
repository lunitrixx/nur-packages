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

Build and run one package directly:

```sh
nix build github:lunitrixx/nur-packages#muscriptor
nix run github:lunitrixx/nur-packages#muscriptor -- --help
```

## Packages

<!-- packages:start -->
| Name | Type | Version | Description | Licence |
| --- | --- | --- | --- | --- |
| `bitwig-agent` | custom | 0.10.3 | Independent community CLI and MCP bridge for Bitwig Studio, with its controller extension | MIT AND Apache-2.0 |
| `muscriptor` | custom | 0.4.0 | Music transcription to MIDI and sheet music using a transformer language model | MIT |
| `serum2` | custom | 2.1.5-beta-2026-10-31 (manual) | Xfer Serum 2 wavetable synthesizer (VST3, Linux beta) | unfree |
<!-- packages:end -->

`serum2` is unfree and its archive sits behind a vendor login, so CI does not build it and the file has to be added to
the Nix store by hand; the build message gives the commands. A consumer allows it by name
(`nixpkgs.config.allowUnfreePredicate`) or with `allowUnfree`.

## Development

- `nix flake check` builds every package and runs its checks.
- `nix-env -f . -qa '*' --meta --xml --option restrict-eval true --option allow-import-from-derivation true -I nixpkgs=<locked nixpkgs> -I "$PWD" --arg pkgs 'import <nixpkgs> {}' >/dev/null`
  is the evaluation the NUR runs. The `-I "$PWD"` is needed in restricted evaluation for the repository's own files.
- `python3 scripts/updater/index.py [--check] [package...]` moves `pkgs/<name>/version.json` to the newest GitHub release; packages with a `manual` source are skipped.
- `python3 scripts/list/index.py` regenerates the package table above.

## Licence

The repository's own files are released under the [MIT licence](LICENSE). Every package states the licence of the
software it packages in `meta.license`; that software keeps its own licence terms.
