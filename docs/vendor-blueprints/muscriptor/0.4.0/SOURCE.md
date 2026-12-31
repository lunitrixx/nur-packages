# Vendor blueprint: MuScriptor 0.4.0

- Repository: https://github.com/muscriptor/muscriptor
- Tag: `v0.4.0`
- Commit: `8a1ef88672cc23c26619adaff37ec48d82c0b906`
- Path: `Dockerfile` (stored unmodified in this directory)
- Licence of the repository: MIT (`LICENSE`, "Copyright (c) 2026 Kyutai x Mirelo")

The package in `pkgs/muscriptor` follows this Dockerfile's build steps: the `web/` UI is built with pnpm and
Vite into `muscriptor/web_dist`, the Python package is built with hatchling, and the runtime tools (fluidsynth,
MuseScore) are provided on `PATH` and through `MUSCRIPTOR_MUSESCORE`. The Docker image itself is not packaged.
Model weights are not part of the repository and not part of the package.
