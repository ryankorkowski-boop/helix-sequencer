"""Tests for the opt-in spatial audio visualizer (HELIX_SPATIAL_VIZ)."""
from __future__ import annotations

import math
import sys
import xml.etree.ElementTree as ET

import numpy as np
import pytest

from audio import mel_features as mf
from helix_spatial import audio_mapping as am
from helix_viz import composition as comp
from helix_viz import value_curves as vc
from helix_viz.config import SpatialVizConfig, spatial_viz_enabled
from helix_viz.targets import VizTarget, classify_kind, place_targets
from helix_viz.xsq_apply import apply_effects, ensure_viz_layers, palette_text

SR = 22050


def _clicks(seconds: float = 6.0, every: float = 0.5, sr: int = SR) -> tuple[np.ndarray, list[float]]:
    rng = np.random.RandomState(1)
    y = 0.05 * np.sin(2 * np.pi * 110.0 * np.arange(int(seconds * sr)) / sr)
    times = list(np.arange(every, seconds - 0.1, every))
    for t in times:
        i = int(t * sr)
        y[i:i + 220] += rng.randn(220)
    return y, times


# --- mel filterbank -------------------------------------------------------

def test_mel_scale_round_trip():
    f = np.array([20.0, 440.0, 1000.0, 8000.0])
    assert np.allclose(mf.mel_to_hz(mf.hz_to_mel(f)), f)


def test_mel_band_edges_are_monotonic_and_sized():
    edges = mf.mel_band_edges(12, 20.0, 11000.0)
    assert len(edges) == 14
    assert np.all(np.diff(edges) > 0)
    assert edges[0] == pytest.approx(20.0) and edges[-1] == pytest.approx(11000.0)


def test_named_edges_put_peaks_at_range_centres():
    edges = mf.named_band_edges()
    assert len(edges) == len(mf.DEFAULT_BAND_NAMES) + 2
    assert edges[4] == pytest.approx(1000.0)  # mid band: sqrt(500*2000)


def test_filterbank_rows_normalized_and_overlapping():
    freqs = np.fft.rfftfreq(4096, 1.0 / SR)
    bank = mf.triangular_filterbank(freqs, mf.named_band_edges(fmax_hz=SR / 2 - 1))
    assert bank.shape == (6, len(freqs))
    assert np.allclose(bank.sum(axis=1), 1.0)
    # neighbouring triangles overlap
    assert np.any((bank[2] > 0) & (bank[3] > 0))


@pytest.mark.parametrize("freq,band", [(40.0, "sub_bass"), (120.0, "bass"), (1000.0, "mid"), (6000.0, "treble")])
def test_sine_lands_in_expected_band(freq, band):
    t = np.arange(SR * 2) / SR
    feats = mf.compute_mel_features(np.sin(2 * np.pi * freq * t), SR, mf.MelFeatureConfig(chroma=False))
    power = 10 ** (feats.bands_db / 10.0)
    assert feats.band_names[int(np.argmax(power.mean(axis=1)))] == band


def test_n_band_option_uses_mel_spacing():
    y, _ = _clicks(2.0)
    feats = mf.compute_mel_features(y, SR, mf.MelFeatureConfig(n_bands=16, chroma=False))
    assert feats.bands_smooth.shape[0] == 16
    assert feats.band_names[0] == "band_00"


# --- smoothing -------------------------------------------------------------

def test_ema_attack_faster_than_release():
    step = np.r_[np.zeros(5), np.ones(20), np.zeros(20)]
    out = mf.ema_attack_release(step, attack_alpha=0.8, release_alpha=0.1)
    assert out[6] > 0.9          # rises quickly
    assert out[27] > 0.7         # falls slowly
    assert np.all((out >= 0) & (out <= 1))


def test_ema_alpha_one_is_identity_and_axis_works():
    x = np.random.RandomState(0).rand(3, 50)
    assert np.allclose(mf.ema_attack_release(x, 1.0, 1.0, axis=1), x)
    assert mf.alpha_from_time_constant(0, 25) == 1.0
    assert 0 < mf.alpha_from_time_constant(100, 25) < 1


