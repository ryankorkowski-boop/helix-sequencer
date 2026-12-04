"""Layout qualification and note envelopes for the active Helix piano pass.

This module doesn't detect instruments or author a new show. It resolves
existing xLights rows to safe keys and consumes the existing note events.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import math
import re
from statistics import median
from typing import Callable, Iterable

from core.model_parser import Model, ParsedLayout, normalize_name
from core.physical_targets import PhysicalTargets

MIN_KEYS = 6
MAX_KEYS = 88
LABEL = "piano_lights_spatial_keys"
_ROLE_WORDS = re.compile(r"\b(?:drummer|drums?|snare|cymbal|hihat|mouth|singer|vocal|phoneme|guitar|bass guitar|strobe|dmx|flood|roofline)\b")
_FAMILY = re.compile(r"\b(candy cane|cane|mega tree|megatree|helix|spiral tree|mini tree|star|arch|matrix|key|keys|keyboard|piano|note|notes)\b")
_INDEX = re.compile(r"^(.*?)(\d+)$")
_BANK = re.compile(r"^(north|south|notnorth) (?:candy )?cane (\d+)$")


@dataclass(frozen=True)
class MelodyRoute:
    name: str
    keys: tuple[str, ...]
    mirror: tuple[str, ...] = ()   # Reversed physical bank, stored low to high.
    order: str = "authored"


@dataclass(frozen=True)
class KeyEffect:
    target: str
    route: str
    start_ms: int
    end_ms: int
    level_start: int
    level_end: int
    note: int
    phase: str


def authored_group(name: str) -> bool:
    norm = normalize_name(name)
    return norm == "hx melody keys" or norm.startswith("hx melody keys ")


def _custom_node_count(attrs: dict[str, str]) -> int | None:
    """A Custom grid's empty cells are geometry, not wired RGB channels."""
    strings = attrs.get("CustomStrings", "1")
    if strings != "1":
        return None
    compressed = attrs.get("CustomModelCompressed", "")
    if compressed.strip():
        entries = [part.split(",") for part in compressed.split(";") if part.strip()]
        if not entries or any(len(entry) not in {3, 4} or not entry[0].strip().isdecimal() for entry in entries):
            return None
        ids = {int(entry[0]) for entry in entries}
    else:
        entries = [part.strip() for part in re.split(r"[,;|]", attrs.get("CustomModel", "")) if part.strip()]
        if any(not entry.isdecimal() for entry in entries):
            return None
        ids = {int(entry) for entry in entries}
    ids.discard(0)
    # Unknown/gapped wiring is not silently compacted across another start channel.
    return len(ids) if ids and max(ids) == len(ids) else None


def _row_channels(layout: ParsedLayout, physical: PhysicalTargets, model: Model) -> set[int] | None:
    root = layout.models.get(model.parent_name or model.name)
    if root is None:
        return None
    # Relative addresses, controllers and heterogeneous strings are not guessed.
    attrs = root.raw_attrs
    raw = attrs.get("StartChannel", "").strip()
    if not raw.isdecimal() or int(raw) <= 0 or any(attrs.get(k, "0").lower() in {"1", "true"} for k in ("Advanced", "IndividualStartChannels")):
        return None
    color = root.string_type.lower().strip()
    if root.is_single_color():
        stride = 1
        # Multi-node dumb strings are one intensity channel per string.
        nodes = root.strings
    elif root.is_rgb_capable() and not any(k in color for k in ("rgbw", "wrgb", "rgbww", "smart t")):
        stride = 3
        nodes = _custom_node_count(attrs) if root.display_as.casefold() == "custom" else root.total_pixels
    else:
        return None
    if nodes is None or nodes < 1 or nodes > 100_000:
        return None
    mask = physical.node_mask(model.name)
    if mask is None or (model.is_submodel and mask < 0):
        return None
    if mask >= 0 and (mask >> nodes):
        return None
    index = range(nodes) if mask < 0 else (i for i in range(mask.bit_length()) if (mask >> i) & 1)
    start = int(raw)
    return {start + i * stride + j for i in index for j in range(stride)}


