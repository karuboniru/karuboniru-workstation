# Modified base image for Fedora Silverblue

[![Build Ostree Container Image](https://github.com/karuboniru/karuboniru-workstation/actions/workflows/docker-publish.yml/badge.svg)](https://github.com/karuboniru/karuboniru-workstation/actions/workflows/docker-publish.yml)

Personal custom Fedora Silverblue (bootc) base image configuration.

GitHub Actions uses the previous image from `quay.io/karuboniru/karuboniru-workstation` as the build reference and publishes new images only to that repository.

## Building

For local testing on a Fedora machine with podman and rpm-ostree installed:

```sh
podman unshare -- rpm-ostree compose tree --repo repo --cachedir=cache --unified-core karuboniru-packages.yaml
```

Production builds happen in GitHub Actions using `scripts/publish-image.sh`. It publishes OCI images with `zstd:chunked` layers and verifies the layer annotations on the registry.

## Repository structure

- `karuboniru-packages.yaml` — root treefile defining this custom image
- `*.repo` — DNF repository definitions
- `manifests/base/` — upstream Fedora Silverblue base manifests
- `manifests/packages/` — workstation packages grouped by purpose
- `manifests/features/` — optional feature yamls (cvmfs, evtgen, root-pythia6, etc.)
- `etc/` — config files embedded into the image via `add-files`

See [CLAUDE.md](CLAUDE.md) for detailed architecture documentation.

## Upstream

Forked from [fedora-atomic-desktops](https://gitlab.com/fedora/ostree/sig).
