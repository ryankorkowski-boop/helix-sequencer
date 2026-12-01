"""Regression contract for owner-selected three-tom drummer references.

This is logic evidence only; approval also requires a source-matched native
xLights XSQ/FSEQ render and visual comparison with Drive Truths videos.
"""
from audio.drum_classification import DrumEvent
from mapping.drum_mapper import (
    DrumMappingConfig,
    DRUMMER_V3_MODEL,
    map_events_to_drummer_v3_poses,
    schedule_drum_events,
)


def _hit(ms: int, kind: str, tom: str | None = None, velocity: float = 0.8):
    info = {"tom_class": tom, "tom_class_confidence": 0.95} if tom else {}
    return DrumEvent(ms / 1000, velocity, 0.95, info, ms, kind, "three_tom_truth_test")


def test_independent_toms_survive_one_simultaneous_full_kit_onset():
    events = [
        _hit(10000, "kick"),
        _hit(10000, "snare"),
        _hit(10000, "hihat"),
        _hit(10000, "tom", "high"),
        _hit(10000, "tom", "mid"),
        _hit(10000, "tom", "floor"),
    ]
    schedule = schedule_drum_events(
        events, DrumMappingConfig(intro_gate_enabled=False)
    )
    poses = map_events_to_drummer_v3_poses(schedule)
    assert len(schedule) == len(poses) == 6
    assert {int(p["timestamp_ms"]) for p in poses} == {10000}
    assert {p["component"] for p in poses} == {
        DRUMMER_V3_MODEL + suffix
        for suffix in ("_KICK", "_SNARE", "_HI_HAT",
                       "_TOM_HIGH", "_TOM_MID", "_TOM_FLOOR")
    }
    assert {p["tom_class"] for p in poses if p["drum_type"] == "tom"} == {
        "high", "mid", "floor"
    }
    assert all(p["intensity"] == 0.8 for p in poses)
    assert all("TOM_4" not in p["component"] for p in poses)


def test_distinct_toms_do_not_merge_or_dim_inside_repeat_window():
    schedule = schedule_drum_events(
        [_hit(2000, "tom", "high"), _hit(2030, "tom", "mid")],
        DrumMappingConfig(intro_gate_enabled=False),
    )
    assert [(p.timestamp_ms, p.velocity) for p in schedule] == [
        (2000, 0.8), (2030, 0.8)
    ]


def test_repeated_same_tom_remains_deduplicated():
    schedule = schedule_drum_events(
        [_hit(2000, "tom", "high", 0.52), _hit(2010, "tom", "high", 0.83)],
        DrumMappingConfig(intro_gate_enabled=False),
    )
    assert len(schedule) == 1
    assert schedule[0].velocity == 0.83


def test_staggered_noisy_burst_still_respects_existing_clutter_limit():
    events = [
        _hit(1000, "kick"),
        _hit(1005, "snare"),
        _hit(1010, "tom", "high"),
        _hit(1015, "tom", "mid"),
        _hit(1020, "tom", "floor"),
        _hit(1025, "hihat"),
    ]
    schedule = schedule_drum_events(
        events, DrumMappingConfig(intro_gate_enabled=False)
    )
    assert len(schedule) <= 4


def test_unclassified_toms_still_fail_closed():
    schedule = schedule_drum_events(
        [_hit(1000, "tom"), _hit(1010, "kick")],
        DrumMappingConfig(intro_gate_enabled=False),
    )
    assert [event.drum_type for event in schedule] == ["kick"]


def test_rapid_kick_doubles_keep_intensity():
    hits = schedule_drum_events([_hit(1000, "kick"), _hit(1050, "kick")])
    assert [(h.timestamp_ms, h.velocity) for h in hits] == [(1000, 0.8), (1050, 0.8)]


def test_ambiguous_bus_never_creates_physical_hits():
    assert schedule_drum_events([_hit(1000, "drum_bus")]) == []
    assert map_events_to_drummer_v3_poses([_hit(1000, "drum_bus")]) == []


def test_current_ride_and_crash_targets_remain_distinct():
    poses = map_events_to_drummer_v3_poses([
        _hit(1000, "cymbal"), _hit(1200, "ride"), _hit(1400, "cymbal")
    ])
    assert [p["component"] for p in poses] == [
        DRUMMER_V3_MODEL + "_CYMBAL_LEFT",
        DRUMMER_V3_MODEL + "_RIDE",
        DRUMMER_V3_MODEL + "_CYMBAL_RIGHT",
    ]


def test_owner_nine_alternates_snare_without_extra_hits():
    from mapping.drum_mapper import OWNER_NINE_COMPONENTS, SNARE_LEFT, SNARE_RIGHT
    events = [_hit(1000, "snare"), _hit(1100, "snare"), _hit(1200, "snare")]
    poses = map_events_to_drummer_v3_poses(events, kit="owner_nine")
    assert len(set(OWNER_NINE_COMPONENTS)) == 9
    assert [p["component"] for p in poses] == [SNARE_LEFT, SNARE_RIGHT, SNARE_LEFT]
    assert [p["timestamp_ms"] for p in poses] == [1000, 1100, 1200]


def test_owner_ten_alternates_kick_without_extra_hits():
    from mapping.drum_mapper import OWNER_TEN_COMPONENTS, KICK_LEFT, KICK_RIGHT
    events = [_hit(1000, "kick"), _hit(1050, "kick"), _hit(1100, "kick")]
    poses = map_events_to_drummer_v3_poses(schedule_drum_events(events), kit="owner_ten")
    assert len(set(OWNER_TEN_COMPONENTS)) == 10
    assert [p["component"] for p in poses] == [KICK_LEFT, KICK_RIGHT, KICK_LEFT]
    assert [p["timestamp_ms"] for p in poses] == [1000, 1050, 1100]
    assert all(p["intensity"] == 0.8 for p in poses)


def test_owner_kit_does_not_relabel_ride_and_legacy_is_unchanged():
    events = [_hit(1000, "ride"), _hit(1200, "snare")]
    assert map_events_to_drummer_v3_poses(events) == map_events_to_drummer_v3_poses(events, kit="legacy")
    poses = map_events_to_drummer_v3_poses(events, kit="owner_nine")
    assert [p["drum_type"] for p in poses] == ["snare"]


def test_kit_selection_requires_complete_artwork():
    from mapping.drum_mapper import select_drummer_kit, OWNER_NINE_COMPONENTS, OWNER_TEN_COMPONENTS, DRUMMER_COMPONENTS
    assert select_drummer_kit(OWNER_NINE_COMPONENTS) == "owner_nine"
    assert select_drummer_kit(OWNER_TEN_COMPONENTS) == "owner_ten"
    assert select_drummer_kit(OWNER_TEN_COMPONENTS[:-1]) == "legacy"
    assert select_drummer_kit(DRUMMER_COMPONENTS) == "legacy"


def test_simultaneous_toms_join_to_their_own_physical_targets():
    from mapping.drum_mapper import drum_event_identity, drum_pose_identity
    events = [_hit(1000, "tom", name) for name in ("high", "mid", "floor")]
    poses = map_events_to_drummer_v3_poses(schedule_drum_events(events))
    lookup = {drum_pose_identity(p): p for p in poses}
    assert len(lookup) == 3
    for event in events:
        key = drum_event_identity(event.timestamp_ms, event.drum_type,
                                  event.frequency_band_info, event.cluster_id)
        assert lookup[key]["tom_class"] == event.frequency_band_info["tom_class"]
