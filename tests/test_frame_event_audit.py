import pytest
from tools.frame_event_audit import score

def test_perfect():
    assert score([dict(expected=True,observed=True),dict(expected=False,observed=False)])["recall"] == 1

def test_blank_and_global_flash_fail():
    for observed in (True,False):
        m=score([dict(expected=True,observed=observed),dict(expected=False,observed=observed)])
        assert min(m["recall"],m["specificity"]) == 0

def test_missing_controls():
    with pytest.raises(ValueError):
        score([dict(expected=True,observed=True)])
