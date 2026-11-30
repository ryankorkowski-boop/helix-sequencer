import xml.etree.ElementTree as ET
import pytest
from tools.native_mouth_selectors import selectors, nodes

def layout(tmp_path, **overrides):
    root = ET.Element("models")
    model = ET.SubElement(root, "model", name="Singer", StartChannel="10", StringType="RGB Nodes")
    attrs = {"Name":"Test", "Type":"NodeRange", "Mouth-REST":"1-2", "Mouth-AI":"2-4", "Mouth-MBP":"1", "Eyes-Open":"4"}
    attrs.update(overrides)
    ET.SubElement(model,"faceInfo",attrs)
    path = tmp_path / "layout.xml"
    ET.ElementTree(root).write(path)
    return path

def test_excludes_rest_and_eyes(tmp_path):
    result = selectors(layout(tmp_path), "Singer", "Test")
    assert result["channels"] == [15,16,17]
    assert result["unobservable_shapes"] == ["MBP"]
    assert result["basis"] == "layout_derived_candidate_requires_native_verification"

@pytest.mark.parametrize("value", ["0","3-1","1,,2","1-1000001","abc"])
def test_invalid_ranges(value):
    with pytest.raises(ValueError):
        nodes(value)

def test_missing_rest(tmp_path):
    with pytest.raises(ValueError):
        selectors(layout(tmp_path, **{"Mouth-REST":""}),"Singer","Test")

def test_no_observable_shape(tmp_path):
    with pytest.raises(ValueError):
        selectors(layout(tmp_path, **{"Mouth-AI":"1-2"}),"Singer","Test")

def test_wrong_face_type(tmp_path):
    with pytest.raises(ValueError):
        selectors(layout(tmp_path, Type="Matrix"),"Singer","Test")
