#!/bin/bash
set -euo pipefail

destination=./usr/lib/kernel-image
install -d "$destination"
for name in vmlinuz initramfs.img; do
    ln -fT ./usr/lib/modules/*/"$name" "$destination/$name"
done
