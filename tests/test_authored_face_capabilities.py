import xml.etree.ElementTree as ET

from core.native_face_instructions import face_template
from core.singing_face_discovery import SingingFace, singing_face_summary
from core.singing_face_routing import face_capability
from core.snowman_band import preferred_face_routing


def template(face, shape, **kw):
    return face_template(dict(target_model=face.model, mouth_shape=shape, **kw), [face], None)


def test_named_channel_open_closed_and_eye_states():
    face = SingingFace("Arch 17", "Two channels", "SingleNode",
                       {"Mouth-AI": "Node 1", "Mouth-rest": "Node 2",
                        "Eyes-Open": "Node 3", "Eyes-Closed": "Node 4"}, "fixture")
    assert face_capability(face) == {"mode": "open_closed", "mouth_shapes": ["AI", "REST"],
                                     "mouth_shape_count": 2, "mapped_mouth_addresses": 2,
                                     "eye_states": ["Closed", "Open"]}
    assert "Faces_Phoneme=AI," in template(face, "O").settings
    assert "Faces_Phoneme=rest," in template(face, "MBP").settings
    assert "Faces_Eyes=Auto," in template(face, "REST", eyes="auto").settings
    assert "Faces_Eyes=Open," in template(face, "A").settings
    assert "Faces_Eyes=Closed," in template(face, "A", eyes="closed").settings
    assert "Faces_Eyes=(off)," in template(face, "A", eyes="off").settings
    assert face_template({"target_model": face.model, "mouth_shape": "A"}, [face], None,
                         channel_only=True) is not None


def test_full_shapes_and_second_eye_range_do_not_fall_back():
    keys = ("AI", "E", "etc", "FV", "L", "MBP", "O", "rest", "U", "WQ")
    mapping = {f"Mouth-{p}": str(10 + i * 2) for i, p in enumerate(keys)}
    mapping.update({"Mouth-AI-Color": "#FFFFFF", "Eyes-Open2": "32-34",
                    "Eyes-Closed3": "35-37", "Eyes-Closed3-Color": "#FFFFFF"})
    face = SingingFace("Plain", "Owner ranges", "NodeRange", mapping, "fixture")
    assert face_capability(face)["mode"] == "full_phonemes"
    assert face_capability(face)["mapped_mouth_addresses"] == 10
    inputs = ("A", "E", "ETC", "FV", "L", "MBP", "O", "REST", "U", "WQ")
    for value, expected in zip(inputs, keys):
        assert f"Faces_Phoneme={expected}," in template(face, value).settings
    assert "Faces_Eyes=Auto," in template(face, "REST", eyes="auto").settings
    assert face_template({"target_model": face.model, "mouth_shape": "A"}, [face], None,
                         channel_only=True) is None


def test_picture_slots_are_per_mouth_and_no_missing_eye_is_invented():
    face = SingingFace("Panel", "Owner art", "Matrix", {"Mouth-AI-EyesOpen": "art/a.png",
                       "Mouth-rest-EyesOpen": "art/rest.png", "Mouth-rest-EyesClosed": "art/blink.png"},
                       "fixture")
    assert face_capability(face)["mode"] == "matrix_images"
    assert face_capability(face)["mapped_mouth_addresses"] is None
    assert "Faces_Eyes=Open," in template(face, "A").settings
    assert "Faces_Eyes=Auto," in template(face, "REST", eyes="auto").settings
    assert "Faces_Eyes=Closed," in template(face, "REST", eyes="closed").settings


def test_metadata_and_counts_alone_never_claim_a_singer(tmp_path):
    root = ET.Element("xrgb")
    for model, mappings in (("No singer", {"Eyes-Open": "1", "Mouth-AI-Color": "#ffffff"}),
                            ("Bad range", {"Mouth-AI": "???", "Eyes-Open": "1"}),
                            ("Window", {"Mouth-AI2": "5-8", "Eyes-Open2": "9"})):
        element = ET.SubElement(root, "model", {"name": model, "parm2": "100"})
        ET.SubElement(element, "faceInfo", {"Name": "Owner", "Type": "NodeRange", **mappings})
    path = tmp_path / "native.xml"
    ET.ElementTree(root).write(path)
    result = singing_face_summary(path)
    assert result["singing_models"] == ["Window"]
    assert result["faces"][0]["mouth_shapes"] == ["AI"]
    routing = preferred_face_routing(["Window", "Singing face ornament"], authored_face_models=["Window"])
    assert routing["preferred_lead"] == "Window"
    assert routing["preferred_harmony"] == ""
    assert routing["lead_cycle"][0] == "Window"


