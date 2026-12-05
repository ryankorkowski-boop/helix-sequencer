import pytest
from tools.vocal_mouth_activity_audit import audit

REF = [(False,False),(True,False),(False,True),(True,True)]

def test_perfect():
    a = audit(REF, REF)
    assert a["exact_frames"] == 4
    assert a["all_states_covered"]
    assert a["lead"]["f1"] == a["harmony"]["f1"] == 1

def test_mirrored_bus():
    a = audit(REF, [(False,False),(True,True),(True,True),(True,True)])
    assert a["false_dual_frames"] == 2
    assert a["lead_only"]["accuracy"] == a["harmony_only"]["accuracy"] == 0

def test_silence_leak():
    assert audit(REF, [(True,False),*REF[1:]])["silence"]["errors"] == 1

def test_absent_state_not_perfect():
    a = audit(REF[:1],REF[:1])
    assert not a["all_states_covered"]
    assert a["overlap"]["accuracy"] is None

@pytest.mark.parametrize("r,o", [([],[]),(REF,REF[:1]), ([(1,0)],[(True,False)])])
def test_invalid(r,o):
    with pytest.raises(ValueError):
        audit(r,o)
