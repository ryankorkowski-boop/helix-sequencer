"""Build non-destructive vocal targets from discovered xLights Faces definitions."""
from __future__ import annotations

from dataclasses import dataclass
import re

from core.singing_face_discovery import SingingFace

# Canonical xLights mouth groups. Never infer node ranges from model names.
PHONEME_ALIASES = {
    "A": ("AI", "A"),
    "E": ("E", "AI"),
    "I": ("AI", "I"),
    "O": ("O",),
    "U": ("U", "O"),
    "MBP": ("MBP",),
    "FV": ("FV",),
    "L": ("L",),
    "WQ": ("WQ", "U"),
    "ETC": ("ETC",),
    "REST": ("REST", "OFF"),
}


@dataclass(frozen=True)
class VocalTarget:
    model: str
    face_definition: str
    phoneme_keys: dict[str, str]
    unresolved: tuple[str, ...]


def _mouth_key(key: str) -> str | None:
    normalized = key.upper().replace("_", "-").replace(" ", "")
    if normalized.startswith("MOUTH-"):
        return normalized[6:]
    return None


_FULL_MOUTHS = {"AI", "E", "ETC", "FV", "L", "MBP", "O", "REST", "U", "WQ"}
_REGISTERED_MOUTHS = frozenset(alias for aliases in PHONEME_ALIASES.values() for alias in aliases)
_RANGE_LIST = re.compile(r"\s*[1-9]\d{0,9}(?:\s*-\s*[1-9]\d{0,9})?(?:\s*,\s*[1-9]\d{0,9}(?:\s*-\s*[1-9]\d{0,9})?)*\s*")


def authored_mouths(face: SingingFace) -> dict[str, str]:
    """Use authored names/ranges or picture slots, never a guessed channel count."""
    result: dict[str, str] = {}
    matrix = face.type.casefold() == "matrix"
    for key, value in face.mappings.items():
        suffix = _mouth_key(key) or ""
        if not value.strip():
            continue
        if matrix:
            match = re.fullmatch(r"([A-Z]+)-EYES(?:OPEN|CLOSED)", suffix)
        else:
            match = re.fullmatch(r"([A-Z]+)2?", suffix)
            if face.type.casefold() == "noderange" and not _RANGE_LIST.fullmatch(value):
                continue
        if match and match[1] in _REGISTERED_MOUTHS:
            result.setdefault(match[1], key)
    return result


def authored_eyes(face: SingingFace, phoneme: str | None = None) -> set[str]:
    """Return eye states the chosen face (and matrix mouth image) can actually draw."""
    result = set()
    matrix = face.type.casefold() == "matrix"
    for key, value in face.mappings.items():
        if not value.strip():
            continue
        if not matrix and face.type.casefold() == "noderange" and not _RANGE_LIST.fullmatch(value):
            continue
        key = key.upper().replace("_", "-").replace(" ", "")
        if matrix:
            match = re.fullmatch(r"MOUTH-([A-Z]+)-EYES(OPEN|CLOSED)", key)
            if match and match[1] in _REGISTERED_MOUTHS and (phoneme is None or match[1] == phoneme.upper()):
                result.add(match[2].title())
        else:
            match = re.fullmatch(r"EYES-(OPEN|CLOSED)[23]?", key)
            if match:
                result.add(match[1].title())
    return result


def _mouth_address_count(face: SingingFace) -> int | None:
    """Count model-local declarations; do not infer controller channels."""
    kind = face.type.casefold()
    values = []
    for key, value in face.mappings.items():
        mouth = re.fullmatch(r"([A-Z]+)2?", _mouth_key(key) or "")
        if mouth and mouth[1] in _REGISTERED_MOUTHS and value.strip():
            values.append(value)
    if kind in {"singlenode", "coro"}:
        return len({part.strip() for value in values for part in value.split(",") if part.strip()})
    if kind != "noderange":
        return None
    spans = []
    for value in values:
        if _RANGE_LIST.fullmatch(value):
            for token in value.split(","):
                start, _, end = token.partition("-")
                a, b = sorted((int(start), int(end or start)))
                spans.append((a, b))
    count = end = 0
    for a, b in sorted(spans):
        if b > end:
            count += b - max(a, end + 1) + 1
            end = b
    return count


def face_capability(face: SingingFace) -> dict[str, object]:
    mouths = authored_mouths(face)
    states = sorted({"REST" if key == "OFF" else key for key in mouths})
    if not states:
        mode = "unmapped"
    elif face.type.casefold() == "matrix":
        mode = "matrix_images"
    elif "REST" in states and len(states) == 2 and "MBP" not in states:
        mode = "open_closed"
    elif _FULL_MOUTHS.issubset(states):
        mode = "full_phonemes"
    else:
        mode = "sparse_phonemes"
    return {"mode": mode, "mouth_shapes": states, "mouth_shape_count": len(states),
            "mapped_mouth_addresses": _mouth_address_count(face), "eye_states": sorted(authored_eyes(face))}


def route_singing_faces(faces: list[SingingFace]) -> list[VocalTarget]:
    """Resolve phoneme-to-existing-face-attribute routing, without editing XML.

    Return unresolved phonemes explicitly so the sequence exporter can choose a
    supported fallback instead of silently outputting incorrect channel data.
    """
    targets = []
    for face in faces:
        mouth_attrs = authored_mouths(face)
        if not mouth_attrs:
            continue
        resolved = {}
        missing = []
        for phoneme, aliases in PHONEME_ALIASES.items():
            match = next((mouth_attrs[alias] for alias in aliases if alias in mouth_attrs), None)
            if match:
                resolved[phoneme] = match
            else:
                missing.append(phoneme)
        targets.append(VocalTarget(face.model, face.name, resolved, tuple(missing)))
    return targets
