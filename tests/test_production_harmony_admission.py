import pytest

from core.native_face_instructions import production_face_rejection

TARGET = "HX_INFINITY_SNOW_HARMONY"
EXCLUSIVE = {TARGET, "HX_INFINITY_SNOW_LEAD"}
DISTINCT = "distinct_user_supplied_stem_identity_unverified"


def reason(source, *, separate=False, performer="female_singer", target=TARGET):
    return production_face_rejection(dict(target_model=target, performer=performer, source_reason=source),
                                     EXCLUSIVE, distinct_vocal_inputs=separate)


@pytest.mark.parametrize("source", ["vocal_stem_harmony_classifier", "chorus_harmony_lock", None])
def test_combined_or_unknown_background_does_not_cast_harmony(source):
    assert reason(source)
    # Separate files do not authorize an unrelated mixed-bus cue.
    assert reason(source, separate=True)


def test_real_separate_source_inputs_keep_preview_but_not_missing_metadata():
    assert reason(DISTINCT)
    assert reason(DISTINCT, separate=True) is None


def test_other_performers_and_nonexclusive_layouts_unchanged():
    assert reason(None, performer="lead_singer", target="HX_INFINITY_SNOW_LEAD") is None
    assert reason("vocal_stem_harmony_classifier", target="User-created generic face") is None
