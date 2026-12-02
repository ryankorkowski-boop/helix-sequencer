"""An optional visual feature view over the sequencer's existing power STFT."""
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class MelFrames:
    times_ms: np.ndarray
    levels: np.ndarray
    novelty: np.ndarray


def triangular_melbank(sr: int, fft: int, bands: int = 10) -> np.ndarray:
    """Overlapping HTK-scale triangles over the real FFT bins."""
    if sr < 1000 or fft < 32 or not 2 <= bands <= 32:
        raise ValueError("Unsupported mel filterbank configuration")
    hz = np.fft.rfftfreq(fft, 1 / sr)
    mel = lambda f: 2595 * np.log10(1 + f / 700)
    edges = 700 * np.expm1(np.linspace(mel(24), mel(min(16000, sr / 2)), bands + 2) * np.log(10) / 2595)
    left, center, right = edges[:-2, None], edges[1:-1, None], edges[2:, None]
    # Peak normalization retains a similar response to a centered pure tone
    # in every band; no per-band automatic gain or output on digital silence.
    bank = np.minimum((hz - left) / (center - left), (right - hz) / (right - center))
    return np.maximum(0, bank).astype(np.float32)


def analyze_power(power: np.ndarray, sr: int, hop: int, *, smooth=False) -> MelFrames:
    """Derive band envelopes and positive log spectral flux without another FFT."""
    n = power.shape[1]
    times = np.arange(n, dtype=float) * 1000 * hop / sr
    band = np.sqrt(np.maximum(0, triangular_melbank(sr, 2 * (power.shape[0] - 1)) @ power))
    reference = max(1e-4, float(np.percentile(band.max(axis=0), 95))) if n else 1.0
    drive = np.clip((band / reference - 0.045) / 0.955, 0, 1) ** 0.68
    log_band = np.log1p(8 * band / reference)
    flux = np.maximum(0, np.diff(log_band, axis=1, prepend=log_band[:, :1])).mean(axis=0)
    ceiling = max(0.025, float(np.percentile(flux, 97))) if n else 1.0
    novelty = np.clip(flux / ceiling, 0, 1)
    # Smooth neighboring bands only if requested; never mix spatial targets.
    if smooth:
        pad = np.pad(drive, ((1, 1), (0, 0)), mode="edge")
        drive = .15 * pad[:-2] + .70 * pad[1:-1] + .15 * pad[2:]
    result = np.zeros_like(drive)
    prior = np.zeros(len(drive), dtype=drive.dtype)
    attack, release = 1 - np.exp(-hop / sr / 0.035), 1 - np.exp(-hop / sr / 0.14)
    for i, frame in enumerate(drive.T):
        prior = prior + (frame - prior) * np.where(frame > prior, attack, release)
        result[:, i] = prior
    return MelFrames(times, result.T, novelty)