def _family(name: str, model: Model) -> str | None:
    norm = normalize_name(name)
    hit = _FAMILY.search(norm)
    if hit:
        family = hit.group(1)
        if family in {"cane", "candy cane"}:
            return "cane"
        if family in {"mega tree", "megatree"}:
            return "mega"
        if family in {"key", "keys", "note", "notes", "keyboard", "piano"}:
            return "keys"
        return family
    sem = normalize_name(model.type)
    return sem if sem in {"cane", "arch", "star", "matrix"} else None


def _coherent_order(models: list[Model]) -> tuple[tuple[str, ...], str] | None:
    indexes = [_INDEX.fullmatch(normalize_name(m.name)) for m in models]
    if all(indexes):
        ords = [int(match.group(2)) for match in indexes if match]
        if len(set(ords)) != len(ords):
            return None  # E.g. red/green/white outputs of one physical strand.
        rows = [m for _, m in sorted(zip(ords, models), key=lambda item: item[0])]
        order = "numbered"
    else:
        rows = models
        order = "group path"
    # Refuse coincident/default coordinates and disconnected left/right banks
    # when no meaningful authored geometry supports a single automatic lane.
    centers = [model.center() for model in rows]
    steps = [math.dist(a, b) for a, b in zip(centers, centers[1:])]
    if not steps or min(steps) < 0.01 or max(steps) > max(0.1, median(steps) * 4):
        return None
    # Auto-discovered groups must already follow a coherent walk, rather
    # than an XML inventory ordering that jumps past adjacent keys.
    for i, point in enumerate(centers[:-1]):
        nearest_remaining = min(math.dist(point, other) for other in centers[i + 1 :])
        if steps[i] > max(0.1, nearest_remaining * (2.65 if order == "numbered" else 1.9)):
            return None
    return tuple(model.name for model in rows), order


