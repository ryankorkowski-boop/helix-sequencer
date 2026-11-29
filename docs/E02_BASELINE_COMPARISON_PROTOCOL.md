# E02 — Baseline vs Current 3-Second Comparison Protocol

**Status:** Protocol defined; execution pending native render capability.  
**Agent:** Grok / Baseline Preservation & Comparison Lab  
**Date:** 2026-11-29  
**Branch:** grok/e01-baseline-fixtures-20261129  
**Related:** docs/E01_BASELINE_FIXTURES.md  

## Goal

Compare last published Beta 1.3 behavior against current `integration/beta14-recovered-logic-20261126` head on identical short audio and layout, isolating regressions in synchronized flashing and excessive white without reverting protected commits `503fbab5`–`9931c663`.

## Fixed Inputs

- **Audio:** 3-second excerpt from `Helix Audiolights.mp3` (present in v1.3 tree) or documented Bells of Mathmas passage. Use `tools/audio_excerpt.py` for sample-accurate extract when full 30s showcase is not required. Record source SHA and start offset.
- **Layout:** Simple AC house or RGB neighborhood used in prior 16-panel comparisons (see draft baseline manifest). Record exact layout file SHA.
- **Baseline source:** Tag `helix-beta-v1.3` / commit `1b1ff83c9c1b992a3ad5e202fc29ee0b292919bf`.
- **Current source:** Integration HEAD at time of run (record SHA).

## Metrics (Stage 1: 3s native or diagnostic)

1. Simultaneous-onset fraction: % of frames where ≥ N unrelated props start an effect within the same 50 ms window.
2. White-light occupancy: fraction of lit pixels or channels at pure white or near-white (threshold TBD from v1.3 palette behavior).
3. Role diversity: count of distinct musical roles assigned vs. global pulse.
4. Silence leakage: effects active during documented rests.
5. Retain: MP4 (or labeled diagnostic), editable XSQ, FSEQ, commit SHAs, audio identity, layout identity.

## Procedure

1. Extract identical 3s WAV from the same source offset for both runs.
2. Generate sequence from v1.3 source (or preserved binary where feasible) and from current HEAD.
3. Render native or use existing diagnostic path; label any non-native clearly.
4. Decode or inspect for the metrics above.
5. Record deltas; if current is worse on flashing/white, isolate the smallest responsible change without protected-commit reversion.
6. Document in issue comment and update this file or MASTER_TODO.md.

## Known Constraints

- Full native xLights render may require CI or local display (prior agents noted GTK/display limits).
- Do not claim visual approval. Metrics support review; they do not replace it.
- E03 anti-flash work remains separately claimed; coordinate before overlapping fixes.

## Next Executable Step

When a render environment is available: run the 3s pair, compute the four metrics, and post the comparison table to Issue #272.

---
*Engineering protocol only. No release or merge authorization.*
