# E08 native singing-mouth activity audit — isolated verification

This audit measures rendered **FSEQ channel bytes** for the lead and harmony
mouths against a truly independent frame-by-frame vocal activity reference.
It is not a vocal separator, phoneme recognizer, singer identifier, visual
approval, or production release gate on its own.

## Verified input requirements

1. Render a real native FSEQ using the existing pinned xLights workflow.
2. Resolve **zero-based expanded FSEQ channel indexes** for the lead and
   harmony **mouth-only** nodes from the actual native xLights layout/model.
   Exclude eyes, outlines, glow/background and decorations. The two lists
   must not overlap. Do not guess channel offsets.
3. Independently annotate vocal activity from the original separated
   lead/harmony sources or reliably identified source performance. One
   [lead_active, harmony_active] boolean pair is required for **every**
   native FSEQ frame, including silence and exclusive entries. Do not
   generate the reference from Helix's own predictions.
4. Verify exact FSEQ SHA-256, native frame interval and reference alignment.
   Mixed-audio stem estimates, two microphones capturing one singer, or
   duplicated buses cannot serve as independent singer ground truth.
5. Run and review metrics *and* the synchronized owner-visible MP4 before
   considering any admission or production integration.

Example JSON manifest (replace placeholder fields with verified data):

```json
{
  "schema": "helix.native_mouth_audit_input.v1",
  "reference_basis": "independently_annotated",
  "mouth_map_basis": "verified_native_mouth_only",
  "channel_index_base": 0,
  "mouth_channels": {"lead": [0, 1], "harmony": [10, 11]},
  "fseq_sha256": "REPLACE_WITH_REAL_64_HEX_SHA256",
  "frame_ms": 50,
  "reference": [
    [false, false],
    [true, false],
    [false, true],
    [true, true]
  ]
}
```

The sample four frames are **illustrative**, not a real performance
reference. Actual manifest length must match the rendered frame count.

Run:

```bash
python -m tools.native_vocal_activity_bridge \
  --fseq /path/to/native.fseq \
  --manifest /path/to/independent_reference.json \
  --output /path/to/native_mouth_audit.json
```

Output includes exact per-state support/correct/error counts, individual
lead/harmony precision-recall ingredients and F1, false simultaneous singing,
and exact-frame match counts. Missing states are **not** counted as passes.
The audit deliberately reports external provenance claims as **not
independently verified by code**. Human review of source-label provenance,
mapping and visually rendered mouth geometry is still required.

## Existing native tooling and restrictions

Use `tools.quality.native.read_frames` for bounded FSEQ v1/v2 and
`tools.quality.native_stream.inspect_stream(selectors=...)` for shows
exceeding the small decoder budget. Sparse v2 addresses expand to the
full-width channel indexes; never compare packed offsets directly.
The streaming path requires numpy and the existing streaming dependencies.
The code reads the real FSEQ and never infers singer identity.

As of 2026-11-30 Drive contains isolated
`5.Rubidium_Stem_VOX LEAD.wav` and
`5.Rubidium_Stem_BGVOX.wav`, but reuse rights are not established by the
existing Stem_Licenses_for_Helix.txt inventory; do not publish their audio
or a public promotional video until the applicable permissions are verified.
AlbumDB Extraordinary is documented CC BY 4.0 for diagnostics with credits;
the exact selected source must still be independently labeled and validated.
3D-MARCo and Abletones Big Band are not cleared for commercial promotional
use under the currently documented restrictions.

The accompanying fast GitHub workflow tests synthetic native v1/v2, sparse
channels, false dual activation, eye exclusion, hash/frame alignment and
provenance rejection. Synthetic pass does **not** imply real-audio acceptance.

## Handoff

- Working PR: #288, stacked atop #287; do not merge without owner approval.
- Do not modify E07/E11 identity experiments, #284 harmony admission or
  production engine while separate agents own those scopes.
- Next: obtain verified native mouth-channel assignments and an independent
  per-frame source annotation for the same 3-second musical passage.
- Then run 3 s → 30 s → full song, inspect false dual/exclusive/silent frames,
  present before/after native MP4 and scorecards for owner approval.
- Do not label any unverified sample `PASS`.
