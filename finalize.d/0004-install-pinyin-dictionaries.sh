#!/bin/bash
set -euo pipefail

destination=./usr/share/fcitx5/pinyin/dictionaries
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

download() {
    local url=$1 output=$2 status=0
    shift 2
    curl --fail --location --silent --show-error --retry 3 \
        --dump-header "$work/headers" --output "$output" "$@" "$url" || status=$?
    # Redirects can contain signed URLs. Log only rate limit diagnostics.
    if [[ -s $work/headers ]]; then
        awk 'tolower($1) ~ /^(x-ratelimit-(limit|remaining|used|reset|resource)|retry-after):$/ {
            sub(/\r$/, ""); print
        }' "$work/headers" >&2
    fi
    return "$status"
}

release=https://api.github.com/repos/felixonmars/fcitx5-pinyin-zhwiki/releases/latest
if [[ -n ${GITHUB_TOKEN:-} ]]; then
    download "$release" "$work/release.json" --header @- <<< "Authorization: Bearer $GITHUB_TOKEN"
else
    download "$release" "$work/release.json"
fi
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
