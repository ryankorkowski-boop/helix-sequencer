"""Mel-band audio features for the opt-in spatial visualizer (HELIX_SPATIAL_VIZ).

This module is deliberately self-contained and deterministic:

* a triangular, overlapping mel filterbank in the style of Scott Lawson's
  ``melbank.py`` (audio-reactive-led-strip) and LedFx,
* per-band exponential smoothing with separate attack and release,
* optional gaussian smoothing over the band axis,
* spectral-flux onset novelty on log-mel bands with an adaptive
  (moving-median) threshold,
* coarse energy section labels (break / verse / build / chorus),
* an optional 12-bin chromagram for harmonic hue.

Nothing here touches the default sequencing path. ``core.effect_engine`` keeps
using ``xlights.xsq_writer.analyze``; these features are only computed when the
spatial visualizer flag is on, or by tests and preview tools.
"""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Sequence

import numpy as np

FEATURE_VERSION = "1"

# Six named bands. Each band is a triangle whose peak sits at the geometric
# centre of its range; neighbouring triangles overlap like a mel bank.
DEFAULT_BAND_NAMES: tuple[str, ...] = ("sub_bass", "bass", "low_mid", "mid", "high_mid", "treble")
DEFAULT_BAND_RANGES_HZ: tuple[tuple[float, float], ...] = (
    (20.0, 60.0),
    (60.0, 250.0),
    (250.0, 500.0),
    (500.0, 2000.0),
    (2000.0, 4000.0),
    (4000.0, 16000.0),
)

SECTION_LABELS: tuple[str, ...] = ("break", "verse", "build", "chorus")


# ---------------------------------------------------------------------------
# Mel scale and filterbank
# ---------------------------------------------------------------------------


def hz_to_mel(freq_hz: np.ndarray | float) -> np.ndarray:
    """HTK mel scale, as used by Lawson's melbank.py."""
    return 2595.0 * np.log10(1.0 + np.asarray(freq_hz, dtype=float) / 700.0)


def mel_to_hz(mel: np.ndarray | float) -> np.ndarray:
    return 700.0 * (10.0 ** (np.asarray(mel, dtype=float) / 2595.0) - 1.0)


def mel_band_edges(n_bands: int, fmin_hz: float, fmax_hz: float) -> np.ndarray:
    """``n_bands + 2`` edge frequencies evenly spaced on the mel scale.

    Band ``i`` rises from ``edges[i]``, peaks at ``edges[i + 1]`` and falls to
    ``edges[i + 2]``.
    """
    if n_bands < 1:
        raise ValueError("n_bands must be >= 1")
    if not (0.0 <= fmin_hz < fmax_hz):
        raise ValueError("need 0 <= fmin_hz < fmax_hz")
    mels = np.linspace(float(hz_to_mel(fmin_hz)), float(hz_to_mel(fmax_hz)), n_bands + 2)
    return mel_to_hz(mels)


def named_band_edges(
    ranges_hz: Sequence[tuple[float, float]] = DEFAULT_BAND_RANGES_HZ,
    fmax_hz: float | None = None,
) -> np.ndarray:
    """Edges for named bands: peaks at the geometric centre of each range."""
    lo = float(ranges_hz[0][0])
    hi = float(ranges_hz[-1][1]) if fmax_hz is None else min(float(ranges_hz[-1][1]), float(fmax_hz))
    centres = [math.sqrt(max(1e-6, a) * max(1e-6, min(b, hi))) for a, b in ranges_hz]
    edges = np.array([lo, *centres, hi], dtype=float)
    # keep strictly increasing even when fmax clips the top band
    for i in range(1, len(edges)):
        if edges[i] <= edges[i - 1]:
            edges[i] = edges[i - 1] + 1.0
    return edges