def test_gaussian_smooth_keeps_constant_and_reduces_noise():
    const = np.full(40, 0.4)
    assert np.allclose(mf.gaussian_smooth(const, 2.0), const)
    noise = np.random.RandomState(3).rand(200)
    assert mf.gaussian_smooth(noise, 3.0).std() < noise.std() * 0.6
    assert np.array_equal(mf.gaussian_smooth(noise, 0.0), noise)


# --- onsets ---------------------------------------------------------------

def test_spectral_flux_only_counts_increases():
    x = np.array([[0.0, 1.0, 0.0, 2.0]])
    assert np.allclose(mf.spectral_flux(x), [0.0, 1.0, 0.0, 2.0])


def test_peak_picking_respects_threshold_and_gap():
    nov = np.zeros(100)
    nov[[10, 12, 50, 90]] = [1.0, 0.9, 0.8, 0.05]
    th = mf.adaptive_threshold(nov, window=5, k=1.0, delta=0.1)
    peaks = mf.pick_peaks(nov, th, min_gap_frames=5)
    assert list(peaks) == [10, 50]


def test_onsets_match_clicks_and_are_deterministic():
    y, times = _clicks()
    a = mf.compute_mel_features(y, SR)
    b = mf.compute_mel_features(y, SR)
    assert np.array_equal(a.onset_frames, b.onset_frames)
    assert np.array_equal(a.bands_smooth, b.bands_smooth)
    found = a.onset_times_s
    for t in times:
        assert np.min(np.abs(found - t)) < 0.035, t
    assert len(found) <= len(times) + 2


def test_cache_round_trip_is_exact(tmp_path):
    y, _ = _clicks(3.0)
    audio = tmp_path / "clip.wav"
    audio.write_bytes(b"not really audio, only hashed")
    fresh = mf.load_or_compute(audio, cache_dir=tmp_path / "cache", y=y, sr=SR)
    cached = mf.load_or_compute(audio, cache_dir=tmp_path / "cache", y=None, sr=None)
    assert list((tmp_path / "cache").glob("*.npz"))
    for name in ("bands_smooth", "flux", "onset_frames", "beat_times_s", "chroma"):
        assert np.array_equal(getattr(fresh, name), getattr(cached, name))
    assert fresh.sections == cached.sections


def test_sections_label_quiet_and_loud_parts():
    fps = 10.0
    loud = np.r_[np.full(80, 0.1), np.linspace(0.3, 0.8, 80), np.full(160, 0.95), np.full(80, 0.4)]
    dens = np.r_[np.zeros(80), np.full(80, 0.5), np.ones(160), np.full(80, 0.3)]
    secs = mf.label_energy_sections(loud, dens, fps, block_s=4.0)
    assert secs[0].label == "break"
    assert any(s.label == "chorus" and s.start_s >= 15.0 for s in secs)
    assert secs[-1].end_s == pytest.approx(len(loud) / fps)
    assert mf.section_at(secs, 25.0) in {"chorus", "build"}


# --- spatial primitives ----------------------------------------------------

def test_coords_normalize_height_and_distance():
    c = am.coords_from_points([[0, 0, 0], [0, 10, 0], [4, 5, 0]])
    assert list(c.height01) == [0.0, 1.0, 0.5]
    assert c.distance01.max() == pytest.approx(1.0)
    assert np.all((c.angle >= 0) & (c.angle < 2 * math.pi))


def test_height_mapped_spectrum_lows_at_base_highs_at_tips():
    h = np.linspace(0, 1, 11)
    bass_only = am.height_mapped_spectrum(h, [1, 0, 0, 0, 0, 0])
    treble_only = am.height_mapped_spectrum(h, [0, 0, 0, 0, 0, 1])
    assert bass_only[0] == pytest.approx(1.0) and bass_only[-1] == pytest.approx(0.0)
    assert treble_only[-1] == pytest.approx(1.0) and treble_only[0] == pytest.approx(0.0)
    meter = am.height_mapped_spectrum(np.array([0.05, 0.12, 0.9]), [0.5, 0, 0, 0, 0, 0], mode="meter")
    assert meter[0] > 0 and meter[1] == 0 and meter[2] == 0


def test_spatial_smooth_preserves_constant():
    pos = np.sort(np.random.RandomState(2).rand(50))
    assert np.allclose(am.spatial_smooth(np.full(50, 0.3), pos, 0.1), 0.3)


