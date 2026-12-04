"""Generate original PCM fixtures for platform CI. These are not music acceptance evidence."""
from __future__ import annotations

import argparse
from array import array
import math
from pathlib import Path
import sys
import wave

SAMPLE_RATE = 22_050
BLOCK_SECONDS = 8


def write_fixture(path: Path, seconds: int) -> None:
    """Write a repeatable, varied, mono test signal without loading source media."""
    if not 1 <= seconds <= 600:
        raise ValueError("Fixture duration must be between 1 and 600 seconds")
    pcm = array("h")
    # Four distinct two-second sections and offbeat accents exercise synchronization
    # without the comparison ambiguity of a constant tone or identical beats.
    for index in range(SAMPLE_RATE * BLOCK_SECONDS):
        t = index / SAMPLE_RATE
        section = int(t / 2)
        step = int(t * 4)
        phase = (t * 4) % 1.0
        pitch = (147, 196, 233, 294)[section] * (1.5 if step % 3 == 1 else 1.0)
        envelope = min(phase * 40, 1.0) * (1.0 - phase) ** 2
        accent = math.sin(math.tau * 61 * t) * envelope * (0.4 if step % 5 == 0 else 0.12)
        lead = math.sin(math.tau * pitch * t) * envelope * 0.42
        bed = math.sin(math.tau * pitch / 2 * t) * min(phase * 30, 1.0) * (1.0 - phase) * 0.1
        pcm.append(round(24_000 * (accent + lead + bed)))
    if sys.byteorder != "little":
        pcm.byteswap()
    block = pcm.tobytes()
    repetitions, remaining = divmod(seconds, BLOCK_SECONDS)
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        for _ in range(repetitions):
            output.writeframesraw(block)
        output.writeframes(block[:remaining * SAMPLE_RATE * 2])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seconds", type=int, required=True)
    args = parser.parse_args()
    write_fixture(args.output, args.seconds)


if __name__ == "__main__":
    main()
