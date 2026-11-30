import hashlib
import json

import pytest

from core.audio_section_timeline_adapter import timeline_from_audio_analysis


def _analysis(tmp_path, reason, confidence=0.9):
    # Byte fixture tests provenance only, not audio decoding or DSP.
    audio = tmp_path / 'source.bin'
    audio.write_bytes(b'provenance fixture')
    digest = hashlib.sha256(audio.read_bytes()).hexdigest()
    analysis = tmp_path / 'audio_analysis.json'
    analysis.write_text(json.dumps({
        'metadata': {'analysis_schema': 'helix.audio_analysis.v1',
                     'duration_ms': 3000, 'audio_sha256': digest},
        'section_events': [{'start_ms': 0, 'end_ms': 3000,
                            'section_type': 'intro', 'strength': 0.4,
                            'confidence': confidence, 'reason': reason}],
    }), encoding='utf-8')
    return analysis, audio, digest


@pytest.mark.parametrize('reason', ['', '  ', 'ENERGY_CURVE_FALLBACK', ' tail_fill ', 'TAIL_FILL', 'Duration_Fallback', 'energy_curve_fallback', 'tail_fill'])
def test_reject_unqualified_provenance(tmp_path, reason):
    analysis, audio, _ = _analysis(tmp_path, reason)
    with pytest.raises(ValueError, match='provenance|fallback'):
        timeline_from_audio_analysis(analysis, audio)


@pytest.mark.parametrize('reason', ['spectral_novelty', ' Spectral_Novelty '])
def test_preserve_qualified_timeline(tmp_path, reason):
    analysis, audio, digest = _analysis(tmp_path, reason)
    assert timeline_from_audio_analysis(analysis, audio) == {
        'source': 'audio_analysis', 'duration_seconds': 3,
        'audio_sha256': digest, 'sections': [{'label': 'intro',
        'start_seconds': 0, 'end_seconds': 3, 'energy': 0.4}],
    }


def test_preserve_confidence_gate(tmp_path):
    analysis, audio, _ = _analysis(tmp_path, 'spectral_novelty', 0.69)
    with pytest.raises(ValueError, match='low-confidence'):
        timeline_from_audio_analysis(analysis, audio)


def test_preserve_source_hash_gate(tmp_path):
    analysis, audio, _ = _analysis(tmp_path, 'spectral_novelty')
    audio.write_bytes(b'changed source')
    with pytest.raises(ValueError, match='SHA-256'):
        timeline_from_audio_analysis(analysis, audio)
