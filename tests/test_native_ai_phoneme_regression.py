import pytest
from core.native_face_instructions import face_template
from core.singing_face_discovery import SingingFace

@pytest.mark.parametrize("cue,expected", [
    ("AI","AI"), ("mouth_AI","AI"), ("A","AI"), ("I","AI"),
    ("E","E"), ("O","O"), ("U","U"), ("MBP","MBP"),
    ("FV","FV"), ("L","L"), ("WQ","WQ"), ("ETC","etc"),
    ("REST","rest"), ("CLOSED","rest"),
])
def test_native_mouth_aliases(cue, expected):
    mappings = {"Mouth-" + key: str(i+1) for i,key in enumerate(
        ("AI","E","O","U","MBP","FV","L","WQ","ETC","REST"))}
    faces = [SingingFace("Lead","LeadFace","NodeRange",mappings,"fixture"),
             SingingFace("Harmony","HarmonyFace","NodeRange",mappings,"fixture")]
    result = face_template({"target_model":"Harmony","mouth_shape":cue},faces,None)
    assert result is not None
    assert "E_CHOICE_Faces_FaceDefinition=HarmonyFace," in result.settings
    assert f"E_CHOICE_Faces_Phoneme={expected}," in result.settings

def test_missing_native_mapping_does_not_borrow_other_singer():
    faces = [SingingFace("Lead","LeadFace","NodeRange",{"Mouth-AI":"1"},"fixture"),
             SingingFace("Harmony","HarmonyFace","NodeRange",{"Mouth-REST":"2"},"fixture")]
    assert face_template({"target_model":"Harmony","mouth_shape":"AI"},faces,None) is None