def discover_melody_routes(
    layout: ParsedLayout,
    physical: PhysicalTargets,
    available: Iterable[str],
    *,
    mode: str = "auto",
    allows: Callable[[str], bool] = lambda _name: True,
) -> list[MelodyRoute]:
    """Prefer explicitly authored and recognized Heritage banks, never guess wiring.

    An unmarked layout qualifies only when its actual named group or numbered
    family follows contiguous geometry and each key has a separate channel
    footprint. Explicit xLights group order can encode spiral/circular/3D
    paths for which sorting a single axis would be incorrect.
    """
    if mode == "off":
        return []
    available = set(available)
    channel_cache: dict[str, set[int] | None] = {}
    selected: list[MelodyRoute] = []
    occupied: set[int] = set()

    def accept(route: MelodyRoute) -> None:
        if not MIN_KEYS <= len(route.keys) <= MAX_KEYS or (route.mirror and len(route.mirror) != len(route.keys)):
            return
        claimed: set[int] = set()
        for name in (*route.keys, *route.mirror):
            model = layout.models.get(name)
            if (model is None or name not in available or not allows(name)
                    or _ROLE_WORDS.search(normalize_name(name))):
                return
            if heritage_layout and re.fullmatch(r"arch [1-4] sec(?:tion)? 5", normalize_name(name)):
                return
            if name not in channel_cache:
                channel_cache[name] = _row_channels(layout, physical, model)
            channels = channel_cache[name]
            if not channels or claimed.intersection(channels) or occupied.intersection(channels):
                return
            claimed.update(channels)
        if len(selected) < 4:
            selected.append(route)
            occupied.update(claimed)

    banks: dict[str, dict[int, str]] = defaultdict(dict)
    ambiguous_banks: set[str] = set()
    for name in sorted(available):
        match = _BANK.fullmatch(normalize_name(name))
        if not match:
            continue
        bank = "south" if match[1] == "notnorth" else match[1]
        ordinal = int(match[2])
        if ordinal in banks[bank]:
            ambiguous_banks.add(bank)
        banks[bank][ordinal] = name
    north, south = banks["north"], banks["south"]
    heritage_layout = len(north) == 16 and len(south) == 16 and max((m.start_channel or 0 for m in layout.models.values()), default=0) <= 256

    heritage_route = None
    # Partial mismatched banks are not silently shifted into wrong pitch pairs.
    if not ambiguous_banks and north and north.keys() == south.keys():
        numbers = sorted(north)
        if numbers == list(range(numbers[0], numbers[-1] + 1)):
            l = tuple(north[i] for i in numbers)
            r = tuple(south[i] for i in reversed(numbers))
            heritage_route = MelodyRoute("Heritage mirrored canes", l, r, "legacy mirror")
    if mode == "heritage":
        if heritage_route is not None:
            accept(heritage_route)
        return selected

    authored: list[MelodyRoute] = []
    candidates: list[MelodyRoute] = []
    for label, group in sorted(layout.groups.items()):
        norm = normalize_name(label)
        if not MIN_KEYS <= len(group.models) <= MAX_KEYS or re.search(r"\b(?:all|whole|every)\b", norm):
            continue
        names = [physical.resolve(name) for name in group.models]
        if any(name not in available or name not in layout.models for name in names):
            continue
        models = [layout.models[name] for name in names if name is not None]
        if heritage_layout and not authored_group(label):
            models = [m for m in models if not re.fullmatch(r"arch [1-4] sec(?:tion)? 5", normalize_name(m.name))]
        if authored_group(label):
            authored.append(MelodyRoute(label, tuple(m.name for m in models)))
            continue
        families = {_family(m.name, m) for m in models}
        if len(families) != 1 or None in families:
            continue
        # A real group of stars/canes/arches qualifies by geometry; broad generic
        # groups combining matrix surfaces do not become a literal keyboard.
        if families == {"matrix"} and not all(model.is_submodel for model in models):
            continue
        ordered = _coherent_order(models)
        if ordered is not None:
            candidates.append(MelodyRoute(label, ordered[0], order=ordered[1]))

    for route in authored:
        accept(route)
    if selected or mode == "authored":
        return selected
    if heritage_route is not None:
        accept(heritage_route)
        if selected and heritage_layout:
            return selected

    by_prefix: dict[str, list[Model]] = defaultdict(list)
    for name in sorted(available):
        model = layout.models.get(name)
        norm = normalize_name(name)
        match = _INDEX.fullmatch(norm)
        if heritage_layout and re.fullmatch(r"arch [1-4] sec(?:tion)? 5", norm):
            continue
        if (model and match and _family(name, model)
                and not _ROLE_WORDS.search(norm) and not normalize_name(match[1]).isdigit()):
            by_prefix[match[1].strip()].append(model)
    for prefix, models in sorted(by_prefix.items()):
        if MIN_KEYS <= len(models) <= MAX_KEYS:
            ordered = _coherent_order(models)
            if ordered is not None:
                candidates.append(MelodyRoute(prefix, ordered[0], order=ordered[1]))
    for route in sorted(candidates, key=lambda r: (-len(r.keys), r.name.casefold(), r.keys)):
        accept(route)
    return selected


