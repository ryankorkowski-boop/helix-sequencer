# Local vocal tools (opt-in review)
 
The optional CPU word-timing backend feeds the existing Helix lyric path. It
does not identify a singer, separate a duet, align individual phonemes, or
approve a native render. No network connections are made by its inference
path. Verified user-authored or source-qualified vocal ownership remains
separate. This is not part of the Android, Windows installer, or default build.

## Set up the CPU word candidate path

On a prepared Helix machine:

```sh
python -m pip install -r requirements-vocal-review.txt
python tools/prepare_local_word_timing.py /path/to/helix-vocal-model
python tools/audit_local_word_timing.py lead.wav review-labels.txt --backend local-review --model /path/to/helix-vocal-model
```

The setup command downloads about 486 MB from the public publisher, once, and
checks all four files against SHA-256 before installing the directory. Pass an
absolute path. An existing mismatched directory is rejected rather than silently
overwritten. An explicit review setting on the separated-vocal path does not
reuse the old backend's transcript cache or silently fall back if setup is broken.
Normal sequencing never selects this review backend; it is exercised only by
the explicit audit call. Non-required mixed-audio inputs cannot select it.

Label ranges can be exported from a standalone [audio label editor](https://manual.audacityteam.org/man/label_tracks.html):
each row has start seconds, end seconds and a label separated by tabs. Label
audible vocal activity on the exact input clock. Point labels, overlaps and
spectral labels are not supported. The audit reports timing and missed or
outside candidates without sending labels to the transcriber or exporting
lyrics. No edits to the show are made by the audit. Add `--pitch-check` for a
separate first-30-seconds [pYIN](https://librosa.org/doc/latest/generated/librosa.pyin.html)
voicing estimate from Helix’s existing [ISC-licensed library](https://github.com/librosa/librosa/blob/0.10.2.post1/LICENSE.md).
It is not used to move lyrics or suppress unvoiced consonants.

## Source and license record

| Component | Boundary |
|---|---|
| [Optional CPU transcription code](https://github.com/SYSTRAN/faster-whisper/tree/v1.2.1), [inference runtime](https://github.com/OpenNMT/CTranslate2) | MIT; pinned direct software versions. Installed separately. Do not assume these cover all transitive libraries. |
| [Converted Small checkpoint](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120), [upstream model](https://github.com/openai/whisper#license) | MIT is explicitly stated for original code and weights and separately declared for this converted revision. No weights or dependency binaries are shipped here. If redistributing later, include applicable notices and review the full dependency bundle. |
| [FFmpeg](https://ffmpeg.org/legal.html) | Reuse the external executable already used by Helix. No new binary is bundled; redistribution terms depend on the build. |
| [Audacity](https://www.audacityteam.org/) | Optional standalone reviewer. Read its text format; no third-party editor code, artwork or interface is copied. |
| [Montreal Forced Aligner](https://montreal-forced-aligner.readthedocs.io/), [CMUdict](https://github.com/cmusphinx/cmudict), [Rhubarb](https://github.com/DanielSWolf/rhubarb-lip-sync), [WhisperX](https://github.com/m-bain/whisperx) | Not added to this runtime. Test exact model/dictionary rights and real sung phone timing separately before adding another aligner. A dictionary supplies a pronunciation, not timing. |
| [Basic Pitch](https://github.com/spotify/basic-pitch), [Silero VAD](https://github.com/snakers4/silero-vad), [torchcrepe](https://github.com/maxrmorrison/torchcrepe) | Separate diagnostic candidates. No new pitch or speech gate replaces Helix's real vocal articulation; unvoiced consonants are valid singing events. |
| [Audio Separator](https://github.com/nomadkaraoke/python-audio-separator), [UVR](https://github.com/Anjok07/ultimatevocalremovergui), [Spleeter](https://github.com/deezer/spleeter), [Open-Unmix](https://github.com/sigsep/open-unmix-pytorch), karaoke checkpoints and UNMIXX | No new separator or model added. Code licenses are not clearance for model weights. Combined vocals are not independent singer lanes. Preserve the existing lead/backing benchmark and responsibility. |

## Results and next gate

[Machine-readable report](evidence/local-word-timing-20261205.json). On six
Vocadito solos, first word candidates preceded both annotators' first pitched
note by 157–1,231 ms (not exact phoneme measurements). Five clips began at
0 ms. On the first 30 seconds of Tom McKenzie's “Let The Light In” raw lead
(AlbumDB), the first word was 13.980 s versus the first measured voiced patch
at 14.790–14.850 s; the pitch cross-check began at 15.070 s, missing that
first short patch. Digital silence yielded no word candidate. Neither method
qualifies as an automatic first-mouth trigger; no native video is submitted.

Next: score a rights-verified known-lyrics aligner against independently
marked word and phone entrances on held-out songs. Include consonants,
stretched vowels and quiet gaps. Require a gain over the existing path before
producing a matched native before/after for owner review. Keep the separate
lead/backing benchmark and its role gates unchanged.