def triangular_filterbank(fft_freqs_hz: np.ndarray, edges_hz: np.ndarray, *, normalize: bool = True) -> np.ndarray:
    """Overlapping triangular filters, shape ``(n_bands, n_fft_bins)``.

    With ``normalize`` each filter's weights sum to 1, so a band value is the
    weighted mean power in that band and wide treble bands do not dominate.
    A filter too narrow to cover any FFT bin falls back to its nearest bin.
    """
    freqs = np.asarray(fft_freqs_hz, dtype=float)
    edges = np.asarray(edges_hz, dtype=float)
    n_bands = len(edges) - 2
    if n_bands < 1:
        raise ValueError("edges must have at least 3 entries")
    bank = np.zeros((n_bands, len(freqs)), dtype=float)
    for i in range(n_bands):
        lo, mid, hi = edges[i], edges[i + 1], edges[i + 2]
        rising = (freqs - lo) / max(1e-9, mid - lo)
        falling = (hi - freqs) / max(1e-9, hi - mid)
        bank[i] = np.clip(np.minimum(rising, falling), 0.0, None)
        if not np.any(bank[i] > 0.0):
            bank[i, int(np.argmin(np.abs(freqs - mid)))] = 1.0
        if normalize:
            bank[i] /= bank[i].sum()
    return bank


# ---------------------------------------------------------------------------
# Smoothing
# ---------------------------------------------------------------------------


def alpha_from_time_constant(tau_ms: float, frame_ms: float) -> float:
    """EMA coefficient for a time constant; tau <= 0 means 'follow instantly'."""
    if tau_ms <= 0.0:
        return 1.0
    return float(1.0 - math.exp(-float(frame_ms) / float(tau_ms)))


def ema_attack_release(values: np.ndarray, attack_alpha: float, release_alpha: float, *, axis: int = -1) -> np.ndarray:
    """Asymmetric exponential smoothing along ``axis`` (time).

    Rising input moves the state by ``attack_alpha``; falling input by
    ``release_alpha``. This is Lawson's ``ExpFilter``, run offline.
    """
    a_up = float(np.clip(attack_alpha, 0.0, 1.0))
    a_dn = float(np.clip(release_alpha, 0.0, 1.0))
    x = np.moveaxis(np.asarray(values, dtype=float), axis, -1)
    out = np.empty_like(x)
    if x.shape[-1] == 0:
        return np.moveaxis(out, -1, axis)
    state = x[..., 0].copy()
    out[..., 0] = state
    for t in range(1, x.shape[-1]):
        cur = x[..., t]
        alpha = np.where(cur > state, a_up, a_dn)
        state = state + alpha * (cur - state)
        out[..., t] = state
    return np.moveaxis(out, -1, axis)


def gaussian_kernel(sigma: float, truncate: float = 3.0) -> np.ndarray:
    if sigma <= 0.0:
        return np.array([1.0])
    radius = max(1, int(math.ceil(truncate * sigma)))
    xs = np.arange(-radius, radius + 1, dtype=float)
    kernel = np.exp(-0.5 * (xs / sigma) ** 2)
    return kernel / kernel.sum()


def gaussian_smooth(values: np.ndarray, sigma: float, *, axis: int = 0) -> np.ndarray:
    """1-D gaussian blur along ``axis`` with edge reflection (numpy only)."""
    x = np.asarray(values, dtype=float)
    if sigma <= 0.0 or x.shape[axis] < 2:
        return x.copy()
    kernel = gaussian_kernel(sigma)
    radius = len(kernel) // 2
    moved = np.moveaxis(x, axis, -1)
    pad = min(radius, moved.shape[-1] - 1)
    widths = [(0, 0)] * (moved.ndim - 1) + [(pad, pad)]
    padded = np.pad(moved, widths, mode="reflect")
    if pad < radius:
        extra = radius - pad
        padded = np.pad(padded, [(0, 0)] * (moved.ndim - 1) + [(extra, extra)], mode="edge")
    out = np.apply_along_axis(lambda row: np.convolve(row, kernel, mode="valid"), -1, padded)
    return np.moveaxis(out, -1, axis)


# ---------------------------------------------------------------------------
# Onset novelty
# ---------------------------------------------------------------------------


