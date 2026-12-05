"""Opt-in offline word candidates for the existing vocal timeline."""
from __future__ import annotations

import hashlib
import math
import subprocess
from pathlib import Path

MODEL_REVISION = "536b0662742c02347bc0e980a01041f333bce120"
MODEL_FILES = {
    "config.json": "b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828",
    "model.bin": "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671",
    "tokenizer.json": "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab",
    "vocabulary.txt": "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913",
}


def validate_model(directory: Path) -> Path:
    directory = directory.expanduser().resolve(strict=True)
    for name, expected in MODEL_FILES.items():
        with (directory / name).open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        if actual != expected:
            raise ValueError(f"Local word-timing model hash mismatch: {name}")
    return directory


def decode_vocal_pcm(audio: Path, ffmpeg: Path, *, max_seconds: int | None = None):
    import numpy as np

    command = [str(ffmpeg), "-nostdin", "-v", "error", "-i", str(audio)]
    if max_seconds is not None:
        command += ["-t", str(max_seconds)]
    command += ["-map", "0:a:0", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"]
    raw = subprocess.check_output(command, timeout=180)
    return np.frombuffer(raw, dtype="<f4")


def word_candidates(audio: Path, directory: Path, ffmpeg: Path) -> dict:
    """Return existing transcript schema, with only genuine word candidates."""
    from faster_whisper import WhisperModel

    directory = validate_model(directory)
    pcm = decode_vocal_pcm(audio, ffmpeg)
    if not pcm.size or not pcm.any():
        return {"segments": []}
    model = WhisperModel(str(directory), device="cpu", compute_type="int8",
                         cpu_threads=3, local_files_only=True)
    segments, _ = model.transcribe(pcm, word_timestamps=True, beam_size=5,
                                   condition_on_previous_text=False, vad_filter=False)
    words = []
    for segment in segments:
        for word in segment.words or ():
            start, end, confidence = word.start, word.end, word.probability
            text = word.word.strip()
            if (not text or not all(math.isfinite(x) for x in (start, end, confidence))
                    or start < 0 or round(end * 1000) <= round(start * 1000)
                    or not 0 < confidence <= 1):
                continue
            words.append({"word": text, "start": start, "end": end, "probability": confidence})
    return {"segments": [{"words": words}]} if words else {"segments": []}
