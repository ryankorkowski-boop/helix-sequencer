"""Audit *native FSEQ mouth channels* against independent two-singer frame labels.

No singer identity is inferred here. A separate, verified xLights model/channel
mapping and independently labeled source timeline are mandatory inputs.
Channel addresses are zero-based expanded FSEQ indices (NOT xLights' 1-based
display channel numbers). Eyes, outlines and decorative nodes must be excluded.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path

from tools.quality.native import MAX_BYTES, read_frames
from tools.vocal_mouth_activity_audit import audit


def _channel_map(mapping):
    if set(mapping) != {"lead", "harmony"}:
        raise ValueError("Mouth map must contain only lead and harmony")
    values = {}
    for role in ("lead", "harmony"):
        channels = mapping[role]
        if (not isinstance(channels, list) or not channels
                or any(type(v) is not int or v < 0 for v in channels)
                or len(channels) != len(set(channels))):
            raise ValueError(f"Invalid {role} zero-based mouth channel list")
        values[role] = channels
    if set(values["lead"]) & set(values["harmony"]):
        raise ValueError("Lead and harmony mouth channels must be disjoint")
    return values


def observed_activity(fseq: Path, mouth_map):
    """Return render-derived boolean states, frame step and actual SHA256."""
    selectors = _channel_map(mouth_map)
    with fseq.open("rb") as stream:
        header = stream.read(20)
    if len(header) < 20 or header[:4] != b"PSEQ":
        raise ValueError("Invalid FSEQ header")
    packed, frames = struct.unpack_from("<II", header, 10)
    expanded_budget = packed * frames
    if header[7] == 2 and expanded_budget > MAX_BYTES:
        # Reuse the existing bounded-memory decoder for huge native shows.
        from tools.quality.native_stream import inspect_stream
        decoded = inspect_stream(fseq, selectors=selectors)
        observed = list(zip(
            (bool(v) for v in decoded["selected_channel_max"]["lead"]),
            (bool(v) for v in decoded["selected_channel_max"]["harmony"])))
        step = decoded["frame_ms"]
        digest = decoded["sha256"]
    else:
        payload, channels, frames, step = read_frames(fseq)
        if any(max(ids) >= channels for ids in selectors.values()):
            raise ValueError("Mouth channel lies beyond decoded FSEQ width")
        observed = []
        for i in range(frames):
            base = i * channels
            observed.append(tuple(any(payload[base + c] for c in selectors[k])
                                  for k in ("lead", "harmony")))
        with fseq.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return observed, step, digest


def audit_native(fseq: Path, manifest: dict):
    """Produce an evidence report; never silently manufacture references."""
    if manifest.get("schema") != "helix.native_mouth_audit_input.v1":
        raise ValueError("Unknown native audit manifest schema")
    if manifest.get("reference_basis") != "independently_annotated":
        raise ValueError("Independent singer annotation is required")
    if manifest.get("mouth_map_basis") != "verified_native_mouth_only":
        raise ValueError("Verified mouth-only channel mapping is required")
    if manifest.get("channel_index_base") != 0:
        raise ValueError("Expanded FSEQ mouth channels must be zero-based")
    observed, step, digest = observed_activity(fseq, manifest["mouth_channels"])
    if manifest.get("fseq_sha256") != digest:
        raise ValueError("Native FSEQ hash differs from expected artifact")
    if manifest.get("frame_ms") != step:
        raise ValueError("Reference frames are not aligned to native frame interval")
    metrics = audit(manifest["reference"], observed)
    return {
        "schema": "helix.native_mouth_audit.v1",
        "basis": "decoded_native_fseq_mouth_channels",
        "fseq_sha256": digest,
        "frame_ms": step,
        "reference_basis": manifest["reference_basis"],
        "mouth_map_basis": manifest["mouth_map_basis"],
        "annotation_verification": "external_annotation_claim_not_automatically_verified",
        "channel_map_verification": "external_mouth_only_claim_not_automatically_verified",
        "metrics": metrics,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fseq", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    result = json.dumps(audit_native(args.fseq, manifest), indent=2) + "\n"
    if args.output:
        args.output.write_text(result, encoding="utf-8")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
