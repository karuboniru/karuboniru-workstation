#!/bin/bash
set -euo pipefail

destination=./usr/share/fcitx5/pinyin/dictionaries
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

download() {
    curl --fail --location --silent --show-error --retry 3 --output "$2" "$1"
}

download https://api.github.com/repos/felixonmars/fcitx5-pinyin-zhwiki/releases/latest "$work/release.json"
jq -er '.assets[] | select(.name | endswith(".dict")) | .browser_download_url' \
    "$work/release.json" > "$work/urls"

while IFS= read -r url; do
    name=${url##*/}
    # Strip the release date so upgrades replace the same Fcitx dictionary.
    if [[ $name =~ ^(.+)-[0-9]{8}\.dict$ ]]; then
        name=${BASH_REMATCH[1]}.dict
    fi
    download "$url" "$work/$name"
done < "$work/urls"

download https://github.com/outloudvi/mw2fcitx/releases/latest/download/moegirl.dict "$work/moegirl.dict"
install -d "$destination"
install -m 0644 "$work"/*.dict "$destination/"
