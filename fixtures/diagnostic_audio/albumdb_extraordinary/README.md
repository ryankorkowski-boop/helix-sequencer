# AlbumDB 01 · Extraordinary

Use the original stereo master as the only input to Helix. Keep the 24 original raw recording tracks on the scoring side. This song is a development fixture. Reserve other songs for held-out evaluation.

Tom McKenzie performed “Extraordinary”. AlbumDB v1.0 was published by Thomas McKenzie, Eloi Moliner Juanpere and Alec Wright under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The WAV bytes are unchanged. Helix separated the master and the references for distribution. [Publisher record](https://doi.org/10.5281/zenodo.19683001)

## Downloads

Unzip these four packages into the same empty directory. The reference packages contain seven bass and drum tracks, eight electric guitar tracks, five synth tracks and four lead/backing vocal tracks in total. Source labels and per-WAV SHA-256 hashes are in `manifest.json`.

| Package | SHA-256 of the downloaded ZIP |
| --- | --- |
| [Blind stereo master](https://drive.google.com/open?id=1okDVFofHXwknYTSibd6y2O0t9Wi3gxvX) | `d5c924ae93ac9cc97a1f38890a7c67a11943b9ed97756dd01e239408d26a6855` |
| [Reference · bass and drums](https://drive.google.com/open?id=1iS7EAfDiAq6HOcgBeWWSRO8qZswaoG2c) | `3347ff1a63177222dab41e767afd2096aba587d53fb2d6091d4d7549966a73b6` |
| [Reference · guitars](https://drive.google.com/open?id=1N-NoLHjr9yyTjAmb2T__Q4WYx2ZcHRkS) | `3c854bb54b61a819d8416c09897e23fbf2ccdbf131f7256ffaa067862157869e` |
| [Reference · keys and vocals, manifest and verifier](https://drive.google.com/open?id=1KiUgYL7dUMKZhtH9n5N0wqqIvMPnF6jS) | `366b04480845200d461f4b871e79618f5f770f4bbb2d8c0a0606bf9048179f6c` |

Verify the extracted directory with Python 3. If you already have the two original publisher ZIPs, the second command extracts and verifies this song in a new directory.

```sh
python fixtures/diagnostic_audio/albumdb_extraordinary/verify.py /path/to/extracted
python fixtures/diagnostic_audio/albumdb_extraordinary/verify.py /path/to/new-fixture --archives /path/to/albumdb-zips
```

## Three-second pilot

All 25 files contain 5,037,984 sample frames at 44,100 Hz (114.24 seconds), 16-bit PCM. For a reproducible blind input, select original master frames 2,205,000 through 2,337,299 (50–53 seconds). The original lead and chorus backing tracks both contain signal in this window. The following command writes only the original master samples with a PCM WAV header.

```sh
python - /path/to/extracted extraordinary-50s.wav <<'PY'
import hashlib
from pathlib import Path
import sys
import wave

source = Path(sys.argv[1]) / "blind" / "01 - Extraordinary.wav"
with wave.open(str(source), "rb") as src:
    src.setpos(2205000)
    pcm = src.readframes(132300)
    assert hashlib.sha256(pcm).hexdigest() == "4cc9744ce795c8e5876c18385df0c526e6adc133e64d8c4b3b1c11552531774a"
    with wave.open(sys.argv[2], "wb") as dst:
        dst.setparams(src.getparams())
        dst.writeframes(pcm)
PY
```

As a timing spot check, correlate the channel-mean waveform from `drums_snare_2.wav` in each three-second window with the channel-mean master. Search ±4,410 samples using sliding Pearson correlation and select the largest absolute coefficient. Positive lags place the match later in the master.

| Start (s) | Peak lag (samples) | Correlation |
| ---: | ---: | ---: |
| 16 | +6 | 0.226 |
| 35 | +8 | 0.182 |
| 50 | +8 | 0.137 |
| 70 | +12 | 0.118 |
| 80 | +8 | 0.115 |
| 91 | +12 | 0.159 |

The shared duration and snare measurements support using the original sample clock. Raw tracks differ from the processed stereo master. Coefficients for chorus backing tracks were weak at 50 seconds (absolute peak below 0.08). Independently annotate onsets, phonemes, notes and model regions before scoring a performer. A second microphone, doubled backing track or stereo pan does not establish a separate performer.