def spectral_flux(log_bands: np.ndarray, *, lag: int = 1) -> np.ndarray:
    """Half-wave rectified frame-to-frame increase, summed over bands.

    ``log_bands`` is ``(n_bands, n_frames)`` in a log/dB domain.
    """
    x = np.asarray(log_bands, dtype=float)
    if x.ndim == 1:
        x = x[None, :]
    flux = np.zeros(x.shape[1], dtype=float)
    if x.shape[1] > lag:
        diff = x[:, lag:] - x[:, :-lag]
        flux[lag:] = np.clip(diff, 0.0, None).sum(axis=0)
    return flux


def adaptive_threshold(novelty: np.ndarray, *, window: int, k: float = 1.4, delta: float = 0.02) -> np.ndarray:
    """Moving-median threshold: ``k * median(window) + delta``."""
    x = np.asarray(novelty, dtype=float)
    n = len(x)
    if n == 0:
        return x.copy()
    w = max(1, int(window))
    padded = np.pad(x, (w, w), mode="edge")
    windows = np.lib.stride_tricks.sliding_window_view(padded, 2 * w + 1)
    med = np.median(windows, axis=1)[:n]
    return k * med + delta


def pick_peaks(
    novelty: np.ndarray,
    threshold: np.ndarray,
    *,
    min_gap_frames: int,
    local_radius: int = 2,
) -> np.ndarray:
    """Frames that beat the threshold, are local maxima and respect a gap.

    Ties are broken towards the earliest frame so results are deterministic.
    """
    x = np.asarray(novelty, dtype=float)
    th = np.asarray(threshold, dtype=float)
    n = len(x)
    peaks: list[int] = []
    last = -10**9
    for i in range(n):
        if x[i] <= th[i]:
            continue
        lo = max(0, i - local_radius)
        hi = min(n, i + local_radius + 1)
        window = x[lo:hi]
        if x[i] < window.max():
            continue
        if int(np.argmax(window)) + lo != i:
            continue  # an earlier equal value already owns this peak
        if i - last < min_gap_frames:
            continue
        peaks.append(i)
        last = i
    return np.asarray(peaks, dtype=int)


# ---------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class EnergySection:
    start_s: float
    end_s: float
    label: str
    energy: float

    def as_dict(self) -> dict[str, object]:
        return {"start_s": round(self.start_s, 3), "end_s": round(self.end_s, 3), "label": self.label, "energy": round(self.energy, 4)}


def label_energy_sections(
    loudness01: np.ndarray,
    onset_density: np.ndarray,
    fps: float,
    *,
    block_s: float = 4.0,
    min_blocks: int = 2,
) -> list[EnergySection]:
    """Coarse break/verse/build/chorus labels from block energy.

    * chorus: block energy in the top ~30% of the song,
    * build: middle energy that keeps rising into the next blocks,
    * break: bottom ~15% and sparse onsets,
    * verse: everything else.

    Runs shorter than ``min_blocks`` are merged into the previous run.
    """
    loud = np.asarray(loudness01, dtype=float)
    dens = np.asarray(onset_density, dtype=float)
    n = len(loud)
    if n == 0:
        return []
    block = max(1, int(round(block_s * fps)))
    n_blocks = int(math.ceil(n / block))
    energy = np.array([loud[i * block:(i + 1) * block].mean() for i in range(n_blocks)])
    density = np.array([dens[i * block:(i + 1) * block].mean() for i in range(n_blocks)])
    score = 0.8 * energy + 0.2 * (density / max(1e-9, density.max()) if density.max() > 0 else density)
    ranks = np.argsort(np.argsort(score, kind="stable"), kind="stable") / max(1, n_blocks - 1)
    labels: list[str] = []
    for i in range(n_blocks):
        r = float(ranks[i]) if n_blocks > 1 else 0.5
        ahead = score[min(n_blocks - 1, i + 1)] - score[max(0, i - 1)]
        if r >= 0.70:
            labels.append("chorus")
        elif r <= 0.15:
            labels.append("break")
        elif ahead > 0.06 and i + 1 < n_blocks and ranks[i + 1] >= 0.55:
            labels.append("build")
        else:
            labels.append("verse")
    # merge short runs
    runs: list[list[object]] = []
    for i, lab in enumerate(labels):
        if runs and runs[-1][0] == lab:
            runs[-1][2] = i + 1
        else:
            runs.append([lab, i, i + 1])
    merged: list[list[object]] = []
    for run in runs:
        length = int(run[2]) - int(run[1])
        if merged and length < min_blocks and run[0] != "build":
            merged[-1][2] = run[2]
        elif merged and merged[-1][0] == run[0]:
            merged[-1][2] = run[2]
        else:
            merged.append(list(run))
    out: list[EnergySection] = []
    dur = n / fps
    for lab, b0, b1 in merged:
        start = int(b0) * block / fps
        end = min(dur, int(b1) * block / fps)
        e = float(score[int(b0):int(b1)].mean())
        out.append(EnergySection(start_s=start, end_s=end, label=str(lab), energy=e))
    return out


