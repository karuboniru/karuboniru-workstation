"""Run with python3 tests/test-incremental.py. Requires skopeo and zstd."""

import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def blob(directory, data, kind):
    digest = hashlib.sha256(data).hexdigest()
    (directory / digest).write_bytes(data)
    return {"digest": "sha256:" + digest, "size": len(data),
            "mediaType": "application/vnd.oci.image." + kind}


def image(work, names):
    directory = work / "image/blobs/sha256"
    directory.mkdir(parents=True, exist_ok=True)
    layers = []
    ids = []
    for name in names:
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode="w") as archive:
            archive.addfile(tarfile.TarInfo(name))
        data = stream.getvalue()
        ids.append("sha256:" + hashlib.sha256(data).hexdigest())
        layer = blob(directory, gzip.compress(data, mtime=0), "layer.v1.tar+gzip")
        layer["annotations"] = {"ostree.components": name}
        layers.append(layer)
    config = {"architecture": "amd64", "os": "linux", "config": {"Labels": {"rpmostree.inputhash": "abc"}},
              "rootfs": {"type": "layers", "diff_ids": ids}}
    manifest = {"schemaVersion": 2, "layers": layers,
                "config": blob(directory, json.dumps(config).encode(), "config.v1+json")}
    (work / "manifest").write_text(json.dumps(manifest))
    index = {"schemaVersion": 2, "manifests": [
        blob(directory, json.dumps(manifest).encode(), "manifest.v1+json")]}
    (work / "image/index.json").write_text(json.dumps(index))
    (work / "image/oci-layout").write_text('{"imageLayoutVersion":"1.0.0"}')
    return config


class Compression(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        config = image(self.work, ["a", "b"])
        (self.work / "config").write_text(json.dumps(config))
        subprocess.run(["skopeo", "copy", "--quiet", "--format", "oci", "--dest-compress",
                        "--dest-compress-format=zstd:chunked", "--dest-force-compress-format",
                        f"oci:{self.work}/image", f"dir:{self.work}/old"], check=True)
        self.old = json.loads((self.work / "old/manifest.json").read_bytes())
        for layer in self.old["layers"]:
            layer["annotations"]["ostree.components"] = "obsolete"
        (self.work / "previous").write_text(json.dumps(self.old))

    def run_helper(self):
        return subprocess.run([sys.executable, ROOT / "scripts/incremental-compress.py", self.work])

    def test_reorder_and_change(self):
        config = image(self.work, ["b", "c", "a"])
        self.run_helper().check_returncode()
        output = self.work / "sparse"
        result = json.loads((output / "manifest.json").read_bytes())
        self.assertEqual(result["config"], json.loads((self.work / "manifest").read_bytes())["config"])
        for i, layer in enumerate(result["layers"]):
            name = layer["digest"].split(":")[1]
            if i != 1:
                self.assertEqual(layer["digest"], self.old["layers"][int(i == 0)]["digest"])
                self.assertNotIn("ostree.components", layer["annotations"])
                self.assertFalse((output / name).exists())
                (output / name).hardlink_to(self.work / "old" / name)
            raw = subprocess.check_output(["zstd", "-qdc", output / name])
            self.assertEqual("sha256:" + hashlib.sha256(raw).hexdigest(), config["rootfs"]["diff_ids"][i])

    def test_all_reused(self):
        self.run_helper().check_returncode()
        self.assertEqual(len(list((self.work / "sparse").iterdir())), 2)

    def test_misaligned_config(self):
        (self.work / "config").write_text('{"rootfs":{"type":"layers","diff_ids":[]}}')
        self.assertNotEqual(self.run_helper().returncode, 0)
        self.assertFalse((self.work / "sparse").exists())

    def test_no_match(self):
        image(self.work, ["c"])
        self.assertNotEqual(self.run_helper().returncode, 0)
        self.assertFalse((self.work / "sparse").exists())


if __name__ == "__main__":
    unittest.main()