def key_effects(
    note_events: Iterable,
    routes: list[MelodyRoute],
    *,
    song_length_ms: int,
    frame_ms: int,
    eligible: Callable[[object, int], bool] = lambda _event, _pitch: True,
    in_blackout: Callable[[int], bool] = lambda _ms: False,
    max_polyphony: int = 6,
    intensity: float = 1.0,
) -> list[KeyEffect]:
    """Generate native On key intents at the actual sequence frame clock.

    Stable pitch-to-prop indexing spans the whole passage, not a changing
    per-section scale. Chords have a common onset and don't broadcast an
    entire bank. When adjacent pitches share a finite key, the strongest
    instantaneous note wins. Independent routes go dark at quantized note-off.
    The original mirrored banks retain their legacy release envelope.
    """
    if not routes or song_length_ms <= 0 or frame_ms <= 0 or intensity <= 0:
        return []
    # The signed heritage mode retains its original MIDI 60–84 bank mapping.
    # Independent layout groups occupy contiguous low-to-high pitch registers.
    keys = [(route, i) for route in routes for i in range(len(route.keys))]
    paired_only = len(routes) == 1 and bool(routes[0].mirror)
    notes: list[tuple[int, int, int, float]] = []
    for event in note_events:
        st, en = int(event.start_ms), int(event.end_ms)
        if st < 0 or en <= st or st >= song_length_ms or in_blackout(st):
            continue
        pitches: dict[int, float] = {}
        for raw_pitch, raw_strength in event.notes:
            if not math.isfinite(raw_pitch) or not math.isfinite(raw_strength):
                continue
            pitch = round(raw_pitch)
            if 21 <= pitch <= 108 and raw_strength > 0 and eligible(event, pitch):
                pitches[pitch] = max(pitches.get(pitch, 0.0), min(1.0, float(raw_strength)))
        for pitch, strength in sorted(pitches.items(), key=lambda item: (-item[1], item[0]))[:max(1, max_polyphony)]:
            notes.append((st, en, pitch, strength))
    if not notes:
        return []
    low, high = (60, 84) if paired_only else (min(n[2] for n in notes), max(n[2] for n in notes))
    hits: dict[tuple[str, int], tuple[MelodyRoute, int, int, float]] = {}
    for st, en, pitch, strength in notes:
        fraction = 0.5 if high == low else min(1.0, max(0.0, (pitch - low) / (high - low)))
        route, idx = keys[round(fraction * (len(keys) - 1))]
        st_q = (st + frame_ms // 2) // frame_ms * frame_ms
        if st_q >= song_length_ms or in_blackout(st_q):
            continue
        en_q = max(st_q + frame_ms, (en + frame_ms // 2) // frame_ms * frame_ms)
        for target in (route.keys[idx], route.mirror[idx] if route.mirror else ""):
            if not target:
                continue
            best = hits.get((target, st_q))
            rank = (strength, en_q, -pitch)
            if best is None or rank > (best[3], best[1], -best[2]):
                hits[(target, st_q)] = (route, en_q, pitch, strength)

    by_target: dict[str, list] = defaultdict(list)
    for (target, st), (route, en, pitch, strength) in sorted(hits.items()):
        by_target[target].append((st, en, route, pitch, strength))
    result: list[KeyEffect] = []
    for target, hits_for_target in by_target.items():
        for i, (st, en, route, pitch, velocity) in enumerate(hits_for_target):
            next_st = hits_for_target[i + 1][0] if i + 1 < len(hits_for_target) else song_length_ms
            stop = min(next_st, song_length_ms)
            hold = min(en, stop)
            if hold <= st:
                continue
            # A genuine frame of separation if a prior sustain would mask
            # the next strike on this same independently controllable key.
            retrigger = i + 1 < len(hits_for_target) and hold == next_st and hold - st >= 2 * frame_ms
            if retrigger:
                hold -= frame_ms
            peak = max(1, min(96, round((33 + velocity * 56) * intensity)))
            sustain = max(1, round(peak * 0.76))
            result.append(KeyEffect(target, route.name, st, hold, peak, sustain, pitch, "hold"))
            if route.mirror and not retrigger:
                decay = min(stop, hold + max(frame_ms, (95 // frame_ms) * frame_ms))
                if decay - hold >= frame_ms:
                    result.append(KeyEffect(target, route.name, hold, decay, sustain, 0, pitch, "release"))
    return sorted(result, key=lambda e: (e.start_ms, e.target, e.end_ms, e.note))