def test_conductor_routes_unnamed_authored_model_and_preserves_the_native_cue(tmp_path):
    from types import SimpleNamespace as S
    from core.singing_face_discovery import detect_singing_faces
    from core.snowman_band import build_snowman_band_plan

    layout = tmp_path / 'layout.xml'
    layout.write_text(
        '<xrgb><model name="Porch 3"><faceInfo Name="Channel face" Type="SingleNode" '
        'Mouth-AI="Node 1" Mouth-rest="Node 2" Eyes-Open="Node 3"/></model>'
        '<model name="Singing face ornament"/></xrgb>')
    model = S(path=layout, models={'Porch 3': object(), 'Singing face ornament': object()})
    plan = build_snowman_band_plan(
        parsed_layout=model,
        parts=[S(label='VERSE', start_ms=0, end_ms=2500, energy=0.4)],
        lyric_events=[S(start_ms=250, end_ms=800, text='shine', confidence=0.9)],
        note_events=[], beat_ms=[0, 500, 1000, 1500, 2000],
        kicks=[], snares=[], hats=[], bass_peaks=[], vocal_peaks=[400],
        build_lifts=[], releases=[])
    rows = plan['xlights_translation']['sequence_effect_instructions']
    lead = [row for row in rows if row['performer'] == 'lead_singer']
    assert lead and all(row['target_model'] == 'Porch 3' for row in lead)
    assert not any(row['target_model'] == 'Singing face ornament' for row in rows)
    assert any(face_template(row, detect_singing_faces(layout), None,
                             channel_only=True) is not None for row in lead)


def test_planned_authored_model_and_its_group_are_protected():
    from types import SimpleNamespace as S
    from core.native_face_instructions import exclusive_face_targets
    layout = S(models={'Room 3': S(), 'Window': S()},
               groups={'Stage': S(models=['Room 3', 'Window'])})
    assert exclusive_face_targets(layout, authored_models={'Room 3'}) == {'Room 3', 'Stage'}


def test_multiple_mapped_faces_require_an_unambiguous_lead(tmp_path):
    from types import SimpleNamespace as S
    from core.model_parser import parse_layout
    from core.snowman_band import build_snowman_band_plan

    layout_file = tmp_path / "xlights_rgbeffects.xml"

    def build(lead_markers=(), *, porch_only=False):
        root = ET.Element("xrgb")
        models = ET.SubElement(root, "models")
        for i, name in enumerate(("Porch 3", "Window 4", "Unmapped")):
            if porch_only and name == "Window 4":
                continue
            attrs = {"name": name, "DisplayAs": "Custom", "StartChannel": str(1 + 3*i),
                     "StringType": "Single Color White", "parm1": "2", "parm2": "1", "CustomModel": "1,2"}
            if name in lead_markers:
                attrs["HelixVocalRole"] = "lead"
            node = ET.SubElement(models, "model", attrs)
            if name != "Unmapped":
                ET.SubElement(node, "faceInfo", {"Type": "SingleNode", "Name": "Two positions",
                  "Mouth-AI":"Open", "Mouth-rest":"Closed"})
        ET.ElementTree(root).write(layout_file)
        plan = build_snowman_band_plan(
            parsed_layout=parse_layout(layout_file),
            parts=[S(label="VERSE", start_ms=0, end_ms=2500, energy=.4)],
            lyric_events=[S(start_ms=250, end_ms=850, text="shine", confidence=.9)],
            note_events=[], beat_ms=[0, 500, 1000, 1500, 2000], kicks=[], snares=[], hats=[],
            bass_peaks=[], vocal_peaks=[400], build_lifts=[], releases=[],
        )
        routing = plan["face_routing"]
        rows = plan["xlights_translation"]["sequence_effect_instructions"]
        assert all(row["performer"] == "lead_singer" for row in rows)
        return routing, {row["target_model"] for row in rows}

    routing, targets = build(porch_only=True)
    assert routing["lead_selection"] == "unique_mapped" and targets == {"Porch 3"}

    routing, targets = build()
    assert routing["lead_selection"] == "ambiguous" and not targets
    assert routing["mapped_lead_candidates"] == ["Porch 3", "Window 4"]
    assert "HelixVocalRole=lead" in routing["lead_warning"]

    routing, targets = build(("Window 4",))
    assert routing["lead_selection"] == "declared" and targets == {"Window 4"}
    assert routing["lead_cycle"] == ["Window 4"]

    for bad in (("Unmapped",), ("Porch 3", "Window 4")):
        routing, targets = build(bad)
        assert routing["lead_selection"] == "invalid_declaration" and not targets
