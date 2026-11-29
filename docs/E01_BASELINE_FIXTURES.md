# E01 — Visually Acceptable Baseline Fixtures

**Status:** Initial catalog for recursive engine comparison (E01/E02).  
**Agent:** Grok / Baseline Preservation & Comparison Lab  
**Date:** 2026-11-29  
**Starting SHA:** 97e2d67701b2f9905ee4da48a0092e35fdb0009a  
**Working branch:** grok/e01-baseline-fixtures-20261129  

## Published Beta 1.3 (helix-beta-v1.3)

- **Tag / Commit:** `helix-beta-v1.3` → `1b1ff83c9c1b992a3ad5e202fc29ee0b292919bf`  
- **Published:** 2026-11-13  
- **Release:** https://github.com/ryankorkowski-boop/helix-sequencer/releases/tag/helix-beta-v1.3  
- **Key notes from release:** Section palettes; white only as accent on specific effects (Strobe, Twinkle, etc.). PR #218.  

### Assets (with digests)

| Asset | Size (bytes) | SHA-256 |
|-------|--------------|---------|
| Helix-Windows-Beta-v1.3.zip | 182671196 | bdb59442d3fc5a15ff99a2047de80048bc8717d1a3a1565a9731977219f416bc |
| Helix-Android-Beta-v1.3.apk | 109785183 | 89753c2e14e03219d19cf3b6c3a04b33a7ce2d7c99691dee9c6a7e1b03172c07 |
| Helix-Android-Beta-v1.3.zip | 95551140 | 62522c66d481ea010817ae8e2fad903de10521e4ba8769cbfe55e93500a0d173 |
| palette-smoke.json | 2436 | 0b0578639dcc30955a990ccaf8f5794da574c6229066597929d8b07449064c97 |
| SHA256SUMS.txt | 367 | 2966cef170fa97b2ae9e73fce967412ba1a375510f6ec5a406c552896c4e8797 |

These packages provide the last published binary baseline. Reproducible runs require the corresponding source at the tag plus the same audio/layout fixtures used at the time.

## Draft Estimated 16-Panel Baseline (not acceptance)

From BETA_1_4_RELEASE_CHECKLIST.md and draft release `baseline/pr264-estimated-16panel-20261126`:

- **Source run:** Actions 45800149044, artifact 15114156910  
- **Commit:** f068aecb2e821dce785227a9d3ca66caf1e08ab5  
- **MP4:** Full_Length_16_Panel_Comparison.mp4 — 8,336,391 bytes — SHA-256 `b50f315ce2e4f981db92cdb38eccec5b3c1fb525b2b46e645960bb73d29bc831`  
- **Manifest:** Helix-Baseline-16-Panel-comparison_manifest.json — 59,507 bytes — SHA-256 `e562f1e9855ac99443c8eab07d363b24dd9db0dec67f63bf3677a32e75f90cee`  
- **Label:** ESTIMATED_REVIEW. Not owner visual acceptance. Not verified singer identity.  

Preserve these hashes for side-by-side comparison of later 16-panel renders. Do not treat as approved quality target.

## Recommended Comparison Setup for E02

1. Use identical 3-second audio excerpts (e.g., from Bells of Mathmas or Helix Audiolights.mp3 present in v1.3 tree).  
2. Same layout identity (AC or RGB house/neighborhood).  
3. Render both from v1.3 source (or preserved binary where possible) and current integration HEAD.  
4. Measure simultaneous-onset fraction, white-light occupancy, role diversity.  
5. Retain MP4 + XSQ + FSEQ + hashes + commit SHAs.  

## Protected Commits

Do not revert `503fbab5` through `9931c663`. All baseline work is observational/cataloging only at this stage.

## Next

- Confirm which specific visual sequences from v1.3 were owner-preferred.  
- Extract or document short fixture XSQ/FSEQ if present in CI artifacts or local runs.  
- Hand off to E02 for measured comparison.

---
*This file is an engineering ledger entry. It does not constitute visual approval or release authorization.*
