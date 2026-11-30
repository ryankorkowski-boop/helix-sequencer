import pytest
from core.native_face_instructions import face_template
from core.singing_face_discovery import SingingFace

@pytest.mark.parametrize("mouth,expected", [
    ("A","AI"), ("E","AI"), ("O","AI"), ("U","AI"),
    ("WQ","AI"), ("L","AI"), ("ETC","AI"),
    ("MBP","rest"), ("FV","rest"), ("CLOSED","rest"),
])
def test_two_shape_face(mouth, expected):
    face = SingingFace("Tree","TwoShape","NodeRange",
                       {"Mouth-AI":"1-8","Mouth-REST":"9-12"},"synthetic")
    result = face_template({"target_model":"Tree","mouth_shape":mouth},[face],None)
    assert result is not None
    assert f"E_CHOICE_Faces_Phoneme={expected}," in result.settings

def test_silence_never_uses_open_shape():
    face = SingingFace("Tree","OpenOnly","NodeRange",{"Mouth-AI":"1-8"},"synthetic")
    assert face_template({"target_model":"Tree","mouth_shape":"REST"},[face],None) is None

def test_unknown_shape_not_guessed():
    face = SingingFace("Tree","TwoShape","NodeRange",
                       {"Mouth-AI":"1-8","Mouth-REST":"9-12"},"synthetic")
    assert face_template({"target_model":"Tree","mouth_shape":"UNKNOWN"},[face],None) is None
