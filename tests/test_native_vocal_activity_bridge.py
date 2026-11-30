import hashlib
import struct
import zlib

import pytest

from tools.native_vocal_activity_bridge import audit_native, observed_activity


STATES = ((False, False), (True, False), (False, True), (True, True))


def make_fseq(tmp_path, *, version=1):
    # Channel 1 is deliberately illuminated in every frame (eye/outline).
    rows = (
        bytes((0, 10, 0, 0)),
        bytes((200, 10, 0, 0)),
        bytes((0, 10, 100, 0)),
        bytes((200, 10, 100, 0)),
    )
    raw = b"".join(rows)
    if version == 1:
        header = bytearray(20)
        header[4:6] = (20).to_bytes(2, "little")
        payload = raw
    else:
        encoded = zlib.compress(raw)
        header = bytearray(40)
        header[4:6] = (40).to_bytes(2, "little")
        header[20] = 2
        header[21] = 1
        struct.pack_into("<II", header, 32, 0, len(encoded))
        payload = encoded
    header[:4] = b"PSEQ"
    header[7] = version
    struct.pack_into("<II", header, 10, 4, 4)
    header[18] = 50
    fseq = tmp_path / "native.fseq"
    fseq.write_bytes(bytes(header) + payload)
    return fseq


def manifest(path):
    return {
        "schema": "helix.native_mouth_audit_input.v1",
        "reference_basis": "independently_annotated",
        "mouth_map_basis": "verified_native_mouth_only",
        "channel_index_base": 0,
        "mouth_channels": {"lead": [0], "harmony": [2]},
        "fseq_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "frame_ms": 50,
        "reference": STATES,
    }


@pytest.mark.parametrize("version", (1, 2))
def test_decodes_actual_native_activity_excluding_eyes(tmp_path, version):
    path = make_fseq(tmp_path, version=version)
    report = audit_native(path, manifest(path))
    assert report["metrics"]["exact_frames"] == 4
    assert report["metrics"]["silence"]["errors"] == 0
    assert report["metrics"]["false_dual_frames"] == 0
    assert report["basis"] == "decoded_native_fseq_mouth_channels"


def test_native_sparse_v2_expanded_mouth_channels(tmp_path):
    # The packed two-channel file addresses sparse full-width channels 0 and 2.
    packed = b"".join(bytes((int(lead) * 200, int(harmony) * 100))
                      for lead, harmony in STATES)
    encoded = zlib.compress(packed)
    header = bytearray(52)
    header[:4] = b"PSEQ"
    header[4:6] = (52).to_bytes(2, "little")
    header[7] = 2
    struct.pack_into("<II", header, 10, 2, 4)
    header[18] = 50
    header[20] = 2
    header[21] = 1
    header[22] = 2
    struct.pack_into("<II", header, 32, 0, len(encoded))
    header[40:46] = bytes((0, 0, 0, 1, 0, 0))
    header[46:52] = bytes((2, 0, 0, 1, 0, 0))
    path = tmp_path / "sparse.fseq"
    path.write_bytes(bytes(header) + encoded)
    assert audit_native(path, manifest(path))["metrics"]["exact_frames"] == 4


def test_native_detects_falsely_mirrored_singer(tmp_path):
    path = make_fseq(tmp_path)
    raw = bytearray(path.read_bytes())
    raw[20 + 4 + 2] = 80  # harmony mouth incorrectly lit in lead-only frame
    path.write_bytes(raw)
    report = audit_native(path, manifest(path))
    assert report["metrics"]["false_dual_frames"] == 1
    assert report["metrics"]["lead_only"]["errors"] == 1


@pytest.mark.parametrize("field,value", (
    ("reference_basis", "estimated_from_helix"),
    ("mouth_map_basis", "guessed_offsets"),
    ("channel_index_base", 1),
    ("frame_ms", 25),
    ("fseq_sha256", "0" * 64),
))
def test_rejects_unproven_or_misaligned_evidence(tmp_path, field, value):
    path = make_fseq(tmp_path)
    entry = manifest(path)
    entry[field] = value
    with pytest.raises(ValueError):
        audit_native(path, entry)


@pytest.mark.parametrize("mapping", (
    {"lead": [0, 0], "harmony": [2]},
    {"lead": [0, 2], "harmony": [2]},
    {"lead": [0], "harmony": []},
    {"lead": [0], "harmony": [4]},
    {"lead": [-1], "harmony": [2]},
))
def test_rejects_invalid_channel_mapping(tmp_path, mapping):
    path = make_fseq(tmp_path)
    with pytest.raises(ValueError):
        observed_activity(path, mapping)


def test_reference_must_cover_every_frame(tmp_path):
    path = make_fseq(tmp_path)
    entry = manifest(path)
    entry["reference"] = STATES[:2]
    with pytest.raises(ValueError):
        audit_native(path, entry)