def test_helix_wave_has_two_strands_and_moves():
    s = np.linspace(0, 1, 400, endpoint=False)
    a = np.zeros_like(s)
    w0 = am.helix_phase_wave(s, a, 0.0, turns=1.0, speed_hz=1.0, strands=2, sharpness=8)
    peaks = np.where((w0 > np.roll(w0, 1)) & (w0 >= np.roll(w0, -1)) & (w0 > 0.9))[0]
    assert len(peaks) == 2
    w1 = am.helix_phase_wave(s, a, 0.25, turns=1.0, speed_hz=1.0, strands=2, sharpness=8)
    assert not np.allclose(w0, w1)
    assert np.allclose(am.helix_phase_wave(s, a, 0.0, energy=0.0), 0.0)


def test_radial_bloom_ring_travels_and_fades():
    d = np.linspace(0, 1, 101)
    early = am.radial_bloom(d, 0.1, speed=2.0, width=0.05, decay_s=1.0)
    late = am.radial_bloom(d, 0.4, speed=2.0, width=0.05, decay_s=1.0)
    assert d[np.argmax(early)] == pytest.approx(0.2, abs=0.02)
    assert d[np.argmax(late)] == pytest.approx(0.8, abs=0.02)
    assert late.max() < early.max()
    assert np.all(am.radial_bloom(d, -0.1) == 0)
    wave = am.distance_wave(d, 0.4, [(0.0, 1.0), (0.3, 0.5)], speed=2.0, width=0.05, decay_s=1.0)
    assert wave[80] > 0.4 and wave[20] > 0.3
    assert am.arrival_delay_s(np.array([0.5]), 2.0)[0] == pytest.approx(0.25)


def test_hue_mappings():
    assert am.frequency_to_hue([1, 0, 0, 0, 0, 0]) == pytest.approx(0.0)
    assert am.frequency_to_hue([0, 0, 0, 0, 0, 1]) == pytest.approx(0.78)
    chroma = np.zeros(12)
    chroma[7] = 1.0  # G -> one step round the circle of fifths
    assert am.chroma_to_hue(chroma) == pytest.approx(((7 * 7) % 12) / 12.0)
    assert am.hex_color(0.0) == "#FF0000"


# --- value curves / composition / XSQ --------------------------------------

def test_value_curve_format_round_trips():
    pts = vc.simplify_curve(np.linspace(0, 1, 300), 0.5 + 0.5 * np.sin(np.linspace(0, 12, 300)), max_points=40)
    assert pts[0][0] == 0.0 and pts[-1][0] == 1.0
    assert len(pts) <= 40
    text = vc.custom_value_curve("Fill_Position", pts, 0, 100)
    assert "," not in text  # must not break the comma-separated settings string
    parsed = vc.parse_value_curve(text)
    assert parsed["key"] == "E_VALUECURVE_Fill_Position" and parsed["Type"] == "Custom" and parsed["RV"] == "TRUE"
    assert len(parsed["Values"]) == len(pts)


def _eff(model, layer, lane, start, strength=1.0):
    return comp.VizEffect(model, layer, lane, start, start + 400, "On", "", ("#FF0000",), strength=strength)


def test_start_budget_caps_whole_layout_accents():
    effects = [_eff(f"m{i}", "accent", "bloom", 1000, strength=i / 100) for i in range(100)]
    kept, stats = comp.enforce_start_budget(effects, layout_model_count=100, max_start_fraction=0.22, accent_start_fraction=0.10)
    assert len(kept) == 10 and stats["dropped_accents"] == 90
    assert min(e.strength for e in kept) >= 0.9  # strongest hits win
    starts = {e.model: [e.start_ms] for e in kept}
    assert comp.burst_share(starts, 100)["over_threshold"] == 0


def test_accent_selection_respects_section_gaps():
    secs = [mf.EnergySection(0, 10, "verse", 0.5), mf.EnergySection(10, 20, "chorus", 0.9), mf.EnergySection(20, 30, "break", 0.1)]
    times = np.arange(0, 30, 0.25)
    picked = comp.select_accents(times, np.ones_like(times), secs, min_strength=0.3)
    verse = [t for t, _ in picked if t < 10]
    chorus = [t for t, _ in picked if 10 <= t < 20]
    assert all(b - a >= comp.ACCENT_MIN_GAP_S["verse"] for a, b in zip(verse, verse[1:]))
    assert len(chorus) > len(verse)
    assert not [t for t, _ in picked if t >= 20]


