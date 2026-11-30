"""Verify this fixture, or extract it from the two original AlbumDB v1.0 ZIPs."""
import argparse
import hashlib
import json
import shutil
import tempfile
import wave
import zipfile
from contextlib import ExitStack
from pathlib import Path


MANIFEST = Path(__file__).with_name("manifest.json")


def check_file(path, entry):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != entry["sha256"]:
        raise ValueError(f"SHA-256 mismatch for {entry['path']}")
    with wave.open(str(path)) as audio:
        actual = (audio.getframerate(), audio.getnframes(), audio.getnchannels(),
                  audio.getsampwidth(), audio.getcomptype())
    expected = (entry["sample_rate"], entry["frames"], entry["channels"], 2, "NONE")
    if actual != expected:
        raise ValueError(f"Unexpected PCM format or duration for {entry['path']}")


def extract(entries, archives, destination):
    if destination.exists():
        raise ValueError(f"Use a new output directory for extraction: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp, ExitStack() as stack:
        opened = {name: stack.enter_context(zipfile.ZipFile(archives / name))
                  for name in sorted({entry["archive"] for entry in entries})}
        staging = Path(tmp) / "fixture"
        for entry in entries:
            path = staging / entry["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            with opened[entry["archive"]].open(entry["member"]) as src, path.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            check_file(path, entry)
        staging.rename(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="fixture root containing blind/ and reference/")
    parser.add_argument("--archives", type=Path, help="extract from original ZIPs to a new directory")
    args = parser.parse_args()
    entries = json.loads(MANIFEST.read_text(encoding="utf-8"))["files"]
    if args.archives:
        extract(entries, args.archives, args.directory)
    else:
        for entry in entries:
            check_file(args.directory / entry["path"], entry)
    print(f"Verified {len(entries)} original WAVs (SHA-256, PCM format and frame count).")


if __name__ == "__main__":
    main()
