# Helix vocal intelligence: live handoff

### 2026-11-30: E08 native wiring, explicit reference input only

- [x] Recovered five original aligned AlbumDB Extraordinary tracks and verified SHA-256.
- [x] Froze the original 38.10–41.10 s master and all four role-activity states before native render.
- [ ] Decode native xLights address sentinels and compare mirrored versus explicit-role output; hosted run needed after the local X display error.
- [ ] Separately qualify blind inference, independent phoneme timing, visual review and owner signoff. No production admission changes or public audio artifacts.

### 2026-11-30: Natural accompanied duet and singing-specific A/B (E07/E11/E15)

- [x] Recovered six original [LM-SSD](https://doi.org/10.5281/zenodo.20287765) WAVs and repository README from the official ZIP by HTTP range, verifying offsets, ZIP member CRC and SHA-256. [Authors' paper](https://doi.org/10.5334/tismir.166) and archive label a genuine 3F/1M simultaneous recording with live guitar: SG / SSD040 / T4. The two contact mics are separate physical singer references, with local alignment probes against the respective close mics. C1 room microphones have crosstalk and contact/air delay. Not dry waveform or annotated phoneme truth. Dataset recording license is CC BY 4.0; its README warns cover compositions may need separate permission. No audio is included or approved for public rendering.
- [x] Locked publisher MixA 146.45–149.45 s inside its 30 s context, from contact activity before inference. Identical clock guitar-pickup-only negative. With one whole-clip scorer-only lane assignment, corrected MDX → UNMIXX hit all 33 reference overlap bins, with 4 false overlaps, including 2 during reference quiet; 10/14 exact one-singer states. Mirroring the mixed vocal bus produced 15 false overlaps at the same overlap recall. Guitar negative: zero active vocal bins in 60. This is promising anonymous activity evidence, not proof of stable singer identities, waveform purity, or onset across a singer entrance (both start active at clip boundary).
- [x] Tested the original [Sony CSL singer representation](https://github.com/SonyCSLParis/ssl-singer-identity/tree/24751d11c6c169adc53be906fd36560df447f974), contrastive-vc [model revision](https://huggingface.co/BernardoTorres/singer-identity/tree/55e09cdfcd733b1c01f2b94f316a0280995a909e) using its strict weights, clock-preserving 1.6 s windows and same blind estimates. The true accompanied duet scored .899 cosine, while a real same-take two-mic output scored -.011 and the artificial echo .491. Development pairwise ordering was 0/2; held-out was 2/6 among supported pairs. This singer-trained embedding did not recover a valid high-similarity duplicate decision. No threshold learned or release behavior changed. Temporal cosine changes can also occur in the no-backing control; do not interpret voice-vector drift as a second person.
- [x] [Evidence, hashes, and scores](evidence/vocal-identity-lmssd-20261130.json). Both scorers replayed byte-identically under identical CPU caps. Reuse the authorized album corpus replay and exact publisher IDs rather than redownloading the complete larynx archive. No render, dependency changes, or release.
- [ ] Next: freeze an additional LM-SSD duet with one-singer entrances in the contact references, and a same-singer close/contact duet-like negative, before testing a temporal independent articulation score. Keep source refs in the scorer, split development and held-out by recording, and preserve #284. No public preview of a cover without composition clearance; use cleared original music for any later native deliverable.

To replay the optional singing representation, provide the pinned author model package on PYTHONPATH, TorchVision 0.20.1 CPU, nnAudio 0.3.3, and the authenticated model.pt/hyperparams.yaml side by side; then run `python tools/measure_singing_embedding_similarity.py model.pt estimate_dir --write observations` using coded estimates only. The published runner does not fetch weights or start network services.

### 2026-11-30: Anonymous singer consistency (E07/E11/E15, diagnostic only)

- [x] Confirmed current #272 and Command Center claims; no overlapping #281 native or #282 corpus automation changes.
- [x] Recovered [AlbumDB 06](https://doi.org/10.5281/zenodo.19683001), “Let The Light In,” CC BY 4.0, with byte-range/ZIP CRC receipts for six dry vocal tracks and the official master. All files share a 44.1 kHz, 8,153,534-frame clock; five local waveform probes measured offsets of 0–1 samples and correlations .707–.976. Credit Thomas McKenzie, Eloi Moliner Juanpere and Alec Wright. Filenames identify mix roles, **not physical singers**; no per-take singer credits found.
- [x] Locked an independently selected 3-second window at song time 136.2–139.2 from the original accompaniment; the prior role models saw only blind first-stage outputs and never the six references. Focus has 8 quiet, 9 lead-only, 3 backing-only, and 40 overlapping 50 ms RMS proxy bins. Demucs → UNMIXX achieved 34/40 true overlap with 2 false overlap (both F1 .895); corrected MDX → UNMIXX achieved 37/40 with 7 false (F1 .881). Only 3/12 and 2/12 single-role states respectively matched; waveform fidelity remained poor (both assigned-source SI-SDRs below 0 dB). No identity or track timing pass.
- [x] Implemented an anonymous, no-enrollment consistency probe around [Resemblyzer 0.1.4](https://pypi.org/project/Resemblyzer/0.1.4/) (speech-trained; weights SHA-256 `39373b86598fa3da9fcddee6142382efe09777e8d37dc9c0561f41f0070f134e`; not bundled). Freeze 1.6-second windows, compare only eligible blind output lanes, never feed truth into model; independent labels enter only the hash-bound scorer. Development cosine for Slow Fade duet .8261 and same-take two microphones .8252 are reversed for a high-similarity duplicate rule. Best clip-wise threshold still makes an error. Held-out vocadito pair .589 and solo split .856 in one case, but held-out coverage is sparse; eight cases are explicitly unsupported, not correct negatives. No cutoff shipped. Rubidium/AlbumDB estimated tracks are not performer IDs.
- [x] Added offline-only `tools/measure_singer_consistency.py`, `tools/score_singer_consistency.py`, and seven unit checks for tie handling, digest/clock validation and no-credit-on-missing evidence. Replays use fixed NumPy/Torch threads and `weights_only`; no packages were added to Helix.
- [ ] Acquire an independently performer-labeled natural accompanied duet plus matched single-singer negative on another song, then evaluate singing-specific features and identity continuity. Released source, phoneme verification and native Gate A are still blocked. Keep #284 guard; do not repeat whole-clip waveform/embedding threshold sweeps as a release fix. No production/native/render, merge, or release claim.

Reproduce the optional probe with `python tools/measure_singer_consistency.py CHECKED_WEIGHTS two_lane_estimate_dir --write observations`, followed by `python tools/score_singer_consistency.py frozen-labels.json observations`. The first tool expects finite 24 kHz, three-second, two-lane `est` arrays in NPZ; the second requires a frozen manifest of the matching file hashes and case labels. No audio, voice embeddings, model weights or new admission knobs are committed.

Status: **E11/E07 baseline measured, independent singer qualification open.**
This ledger complements [#272](https://github.com/ryankorkowski-boop/helix-sequencer/issues/272)
and the shared [Command Center](https://helix-sequencer-coordination.helix-sequen-4106.chatgpt.site).
Nothing here approves new choreography or a release.

## Nov 30 · Extraordinary blind vocal benchmark

- Agent: ChatGPT Dot / Extraordinary blind QA / 20261130.
- Scope: E11/E07 full-song source-bound scoring. Base `0b7909d924ce19e8f62eb033b72e3a3389319227`,
  branch `dot/e11-extraordinary-score-review-20261130`; use this branch's exact HEAD for the scorer commit.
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
- [x] Score the estimated lead/backing review on the held-out 30 s crop, keeping each result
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

## Nov 30 · Dedicated harmony admission in ordinary Master

- Scope: E07/E12, ChatGPT Dot / live harmony admission / 20261130.
  Review branch `dot/e07-guard-canonical-harmony-20261130` stacks on #283
  `896a43d41302974a218b0f78030335e8c160c4bb`; the two production source files
  were verified identical to the #264 integration head before editing.
- The original full-song production run consumed its verified Demucs vocal bus and
  wrote a parseable 114.240-second Master XSQ, then exited 137 in later processing.
  Do not mark the full-song end-to-end run successful. The written Master contained
  12 harmony Faces and no lead Faces. On the 50 ms frame centers, 525 harmony
  frames matched the backing RMS proxy, 348 did not (45 where neither role was
  active), and 18 backing reference frames were missed. Timing above or below
  a raw RMS threshold is not hand-annotated role or phoneme truth.
- [x] Keep the classifier, the candidate plan and the conductor unchanged. In the
  existing production Master placement loop, withhold an exclusive dedicated
  harmony model's mouth animation unless explicit separate vocal inputs are
  present **and** the cue came from those inputs. Leave lead, nonexclusive faces,
  and separate estimated/verified native review exporters untouched. An explicit
  pair is still an operator preview, not verified singer identity.
- [x] 34 focused harmony admission, native face mapping and snowman tests passed.
  Exact before-plan replay rejected all 12 mixed-source harmony instructions
  and preserved the three other instructions. A focused real-audio Master run on
  the canonical six-performer layout logged one withheld mixed-source harmony cue
  and completed. A gate-disabled control already emitted no face for that short
  excerpt; the two short editable XSQs were bit-identical. No demonstrated change
  to decoded post-patch native frames.
- [ ] Run the exact draft through native source-qualified positive and negatives,
  then advance visual checks only if appropriate. The original #281 Arena MP4
  remains baseline-only. Do not render a withheld mouth as a successful duet.

### 30-second blind role estimate (43–73 s)

The exact existing RoFormer CPU review, fed only the cropped production Demucs
bus (not reference audio), produced an `ESTIMATED_REVIEW` cache after a serial
retry; two earlier concurrent/large-memory attempts failed with signal 9.
The overlap-heavy crop has 8 lead-only, 10 backing-only, 321 both and 261
neither frames at 20 Hz. Post-screen results against the raw proxy:

| Estimate | TP | FP | FN | F1 |
| --- | ---: | ---: | ---: | ---: |
| Lead | 296 | 14 | 33 | .926 |
| Backing | 295 | 7 | 36 | .932 |

The backing estimate was on in 4 of 8 lead-only frames; lead was on in 4 of
10 backing-only frames. During neither-role frames lead was on 10 times and
backing 3 times. High F1 in this overlap-heavy crop cannot establish independent
identities or separation, source timing accuracy, or safe casting. No source gate
was bypassed, no role thresholds were fitted, and no native video was generated
from this estimate. Next: choose a separate recording with more independent role
states, run matched same-clock lead/backing dropouts and echo without references,
and require the face-specific checks before wider rendering.