def test_overlaps_resolved_per_layer():
    a = comp.VizEffect("m", "bed", "spectrum", 0, 1000, "On", "", ("#FFFFFF",))
    b = comp.VizEffect("m", "bed", "spectrum", 500, 1500, "On", "", ("#FFFFFF",))
    out = comp.resolve_layer_overlaps([a, b])
    assert [(e.start_ms, e.end_ms) for e in out] == [(0, 500), (500, 1500)]


def test_flag_is_off_by_default():
    assert not spatial_viz_enabled({})
    assert not spatial_viz_enabled({"HELIX_SPATIAL_VIZ": "0"})
    assert spatial_viz_enabled({"HELIX_SPATIAL_VIZ": "1"})
    cfg = SpatialVizConfig.from_env({"HELIX_SPATIAL_VIZ_MODES": "spectrum,bloom,bogus", "HELIX_SPATIAL_VIZ_LAYER": "top"})
    assert cfg.modes == ("spectrum", "bloom") and cfg.layer_position == "top"


def test_classify_and_place_targets():
    assert classify_kind("Mega Tree", "Tree 360") == "tree"
    assert classify_kind("DNA Left", "Custom") == "helix"
    assert classify_kind("P10 Matrix", "Matrix") == "matrix"
    assert classify_kind("Arch 1", "Arches") == "line"
    raw = [VizTarget("a", "tree", "hero", (0, 0, 0), (1, 5, 1), 100), VizTarget("b", "prop", "fill", (10, 8, 0), (1, 1, 1), 20)]
    placed = place_targets(raw)
    assert placed[0].height01 == 0.0 and placed[1].height01 == 1.0
    assert placed[0].path01 == 0.0 and placed[1].path01 == 1.0


def _mini_xsq():
    root = ET.fromstring(
        "<xsequence><head/><ColorPalettes><ColorPalette>C_BUTTON_Palette1=#FFFFFF</ColorPalette></ColorPalettes>"
        "<ElementEffects><Element type=\"model\" name=\"Tree\"><EffectLayer name=\"main\"/></Element></ElementEffects></xsequence>"
    )
    return root, {"Tree": root.find(".//Element")}


def test_split_layers_and_palette_registration():
    root, elements = _mini_xsq()
    effects = [
        comp.VizEffect("Tree", "bed", "spectrum", 0, 8000, "Fill", "E_CHOICE_Fill_Direction=Up", ("#FF0000", "#00FF00"), brightness=80),
        comp.VizEffect("Tree", "accent", "bloom", 1000, 1400, "Shockwave", "", ("#0000FF",)),
    ]
    stats = apply_effects(root, elements, effects)
    names = [layer.get("name") for layer in elements["Tree"]]
    assert names == ["Helix Spatial Viz Accent", "Helix Spatial Viz Motion", "main", "Helix Spatial Viz Bed"]
    assert stats["effects_written"] == 2
    palettes = [p.text for p in root.iter("ColorPalette")]
    assert palette_text(("#FF0000", "#00FF00"), 80) in palettes
    bed = elements["Tree"][3][0]
    assert bed.get("palette") == str(palettes.index(palette_text(("#FF0000", "#00FF00"), 80)))
    # idempotent layer creation
    assert len(ensure_viz_layers(elements["Tree"])) == 3 and len(list(elements["Tree"])) == 4


def test_engine_hook_noop_when_flag_off(tmp_path):
    from helix_viz.engine_hook import run_spatial_viz

    root, elements = _mini_xsq()
    before = ET.tostring(root)
    out = run_spatial_viz(xsq_root=root, elements=elements, parsed_layout=None, audio_path=tmp_path / "x.mp3", out_path=tmp_path / "x.xsq", env={})
    assert out is None and ET.tostring(root) == before


def test_effect_engine_hook_skips_without_flag(monkeypatch):
    from core import effect_engine

    monkeypatch.delenv("HELIX_SPATIAL_VIZ", raising=False)
    sys.modules.pop("helix_viz.engine_hook", None)
    effect_engine._apply_spatial_audio_viz(xsq=None, parsed_layout=None, audio=None, audio_path=None, out_path=None)
    assert "helix_viz.engine_hook" not in sys.modules


