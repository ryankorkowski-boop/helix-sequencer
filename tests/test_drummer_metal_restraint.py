from audio.drum_classification import classify_drum_hit, competing_metal_snare_support


def _profile(**changes):
    return dict({"low_ratio": .04, "low_centroid_hz": 230, "mid_low_ratio": .17,
                 "mid_ratio": .38, "high_ratio": .41, "centroid_hz": 3400,
                 "spectral_spread01": .65, "transient_sharpness": .30,
                 "decay_profile": .40}, **changes)


def test_near_tie_supports_abstention_not_a_new_label():
    event = _profile()
    family, confidence = classify_drum_hit(event)
    assert family == "hihat"
    why = competing_metal_snare_support(family, confidence, event)
    assert why is not None
    assert why["metal_minus_snare"] <= why["minimum_metal_margin"]


def test_clear_high_hat_crash_and_kick_do_not_abstain():
    fixtures = [
        ("hihat", _profile(high_ratio=.76, mid_ratio=.12, decay_profile=.17)),
        ("cymbal", _profile(high_ratio=.69, mid_ratio=.12, decay_profile=.83)),
        ("kick", _profile(low_ratio=.55, low_centroid_hz=105)),
    ]
    for kind, profile in fixtures:
        detected, confidence = classify_drum_hit(profile)
        assert detected == kind
        assert competing_metal_snare_support(detected, confidence, profile) is None


def test_long_clear_crash_beats_weak_snare_alternative():
    profile = _profile(high_ratio=.47, mid_ratio=.22, decay_profile=.9)
    kind, confidence = classify_drum_hit(profile)
    assert kind == "cymbal"
    assert competing_metal_snare_support(kind, confidence, profile) is None


def test_unambiguous_native_snare_never_abstains_here():
    profile = _profile(high_ratio=.16)
    kind, confidence = classify_drum_hit(profile)
    assert kind == "snare"
    assert competing_metal_snare_support(kind, confidence, profile) is None
