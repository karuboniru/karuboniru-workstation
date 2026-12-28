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

## Boot console

[Bootvine](https://copr.fedorainfracloud.org/coprs/yanqiyu/bootvine/) uses the kernel console on tty12 from the initramfs through graphical login and again at shutdown. It starts by default without extra kernel arguments. Plymouth stays installed but its splash services are masked. Interactive virtual terminals still use kmscon.

The image sets the console font to Terminus 16×32 (`ter-v32n`). Existing machines may retain a local `FONT=` setting in `/etc/vconsole.conf` after an upgrade. The initramfs uses the copy built into the image.

The Fedora RPM starts `bootvine-initrd.service` after console setup. After switching root, systemd starts a fresh `bootvine.service` to take over tty12 under the host SELinux policy.

After booting the image, run `sudo bootvine health`. Check `journalctl -b -u bootvine-initrd.service -u bootvine.service -u systemd-vconsole-setup.service` for `released the console` followed by `received the console`. To inspect the previous shutdown, use `journalctl -b -1 -u bootvine-shutdown.service`.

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