def test_planner_end_to_end_on_synthetic_clip():
    from helix_viz.visualizers import plan_all, target_segments

    y, _ = _clicks(16.0, every=0.25)
    feats = mf.compute_mel_features(y, SR)
    targets = place_targets([
        VizTarget("Tree", "tree", "hero", (0, 0, 0), (2, 8, 2), 400),
        VizTarget("Helix", "helix", "hero", (5, 0, 0), (1, 8, 1), 300),
        VizTarget("Arch", "line", "arch", (10, 2, 0), (4, 2, 0), 100),
    ])
    cfg = SpatialVizConfig()
    planned = plan_all(targets, feats, cfg)
    assert {e.lane for e in planned} >= {"spectrum", "dna"} or feats.sections[0].label == "break"
    for t in targets:
        segs = target_segments(t, feats, cfg.segment_s)
        assert segs[-1].end_s == pytest.approx(feats.duration_s)
        assert all(b.start_s == pytest.approx(a.end_s) for a, b in zip(segs, segs[1:]))
    assert plan_all(targets, feats, cfg) == planned  # deterministic


def test_start_budget_counts_existing_show_starts():
    effects = [_eff(f"m{i}", "accent", "bloom", 1000, strength=1.0) for i in range(20)]
    kept, stats = comp.enforce_start_budget(
        effects, layout_model_count=100, max_start_fraction=0.5, accent_start_fraction=0.5,
        existing_starts={2: 23}, whole_layout_cap=25,
    )
    assert len(kept) == 2 and stats["dropped_accents"] == 18


# --- render fixes (found in the xLights A/B render) ------------------------

def test_palette_brightness_curve_is_written_on_the_400_scale():
    text = palette_text(("#FF0000",), brightness_curve=((0.0, 0.0), (0.5, 1.0), (1.0, 0.5)))
    key, _, body = text.rpartition("C_VALUECURVE_Brightness=")
    assert key.endswith(",")
    parsed = vc.parse_value_curve("C_VALUECURVE_Brightness=" + body)
    assert parsed["Min"] == "0.00" and parsed["Max"] == "400.00"
    # 100% brightness is 0.25 of the 0..400 slider range
    assert parsed["Values"] == [(0.0, 0.0), (0.5, 0.25), (1.0, 0.125)]
    assert "C_VALUECURVE_Brightness" not in palette_text(("#FF0000",))


def test_local_contrast_restores_movement_of_a_flat_high_level():
    from helix_viz.visualizers import local_contrast

    fps = 40.0
    t = np.arange(int(20 * fps)) / fps
    flat_high = 0.8 + 0.05 * np.sin(2 * np.pi * 2.0 * t)   # beats ride on a high plateau
    out = local_contrast(flat_high, fps, window_s=1.5, min_span=0.05)
    assert out.min() >= 0.0 and out.max() <= 1.0
    assert out[80:-80].std() > 5 * flat_high[80:-80].std()
    quiet = 0.2 + 0.001 * np.sin(2 * np.pi * 2.0 * t)      # min_span keeps noise down
    assert local_contrast(quiet, fps, window_s=1.5, min_span=0.15).std() < 0.02
    np.testing.assert_array_equal(out, local_contrast(flat_high, fps, window_s=1.5, min_span=0.05))


def test_spectrum_bed_uses_brightness_curve_not_transparency():
    from helix_viz.visualizers import plan_spectrum

    y, _ = _clicks(12.0, every=0.25)
    feats = mf.compute_mel_features(y, SR)
    targets = place_targets([
        VizTarget("Tree", "tree", "hero", (0, 0, 0), (2, 8, 2), 400),
        VizTarget("Arch", "line", "arch", (10, 2, 0), (4, 2, 0), 100),
    ])
    cfg = SpatialVizConfig()
    planned = plan_spectrum(targets, feats, cfg)
    arch = [e for e in planned if e.model == "Arch"]
    tree = [e for e in planned if e.model == "Tree"]
    assert arch and tree
    for e in arch:
        assert e.name == "On" and "Transparency" not in e.settings
        ys = [y for _, y in e.brightness_curve]
        assert min(ys) >= cfg.bed_floor - 1e-6 and max(ys) <= cfg.bed_max + 1e-6
    assert all(e.name == "Color Wash" and e.brightness_curve for e in tree)
    assert all("Fill_Position" not in e.settings for e in planned)
