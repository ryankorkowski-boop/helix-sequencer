# Helix vocal intelligence: live handoff

Status: **E11/E07 baseline measured, independent singer qualification open.**
This ledger complements [#272](https://github.com/ryankorkowski-boop/helix-sequencer/issues/272)
and the shared [Command Center](https://helix-sequencer-coordination.helix-sequen-4106.chatgpt.site).
Nothing here approves new choreography or a release.

## Nov 30 · Extraordinary blind vocal benchmark

- Agent: ChatGPT Dot / Extraordinary blind QA / 20261130.
- Scope: E11/E07 full-song source-bound scoring. Base `0b7909d924ce19e8f62eb033b72e3a3389319227`,
  branch `dot/e11-extraordinary-score-20261130`; use this branch's exact HEAD for the scorer commit.
- Kept separate from the existing acquisition (#280), Arena native pilot (#281), and
  bulk extraction (#282). Do not overwrite those branches or other agents' claims.
- Recorded source: Tom McKenzie, *Extraordinary*; AlbumDB v1.0 by Thomas McKenzie,
  Eloi Moliner Juanpere and Alec Wright, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/),
  [dataset](https://doi.org/10.5281/zenodo.19683001). No audio is distributed by this change.
- [x] Verified byte hashes of original stereo master and nine raw reference tracks against
  the fixture manifest, at 44,100 Hz and 5,037,984 samples per track.
- [x] Reproduced 20 Hz, -40 dBFS RMS reference states: 551 lead only, 15 backing only,
  528 both, 1190 neither. Backing is the union of three source labels, not a claim of separate
  singers, mix balance, or accuracy of acoustic phonemes.
- [x] Ran Helix's existing production four-stem Demucs adapter `htdemucs`, CPU,
  segment 7, shifts 0, with only the original blind master. At the fixed -40 dBFS
  benchmark: 1094 true-positive, 169 false-positive, 0 false-negative and 1021
  true-negative frames against raw-stem presence; precision .866, recall 1.000,
  F1 .928, false-positive rate .142. Higher thresholds in the JSON are a sensitivity analysis
  on the same recording, not calibration or a proposed production change.
- [x] Three focused unit tests and repeated identical JSON on the real fixture. This
  verifies scorer determinism, not sequencing or whole-model determinism.
- [x] Reused [three-second native Arena evidence](https://github.com/ryankorkowski-boop/helix-sequencer/actions/runs/46386420408/artifacts/15361436205)
  (contains the playable `video/Infinity_Arena.mp4`, editable XSQ and native FSEQ).
  xLights 2026.18, 60 × 50 ms, 627,045 channels, decoded 90 MP4 frames. The
  50–53 s reference has 54/60 overlapping vocal activity frames. Native HPSS outputs
  kept both singers static and therefore miss 55 lead and 56 backing reference frames.
  This is not evidence of successful separation, motion timing, or owner acceptance.
- [ ] Score the estimated lead/backing review on the held-out 30 s crop, keeping each result
  distinct from native evidence. Do not turn a residual into independently verified vocals.
- [ ] Keep positive, single-role, instrumental-only and lead-echo cases before any change
  to performer admission. Obtain separate development/held-out songs, validated annotations,
  and later decoded mouth-channel timing. Do not escalate failed 3-second vocal checks to
  larger native renders as if singer verification passed.
- [ ] Full instrument-specific receiver/animation verification is separate. This work does
  not change detector behavior, layouts, sequencing, confidence thresholds, or single-conductor
  architecture.

## Replay without reference leakage

Run the existing Helix production Demucs entry point on the original stereo WAV with
no reference manifest or raw track paths visible to prediction. After the model writes
its source-bound stem cache, run the scorer in a separate process:

```sh
python -m tools.score_extraordinary_vocals \
  '/path/to/blind/01 - Extraordinary.wav' \
  '/path/to/reference-package/manifest.json' \
  '/path/to/production-cache/helix-demucs-stems.json'
python -m pytest -q tests/test_score_extraordinary_vocals.py
```

The reference package directory must contain its four `reference/vox_*.wav` files.
The model manifest binds the original source SHA and estimated vocal WAV SHA.
The stereo estimate is averaged to mono, 50 ms RMS is computed, and the incomplete
tail is omitted. Raw source stems can be quieter than the mastered mix; mismatch
against these masks is diagnostic, not evidence of a particular singer or trail origin.
