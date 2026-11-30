#!/usr/bin/env python3
"""Extract only vocal stems from AlbumDB mixed-dry WAVs; retain timing/quality.

No account secrets. The dataset is CC BY 4.0; see https://doi.org/10.5281/zenodo.19683001
This does NOT train a model or assert that a file is a lead vocal without a label.
"""
import argparse
import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

ZENODO_ID = "19683001"
ZENODO_ZIP = "stems_mixed_dry.zip"
SOURCE_URL = f"https://zenodo.org/records/{ZENODO_ID}/files/{ZENODO_ZIP}?download=1"
MD5_FULL_ARCHIVE = "5857b6d38a69cad42131a96416e25bcc"
VOCAL_TOKEN = re.compile(r"(?i)(?:^|[^a-z0-9])(?:vox|vocal|vocals|voice|voices|singer|singers|choir|bgv|bvox|bvocals|backingvox|backingvocals|leadvox)(?=$|[^a-z0-9])")
BACKING = re.compile(r"(?i)(?:^|[^a-z0-9])(?:back|backing|bg|harmony|harmonies|harm|choir|bgv|bvox|bvocals)(?=$|[^a-z0-9])")
LEAD = re.compile(r"(?i)(?:^|[^a-z0-9])(?:lead|main|solo|primary)(?=$|[^a-z0-9])")
DOUBLE = re.compile(r"(?i)(?:^|[^a-z0-9])(?:double|doubled|doubling|dbl)(?=$|[^a-z0-9])")


def is_vocal(name):
    p = PurePosixPath(name.replace("\\", "/"))
    # Match the audio filename itself; folder names alone are not sufficient.
    return p.suffix.lower() in {".wav", ".flac", ".aif", ".aiff"} and bool(VOCAL_TOKEN.search(p.stem))


def label(name):
    stem = PurePosixPath(name).stem
    if BACKING.search(stem):
        return "backing"
    if DOUBLE.search(stem):
        return "doubled"
    if LEAD.search(stem):
        return "lead"
    return "vocal_unspecified"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def download_full(url, destination):
    print("Remote ZIP random-access unavailable; downloading complete source ZIP.", flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Helix-AlbumDB-Vocal-Research/1.0"})
    with urllib.request.urlopen(req, timeout=180) as response, open(destination, "wb") as out:
        shutil.copyfileobj(response, out, length=2 * 1024 * 1024)
    md5 = hashlib.md5()
    with open(destination, "rb") as fh:
        for buf in iter(lambda: fh.read(4 * 1024 * 1024), b""):
            md5.update(buf)
    if md5.hexdigest() != MD5_FULL_ARCHIVE:
        raise RuntimeError("Full source ZIP MD5 mismatch; refusing to publish potentially corrupted stems")


def safe_target(out, member):
    original = PurePosixPath(member.replace("\\", "/"))
    if original.is_absolute() or ".." in original.parts:
        raise ValueError("Unsafe ZIP member path: " + member)
    parts = [p for p in original.parts if p and p != "."]
    # Preserve source folder hierarchy to keep per-song grouping.
    target = out / "audio" / Path(*parts).with_suffix(".flac")
    if not target.resolve().is_relative_to((out / "audio").resolve()):
        raise ValueError("Path escapes output directory: " + member)
    return target


def convert_member(archive, info, out, ffmpeg):
    target = safe_target(out, info.filename)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise RuntimeError("Output name collision: " + str(target))
    with tempfile.TemporaryDirectory(prefix="helix-vocal-") as tmpdir:
        src = Path(tmpdir) / ("source" + PurePosixPath(info.filename).suffix.lower())
        with archive.open(info, "r") as inp, open(src, "wb") as dst:
            shutil.copyfileobj(inp, dst, 1024 * 1024)
        cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
               "-i", str(src), "-map", "0:a:0", "-c:a", "flac",
               "-compression_level", "8", str(target)]
        subprocess.run(cmd, check=True)
    if target.stat().st_size < 1024:
        raise RuntimeError("Unexpectedly short conversion: " + str(target))
    return target


