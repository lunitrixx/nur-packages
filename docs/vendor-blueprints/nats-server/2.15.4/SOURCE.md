# Vendor blueprint: NATS server 2.15.4

- Repository: https://github.com/nats-io/nats-server
- Tag: `v2.15.4` (tag object `13a6ce7eca8cbbe13beb27d85e6c63ba3cbed3af`)
- Commit: `0045630c9d65e23d6173642b071d4c5d78d0de87`
- Path: `docker/Dockerfile.nightly` (stored unmodified in this directory; git blob `3878c5a5de9ff2f73008ebea9b27f27a6b10afa5`)
- Licence of the repository: Apache License 2.0 (`LICENSE`)

The vendor's Dockerfile builds the server, the NATS CLI and `nsc` from sibling checkouts, with `go build -trimpath` and
`CGO_ENABLED=0`. The package in `pkgs/nats-server` builds the root module of the same tag with the recipe of nixpkgs, which
uses `-trimpath` too and keeps cgo at its default. The vendor's release build is `.goreleaser.yml` of the same tag.