def section_at(sections: Sequence[EnergySection], t_s: float) -> str:
    for sec in sections:
        if sec.start_s <= t_s < sec.end_s:
            return sec.label
    return sections[-1].label if sections else "verse"


# ---------------------------------------------------------------------------
# Feature bundle
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MelFeatureConfig:
    n_bands: int = 6
    fmin_hz: float = 20.0
    fmax_hz: float = 16000.0
    fps: float = 40.0
    n_fft: int = 4096
    attack_ms: float = 20.0
    release_ms: float = 220.0
    band_sigma: float = 0.0
    flux_bands: int = 32
    flux_n_fft: int = 1024
    onset_k: float = 1.4
    onset_delta: float = 0.03
    onset_window_s: float = 0.5
    onset_min_gap_ms: float = 90.0
    section_block_s: float = 4.0
    chroma: bool = True

    def cache_key(self) -> str:
        blob = json.dumps({"v": FEATURE_VERSION, **asdict(self)}, sort_keys=True)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:12]


@dataclass
class MelFeatures:
    fps: float
    duration_s: float
    band_names: tuple[str, ...]
    band_edges_hz: np.ndarray
    times_s: np.ndarray
    bands_db: np.ndarray          # (n_bands, T) log power
    bands01: np.ndarray           # (n_bands, T) per-band 0..1
    bands_smooth: np.ndarray      # (n_bands, T) attack/release smoothed bands01
    band_flux: np.ndarray         # (n_bands, T) per-band positive flux 0..1
    loudness01: np.ndarray        # (T,)
    flux: np.ndarray              # (T,) novelty 0..1
    flux_threshold: np.ndarray    # (T,)
    onset_frames: np.ndarray      # (K,) int
    onset_strength: np.ndarray    # (K,) 0..1
    beat_times_s: np.ndarray
    tempo_bpm: float
    sections: list[EnergySection] = field(default_factory=list)
    chroma: np.ndarray | None = None  # (12, T)

    @property
    def n_frames(self) -> int:
        return int(self.times_s.shape[0])

    @property
    def onset_times_s(self) -> np.ndarray:
        return self.onset_frames.astype(float) / self.fps

    def frame_at(self, t_s: float) -> int:
        return int(np.clip(int(round(t_s * self.fps)), 0, max(0, self.n_frames - 1)))

    def section_at(self, t_s: float) -> str:
        return section_at(self.sections, t_s)

    def summary(self) -> dict[str, object]:
        return {
            "version": FEATURE_VERSION,
            "fps": self.fps,
            "duration_s": round(self.duration_s, 3),
            "bands": list(self.band_names),
            "band_edges_hz": [round(float(f), 1) for f in self.band_edges_hz],
            "frames": self.n_frames,
            "onsets": int(len(self.onset_frames)),
            "beats": int(len(self.beat_times_s)),
            "tempo_bpm": round(float(self.tempo_bpm), 2),
            "sections": [s.as_dict() for s in self.sections],
            "band_mean01": [round(float(v), 4) for v in self.bands_smooth.mean(axis=1)],
            "chroma": self.chroma is not None,
        }

    # -- cache -------------------------------------------------------------
    def save_npz(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        # full precision so a cached load reproduces a fresh computation exactly
        sections = json.dumps([{"start_s": s.start_s, "end_s": s.end_s, "label": s.label, "energy": s.energy} for s in self.sections])
        arrays = {
            "fps": np.array(self.fps),
            "duration_s": np.array(self.duration_s),
            "band_names": np.array(json.dumps(list(self.band_names))),
            "band_edges_hz": self.band_edges_hz,
            "times_s": self.times_s,
            "bands_db": self.bands_db,
            "bands01": self.bands01,
            "bands_smooth": self.bands_smooth,
            "band_flux": self.band_flux,
            "loudness01": self.loudness01,
            "flux": self.flux,
            "flux_threshold": self.flux_threshold,
            "onset_frames": self.onset_frames,
            "onset_strength": self.onset_strength,
            "beat_times_s": self.beat_times_s,
            "tempo_bpm": np.array(self.tempo_bpm),
            "sections": np.array(sections),
        }
        if self.chroma is not None:
            arrays["chroma"] = self.chroma
        tmp = path.with_name(path.name + ".tmp.npz")
        np.savez_compressed(tmp, **arrays)
        tmp.replace(path)

    @classmethod
    def load_npz(cls, path: Path) -> "MelFeatures":
        with np.load(path, allow_pickle=False) as data:
            sections = [
                EnergySection(start_s=float(s["start_s"]), end_s=float(s["end_s"]), label=str(s["label"]), energy=float(s["energy"]))
                for s in json.loads(str(data["sections"]))
            ]
            return cls(
                fps=float(data["fps"]),
                duration_s=float(data["duration_s"]),
                band_names=tuple(json.loads(str(data["band_names"]))),
                band_edges_hz=data["band_edges_hz"].copy(),
                times_s=data["times_s"].copy(),
                bands_db=data["bands_db"].copy(),
                bands01=data["bands01"].copy(),
                bands_smooth=data["bands_smooth"].copy(),
                band_flux=data["band_flux"].copy(),
                loudness01=data["loudness01"].copy(),
                flux=data["flux"].copy(),
                flux_threshold=data["flux_threshold"].copy(),
                onset_frames=data["onset_frames"].copy(),
                onset_strength=data["onset_strength"].copy(),
                beat_times_s=data["beat_times_s"].copy(),
                tempo_bpm=float(data["tempo_bpm"]),
                sections=sections,
                chroma=data["chroma"].copy() if "chroma" in data.files else None,
            )


def _robust01(x: np.ndarray, lo_pct: float = 10.0, hi_pct: float = 98.0, axis: int | None = None) -> np.ndarray:
    x = np.asarray(x, dtype=float)
    lo = np.percentile(x, lo_pct, axis=axis, keepdims=axis is not None)
    hi = np.percentile(x, hi_pct, axis=axis, keepdims=axis is not None)
    span = np.maximum(hi - lo, 1e-9)
    return np.clip((x - lo) / span, 0.0, 1.0)


def _power_spectrogram(y: np.ndarray, sr: int, n_fft: int, hop: int) -> np.ndarray:
    """|STFT|^2 with a Hann window, centred frames (numpy only)."""
    y = np.asarray(y, dtype=np.float64)
    pad = n_fft // 2
    padded = np.pad(y, (pad, pad), mode="constant")
    n_frames = 1 + max(0, (len(padded) - n_fft) // hop)
    window = np.hanning(n_fft + 1)[:-1]
    out = np.empty((n_fft // 2 + 1, n_frames), dtype=np.float64)
    chunk = 512
    for start in range(0, n_frames, chunk):
        stop = min(n_frames, start + chunk)
        idx = np.arange(start, stop)[:, None] * hop + np.arange(n_fft)[None, :]
        frames = padded[idx] * window[None, :]
        spec = np.fft.rfft(frames, axis=1)
        out[:, start:stop] = (spec.real ** 2 + spec.imag ** 2).T
    return out


def _chroma_from_power(power: np.ndarray, freqs: np.ndarray, *, fmin_hz: float = 55.0, fmax_hz: float = 5000.0) -> np.ndarray:
    """12-bin pitch-class energy (C=0) from a power spectrogram."""
    chroma = np.zeros((12, power.shape[1]), dtype=float)
    valid = (freqs >= fmin_hz) & (freqs <= fmax_hz)
    midi = 69.0 + 12.0 * np.log2(np.maximum(freqs[valid], 1e-9) / 440.0)
    pcs = np.mod(np.round(midi).astype(int), 12)
    sub = power[valid]
    for pc in range(12):
        mask = pcs == pc
        if np.any(mask):
            chroma[pc] = sub[mask].sum(axis=0)
    total = chroma.sum(axis=0, keepdims=True)
    return np.where(total > 0, chroma / np.maximum(total, 1e-12), 0.0)


def compute_mel_features(y: np.ndarray, sr: int, config: MelFeatureConfig | None = None) -> MelFeatures:
    cfg = config or MelFeatureConfig()
    y = np.asarray(y, dtype=np.float64)
    if y.ndim > 1:
        y = y.mean(axis=0)
    sr = int(sr)
    hop = max(1, int(round(sr / cfg.fps)))
    fps = sr / hop
    frame_ms = 1000.0 / fps
    fmax = min(cfg.fmax_hz, sr / 2.0 - 1.0)
    power = _power_spectrogram(y, sr, cfg.n_fft, hop)
    freqs = np.fft.rfftfreq(cfg.n_fft, d=1.0 / sr)

    if cfg.n_bands == len(DEFAULT_BAND_NAMES):
        edges = named_band_edges(DEFAULT_BAND_RANGES_HZ, fmax_hz=fmax)
        names = DEFAULT_BAND_NAMES
    else:
        edges = mel_band_edges(cfg.n_bands, cfg.fmin_hz, fmax)
        names = tuple(f"band_{i:02d}" for i in range(cfg.n_bands))
    bank = triangular_filterbank(freqs, edges)
    bands_power = bank @ power
    bands_db = 10.0 * np.log10(bands_power + 1e-10)
    bands01 = _robust01(bands_db, axis=1)
    if cfg.band_sigma > 0.0:
        bands01 = np.clip(gaussian_smooth(bands01, cfg.band_sigma, axis=0), 0.0, 1.0)
    bands_smooth = ema_attack_release(
        bands01,
        alpha_from_time_constant(cfg.attack_ms, frame_ms),
        alpha_from_time_constant(cfg.release_ms, frame_ms),
        axis=1,
    )

    # Onset novelty on a finer log-mel bank.
    # A shorter window keeps onset timing tight (a 4096 window smears ~45 ms).
    flux_power = _power_spectrogram(y, sr, cfg.flux_n_fft, hop)[:, : power.shape[1]]
    flux_freqs = np.fft.rfftfreq(cfg.flux_n_fft, d=1.0 / sr)
    flux_edges = mel_band_edges(cfg.flux_bands, max(cfg.fmin_hz, 30.0), fmax)
    flux_bank = triangular_filterbank(flux_freqs, flux_edges)
    flux_db = 10.0 * np.log10(flux_bank @ flux_power + 1e-10)
    flux_db = np.maximum(flux_db, flux_db.max() - 80.0)
    raw_flux = spectral_flux(flux_db)
    flux = _robust01(raw_flux, 0.0, 99.5)
    window = max(1, int(round(cfg.onset_window_s * fps)))
    threshold = adaptive_threshold(flux, window=window, k=cfg.onset_k, delta=cfg.onset_delta)
    min_gap = max(1, int(round(cfg.onset_min_gap_ms / frame_ms)))
    onset_frames = pick_peaks(flux, threshold, min_gap_frames=min_gap)
    onset_strength = np.clip(flux[onset_frames] - threshold[onset_frames], 0.0, None) if len(onset_frames) else np.zeros(0)
    if len(onset_strength) and onset_strength.max() > 0:
        onset_strength = onset_strength / onset_strength.max()
    band_flux = _robust01(np.vstack([spectral_flux(bands_db[i]) for i in range(bands_db.shape[0])]), 0.0, 99.0, axis=1)

    loudness01 = _robust01(10.0 * np.log10(power.sum(axis=0) + 1e-10), 5.0, 99.0)
    density = np.zeros_like(flux)
    density[onset_frames] = 1.0
    density = gaussian_smooth(density, sigma=fps * 0.75)
    sections = label_energy_sections(gaussian_smooth(loudness01, fps * 0.5), density, fps, block_s=cfg.section_block_s)

    tempo, beat_times = _beats_from_novelty(flux, fps)
    chroma = _chroma_from_power(power, freqs) if cfg.chroma else None
    n_frames = power.shape[1]
    return MelFeatures(
        fps=float(fps),
        duration_s=float(len(y) / sr),
        band_names=tuple(names),
        band_edges_hz=np.asarray(edges, dtype=float),
        times_s=np.arange(n_frames, dtype=float) / fps,
        bands_db=bands_db,
        bands01=bands01,
        bands_smooth=bands_smooth,
        band_flux=band_flux,
        loudness01=loudness01,
        flux=flux,
        flux_threshold=threshold,
        onset_frames=onset_frames,
        onset_strength=np.asarray(onset_strength, dtype=float),
        beat_times_s=np.asarray(beat_times, dtype=float),
        tempo_bpm=float(tempo),
        sections=sections,
        chroma=chroma,
    )


def _beats_from_novelty(flux: np.ndarray, fps: float) -> tuple[float, np.ndarray]:
    """Beat grid from the flux curve (librosa when available, else autocorrelation)."""
    try:
        import librosa  # noqa: WPS433 - optional heavy import

        hop = 512
        sr = int(round(fps * hop))
        tempo, frames = librosa.beat.beat_track(onset_envelope=flux, sr=sr, hop_length=hop, units="frames")
        tempo_value = float(np.atleast_1d(tempo)[0])
        return tempo_value, np.asarray(frames, dtype=float) / fps
    except Exception:
        pass
    x = flux - flux.mean()
    lo = int(fps * 60.0 / 200.0)
    hi = int(fps * 60.0 / 60.0)
    if len(x) <= hi + 1:
        return 0.0, np.zeros(0)
    ac = np.array([np.dot(x[:-lag], x[lag:]) for lag in range(lo, hi + 1)])
    lag = lo + int(np.argmax(ac))
    tempo = 60.0 * fps / lag
    phase = int(np.argmax([x[p::lag].sum() for p in range(lag)]))
    return tempo, np.arange(phase, len(x), lag, dtype=float) / fps


def audio_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def default_cache_dir() -> Path:
    """Same root ``core.audio_intelligence`` uses for its analysis cache."""
    return Path(__file__).resolve().parents[1] / "build" / "audio_analysis_cache" / "mel_features"


def load_or_compute(
    audio_path: Path,
    config: MelFeatureConfig | None = None,
    *,
    cache_dir: Path | None = None,
    y: np.ndarray | None = None,
    sr: int | None = None,
    use_cache: bool = True,
) -> MelFeatures:
    """Compute features for an audio file, caching by content hash + config."""
    cfg = config or MelFeatureConfig()
    audio_path = Path(audio_path)
    cache_path: Path | None = None
    if use_cache:
        root = cache_dir or default_cache_dir()
        cache_path = root / f"{audio_sha256(audio_path)[:20]}_{cfg.cache_key()}.npz"
        if cache_path.exists():
            try:
                return MelFeatures.load_npz(cache_path)
            except Exception:
                pass
    if y is None or sr is None:
        import librosa  # noqa: WPS433

        y, sr = librosa.load(str(audio_path), sr=None, mono=True)
    features = compute_mel_features(y, int(sr), cfg)
    if cache_path is not None:
        try:
            features.save_npz(cache_path)
        except OSError:
            pass
    return features