def extract(archive, out, ffmpeg):
    entries = [i for i in archive.infolist() if not i.is_dir() and is_vocal(i.filename)]
    entries.sort(key=lambda x: x.filename.casefold())
    print(f"Selected {len(entries)} isolated vocal stems", flush=True)
    if not entries:
        raise RuntimeError("No individually labeled vocal stems found; archive structure may have changed.")
    results = []
    for index, info in enumerate(entries, 1):
        target = convert_member(archive, info, out, ffmpeg)
        record = {
            "source_member": info.filename,
            "output": target.relative_to(out).as_posix(),
            "source_bytes": info.file_size,
            "output_bytes": target.stat().st_size,
            "sha256": sha256(target),
            "vocal_role_from_filename": label(info.filename),
            "role_verified_by_listening": False,
            "license": "CC BY 4.0",
        }
        results.append(record)
        print(f"[{index}/{len(entries)}] {record['vocal_role_from_filename']}: {info.filename}", flush=True)
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="albumdb_vocal_output")
    parser.add_argument("--source", default=SOURCE_URL)
    parser.add_argument("--zip-file", help="Optional local source ZIP for offline verification")
    parser.add_argument("--ffmpeg", default="ffmpeg")
    args = parser.parse_args()
    out = Path(args.output).resolve()
    out.mkdir(parents=True, exist_ok=True)
    metadata = {
        "dataset": "AlbumDB: A multitrack dataset of a ten-song album with stereo and immersive 7.1.4 masters",
        "album": "Extraordinary",
        "artists_creators": ["Thomas McKenzie", "Eloi Moliner Juanpere", "Alec Wright"],
        "source": "https://doi.org/10.5281/zenodo.19683001",
        "source_zip": ZENODO_ZIP,
        "license": "https://creativecommons.org/licenses/by/4.0/",
        "source_method": None,
        "training_ready": False,
        "caveat": "Filename labels are preliminary and require listening/annotation for individual lead/harmony timing.",
    }
    try:
        if args.zip_file:
            with zipfile.ZipFile(args.zip_file) as archive:
                metadata["files"] = extract(archive, out, args.ffmpeg)
            metadata["source_method"] = "local"
        else:
            try:
                from remotezip import RemoteZip
                with RemoteZip(args.source, timeout=120) as archive:
                    metadata["files"] = extract(archive, out, args.ffmpeg)
                metadata["source_method"] = "HTTP-range"
            except Exception as err:
                print(f"Remote range extraction unsuccessful: {err!r}", flush=True)
                # Clean partial output before retrying a full archive.
                shutil.rmtree(out / "audio", ignore_errors=True)
                with tempfile.TemporaryDirectory(prefix="albumdb-zip-") as temp:
                    local = Path(temp) / ZENODO_ZIP
                    download_full(args.source, local)
                    with zipfile.ZipFile(local) as archive:
                        metadata["files"] = extract(archive, out, args.ffmpeg)
                metadata["source_method"] = "full-download-md5-verified"
        metadata["vocal_file_count"] = len(metadata["files"])
        metadata["role_counts"] = {role: sum(f["vocal_role_from_filename"] == role for f in metadata["files"])
                                   for role in ("lead", "backing", "doubled", "vocal_unspecified")}
    except Exception:
        shutil.rmtree(out / "audio", ignore_errors=True)
        raise
    (out / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    (out / "CREDITS_AND_LICENSE.txt").write_text(
        "AlbumDB / Extraordinary by Tom McKenzie; dataset creators: Thomas McKenzie, "
        "Eloi Moliner Juanpere, Alec Wright (2026).\n"
        "Source: https://doi.org/10.5281/zenodo.19683001\n"
        "License: https://creativecommons.org/licenses/by/4.0/\n"
        "Changes: Individual vocal stem selection and lossless WAV-to-FLAC compression for Helix diagnostics.\n"
        "Retain these credits when redistributing or publicly demonstrating these files.\n", encoding="utf-8")
    print(json.dumps({"vocal_files": metadata["vocal_file_count"], "roles": metadata["role_counts"],
                      "bytes": sum(f["output_bytes"] for f in metadata["files"])}, indent=2))


if __name__ == "__main__":
    main()
