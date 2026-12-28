"""Prepare a sparse skopeo dir image for publishing to the previous repository."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def sha256(digest):
    if not isinstance(digest, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError("Expected a SHA-256 digest")
    return digest[7:]


def diff_ids(config, manifest):
    rootfs = config["rootfs"]
    ids = rootfs["diff_ids"]
    if rootfs["type"] != "layers" or len(ids) != len(manifest["layers"]):
        raise ValueError("Layer count does not match rootfs.diff_ids")
    return [sha256(digest) for digest in ids]


def prepare(work):
    blobs = work / "image/blobs/sha256"
    current = json.loads((work / "manifest").read_bytes())
    config_name = sha256(current["config"]["digest"])
    config = json.loads((blobs / config_name).read_bytes())
    ids = diff_ids(config, current)
    previous = json.loads((work / "previous").read_bytes())
    old_config = json.loads((work / "config").read_bytes())
    old = dict(zip(diff_ids(old_config, previous), previous["layers"], strict=True))
    changed = [i for i, digest in enumerate(ids) if digest not in old]
    print(f"Reusing {len(ids) - len(changed)}/{len(ids)} layers, "
          f"compressing {len(changed)}", flush=True)
    if len(changed) == len(ids):
        return False

    output = work / "sparse"
    output.mkdir()
    replacements = {}
    if changed:
        # Give skopeo a valid temporary image containing only the changed tar streams.
        subset = work / "subset"
        subset.mkdir()
        layers = [current["layers"][i] for i in changed]
        for name in {sha256(layer["digest"]) for layer in layers}:
            os.link(blobs / name, subset / name)
        config["rootfs"]["diff_ids"] = ["sha256:" + ids[i] for i in changed]
        config.pop("history", None)
        data = json.dumps(config).encode()
        name = hashlib.sha256(data).hexdigest()
        (subset / name).write_bytes(data)
        descriptor = dict(current["config"], digest="sha256:" + name, size=len(data))
        temporary = dict(current, config=descriptor, layers=layers)
        (subset / "manifest.json").write_text(json.dumps(temporary))
        subprocess.run(["skopeo", "copy", "--format", "oci", "--dest-compress",
                        "--dest-compress-format=zstd:chunked", "--dest-force-compress-format",
                        f"dir:{subset}", f"dir:{output}"], check=True)
        result = json.loads((output / "manifest.json").read_bytes())
        if result["config"]["digest"] != descriptor["digest"]:
            raise ValueError("Unexpected config change during compression")
        replacements = dict(zip(changed, result["layers"], strict=True))

    # The registry already holds the old blobs. Only link the original, full config.
    os.link(blobs / config_name, output / config_name)
    layers = []
    for i, digest in enumerate(ids):
        if i in replacements:
            layers.append(replacements[i])
        else:
            layer = old[digest]
            sha256(layer["digest"])
            layers.append({
                "digest": layer["digest"], "size": layer["size"], "mediaType": layer["mediaType"],
                "annotations": {k: v for k, v in layer["annotations"].items()
                                if k.startswith("io.github.containers.zstd-chunked.")},
            })
    current["layers"] = layers
    (output / "manifest.json").write_text(json.dumps(current))
    return True


if __name__ == "__main__":
    try:
        prepared = prepare(Path(sys.argv[1]))
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as exc:
        print(f"Cannot prepare incremental image: {exc}", file=sys.stderr)
        sys.exit(1)
    sys.exit(0 if prepared else 1)
