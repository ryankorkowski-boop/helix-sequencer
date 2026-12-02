# GP Heritage 256: 3D reconstruction and native review
 
Owner visual acceptance is not yet given. Working branch `feature/gp-heritage-3d`; starting milestone `b97278ce3a7ad728985d2be0278bf9e54f68b605`. Master coordination: [#272](https://github.com/ryankorkowski-boop/helix-sequencer/issues/272#issuecomment-7343606064). Helix engine verified separately at S07 `caf08ebf6b6c2cb43d815ba23804dedb998a3d65` (PR #292) on recovered integration; this branch does not merge or replace that engine.

## Physical/electrical provenance

- Authoritative root XML is byte-identical to the archived source-backup XML (SHA-256 `1f3b0abaae93429f96e52710e33067cb6b49214132428d30f428269e8d2e7c0b`). The original root layout and XSQ template remain untouched. Existing 256 model names, starts, and all 59 group definitions are preserved exactly. The template has several pre-existing aliases that do not match the current layout, including `Roof Top White C9s`; the new sequence starts from verified layout identities rather than arbitrarily guessing how to bind stale rows.
- Original `merRy christmas 4` at address 164 is oddly configured as one RGB node. That spans addresses 164–166 and would overlap two neighboring letter circuits. Reconstruction keeps name/address but corrects it to a single intensity circuit per the owner’s AC model; the mapping manifest flags the discrepancy. Original intensity placeholders using black are shown in neutral white for preview.
- Channels 133, 142, 151, 160 are retained inactive. All 32 generic addresses (225–256) are visible for research in `GP Reserved Addresses`, not given geometry or new cues. The existing `10_NOTES_MAIN` and `11_NOTES_MIRROR` labels refer to those addresses, not proof of ribbon-tree ownership. No ribbon channels are asserted. Center Blvd remains independently wired; the tiny pole is only a visual placeholder for its unverified physical fixture.
- The twelve perimeter trees are four, two, three, and three in LEFT_TREE, BLVD_LEFT, BLVD_RIGHT, and RIGHT_LINDEN respectively. Heights are 21–25 feet, trunk pitch is one foot, and each crown retains its compressed two-turn pitch/expansion through an additional half rotation. Each R/G/W Custom model keeps exactly one node ID repeated across its existing physical trees; no model-to-model wire links or added addresses. Shared-circuit trees cannot chase individually in hardware.
- House/garage/terrain and a ten-foot projection aperture are unpowered xLights Mesh scenery (separate from model rows). Building proportions, tree locations, arch yaw/depth, clockwise orientation of mega-tree sectors, flooding, beat sticks and visible architectural details are reconstruction estimates, not a survey. Mega tree at back right, 26 original circuits; four arches, eight independently driven sections each, no synthesized apex section. Nine line trees and four garage trees retain separate R/G/W circuits. Both familiar existing candy-cane banks use native single-intensity polylines.
- The HelixHelps owner supplied a portrait Wadena capture (720×1568; 198.2 seconds overall with playback UI). In a private workspace extracted 396 reference frames at two fps and reviewed points including 25, 31.5, 40.5, 49.5, 59.5, 67.5, 76.5, 94.5, 112.5, 126, 154, 160, 166, and 190 s. These support the raised rear/right mega tree, major roof/garage projections, main wreath, prominent left tree clusters, further right lights, and near/right vertical impact fixture. Many arch feet and landscaping are partly outside the shot or occluded. The owner specification and original electrical group order, not invented meter-precise footage measurements, underlie these placements. Source media, audio, and extracted frames are not copied to the repository.
- `xlights_networks.xml` is a **non-output preview controller**; there is no invented unit-to-dimmer controller assignment. Rebind to confirmed hardware before any physical test; do not treat this as a hardware commissioning file.

## Tested

- Focused geometry, source-template comparison and exporter determinism tests passed locally (6 tests). The push-time job exercises the same without any private footage.
- xLights 2026.21 rendered the four 3-second diagnostic XSQs. Expanded sparse FSEQ frames to the 256-address domain with omitted slots set to zero. Perimeter: 12 isolated switches; mega/arches: 58 intended channel events (32+26); candy: 46 channel events covering the two 16-key banks, chord and retrigger; placement: all 220 mapped active addresses in the dedicated layout diagnostic. Each decoded frame matched the intended channel set exactly. The placement diagnostic deliberately shows all mapped fixtures together; it is not a musical sequence.
- Ran Helix 27.3 on the exact original captured musical performance: a standalone 30-second review at original 39–69 seconds and the available 191-second performance portion at original 3–194 seconds. No synthetic audio, no copied legacy cue schedule, no purported original studio edit or source-qualified stems. Diagnostic local HPSS is explicitly not neural production separation; the music routing claims are pitch/rhythm-based, not certified vocalist/performer detection.
- S07 recognized one actual 16-key mirrored route. Reported 280 and 1,282 note-envelope effects respectively before rendering. Nested groups covering retired/unresolved circuits or blanket cane-bank geometry are not eligible for automatic GP sequencing. FSEQ confirmed zero mismatched mirrored activation in both musical reviews after shared-bank competitor suppression. The guard does not move or invent cue times and leaves the full original grouping intact in the show.
- Applied a GP-specific small budget to the engine's existing fill: at most 13 infrastructure circuits may retain their original dim gap fills, so the property remains readable without blanketing the sky/yard or individual notes. No external synthetic cue scheduler.
- Final native FSEQ results:

| Recording | Native duration | Frame count × address slots | Active channels median / maximum | Reserved channels activated | Mirror mismatches | ≥70% mapped channels rising on same frame |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Review excerpt | 30.0 s | 600 × 256 | 18 / 63 | 0 | 0 | 0 |
| Available captured performance | 191.0 s | 3820 × 256 | 18 / 83 | 0 | 0 | 0 |

## Reproduce

Build the native show scene with no private media:

```sh
python tools/gp_export_preview.py xlights_rgbeffects.xml /tmp/gp-show/xlights_rgbeffects.xml
python tools/gp_show_sequence.py template.xsq /tmp/gp-show/xlights_rgbeffects.xml /tmp/gp-show/diagnostic.xsq --diagnostic mega-arches
python -m pytest -q tests/test_gp_heritage_3d.py
```

Open the show folder in xLights; in Layout select the desired GP Viewpoint. The default 3D viewpoint can also be restored manually. Model viewscapes are numeric channel-independent camera poses; scenery OBJ/MTL must travel with the XML. Run the existing Helix engine, with owner-authorized audio stored locally (not a GitHub workflow upload):

```sh
python tools/gp_helix_runner.py --engine /path/to/integrated-s07 --audio /local/music.wav --show /tmp/gp-show --name GP-review
python tools/gp_audit_fseq.py /tmp/gp-show/GP-review.fseq
```

## Remaining checks and immediately executable next step

- Inspect actual xLights House Preview renders with the calibrated views, paying attention to arch ground positions, suspect ribbon identity, and shared-tree crown read. Model fixtures are editable; several exact dimensions and estate orientations cannot be established uniquely from the street recording alone.
- Private review at present: owner approval pending. Do not publish private original media or synchronized output using it; share directly through the authorized user-library destination. Public branch/workflow may contain programmatic geometry and measurement-only audit information, not the inspection footage, extracted audio, or unapproved replay.

## Owner correction: arch placement

The owner specified back and left from the street. The review geometry shifts all four arches 3 feet left and 16 feet deeper as an estimate for visual confirmation. All 32 active section positions moved together; widths, heights, yaw and section order did not change. Only the 32 selected models’ X and Z positions changed in the exported model attributes; all 256 identities/starts and group definitions were unchanged. Six focused tests passed and xLights 2026.21 matched every intended state in the 60-frame 58-cue arch/mega diagnostic; all reserved channels stayed off. Overhead native before/after views were inspected. Owner approval is pending.

## Opt-in native arch handoff review

Baseline engine `caf08ebf6b6c2cb43d815ba23804dedb998a3d65`; layout `2e50be583132bf26cd5c33760751ddcc10068b40`. The existing premium transition macro uses actual `arch_1`–`arch_4` pools and the normal sweep and placement functions. It requires exact legacy section order 1–4, 6–9; a missing bank disables the new path. This keeps it off the candy-cane arches that xLights also categorizes as Arches. In pre-chorus, chorus and bridge, it uses every second eligible bar, one 800 ms directional arch sweep at a time, reversing on the return. This adds no new timing engine, changes no layout assets, and remains opt-in.

From the engine checkout at the SHA above, apply [the review patch](gp-heritage-arch-handoffs.patch) with `git apply /path/to/gp-heritage-arch-handoffs.patch`; set `HELIX_GP_ARCH_HANDOFFS=1` for the existing GP runner. Confirm the checkout and patch together; the runner's engine SHA alone does not identify patched code. No release or merge.

Validation: 18 engine tests including opt-in, missing-bank, blackout, order and existing piano guards. Compared two xLights 2026.21 House Preview renders on the same full-song, private input and same camera, then cut 94–124 s. The native 2,538 × 256 outputs differ only on the arches. At channel brightness >24/255, per-arch activity rises from 145/48/43/49 to 183/87/79/80 frames over the full song, and 22/14/14/28 to 35/29/27/44 in the excerpt. All 32 sections used; zero retired or unresolved addresses, no 70%-yard simultaneous rise, identical 32 piano-channel sample bytes, unchanged 3,162 mirrored key-pairs. The after House Preview soundtrack aligned at four points (0 ms at 8 kHz correlation resolution), and the synchronized 30-second MP4 fully decoded. Video/audio stay in owner-only review; metrics are [reproducible evidence](gp-heritage-arch-handoffs-evidence.json).

Next: inspect the private comparison at normal brightness for owner acceptance. The directionality gain is specific to arches, not an overall brightness upgrade. Preserve the disabled default and exact owner-corrected layout while awaiting review.

## Footage-guided facade and yard revision

- Wreath and projection share the same centerline at the garage/main-roof break. The unaddressed screen stays `10 ft` wide behind the existing three-color wreath; no fixture aliases changed. Its three existing strings use separate concentric runs so inactive colors no longer obscure the active wreath, as confirmed on a decoded native facade frame.
- The upper `9 / 71 / 78` and lower `1 / 176 / 168` original white/red/green circuits now follow separate adjacent rake and eave strings. The existing icicles and separate office eave bank were preserved. Roof outlines and tree families were reviewed against several street-footage frames, notably 47 s, 65–78 s, 103–123 s, and 156–188 s. Camera motion and nighttime exposure prevent exact measurements.
- The four LEFT_TREE spirals moved eight feet farther left; boulevard centers were widened to roughly 16–21 feet on each side. The right linden group, megatree, all 32 active arch-model rows and all 32 unresolved rows remain identical. The footage supports a tighter four-cone cluster near the garage and a longer nine-cone line on the right frontage; exact footings are estimates.
- The owner confirmed a front-yard LED ribbon tree has 16 circuits. The scene contains a tapered, 16-section **unpowered** preview mesh at an estimated location, not a new model or address mapping. No generic or reserved circuits were assigned.
- Mount the existing 15 numbered stars along a single sagged cable from the main roof toward the left yard. Left-to-right order follows the source model X coordinates, which place Star 6 before Star 5. Put the 14 small flakes in two staggered rows over the first roof right of the wreath. The cable itself has no channel. The two oversized flakes, Bethlehem star, and megatree topper are separate original props.
- Eight geometry/export tests pass. The 3-second facade native render matches all 62 expected cues at 50 ms; it tests each roof color in isolation and all three together, plus the existing minis, stars and snowflakes. The same private full Helix XSQ yields **649,728 identical decoded channel bytes** in native xLights before and after the layout change; no new cues, wiring, or release changes. See [native channel evidence](gp-heritage-revised-geometry-evidence.json).

Reproduce the visual isolation check with `python tools/gp_show_sequence.py template.xsq /tmp/gp-show/xlights_rgbeffects.xml /tmp/gp-show/facade.xsq --diagnostic facade`. Reuse the same XSQ for a controlled geometry comparison. Next: owner confirms cable attachment points and shape/footing for the ribbon tree, then identify its 16 actual circuit addresses from controller records before powering it. Keep the source footage and synchronized deliverables private.

## Driveway placement and roof color cues

**Geometry:** the owner corrected the LED ribbon tree to the left yard and candy canes to the driveway. The ribbon remains a 16-section unpowered mesh at a provisional footprint. Both 16-cane banks now follow the driveway edge with matching mirror depth and crooks facing in, preserving numeric/circuit order. The arch geometry, 256 source addresses, and original model groups were not touched. Footing and spacing are visual estimates, not a site survey.

**Roof cause and change:** decoded the previous native sequence: its two white roof circuits were 255/255 in all 2,538 frames. The generated generic bed is converted to solid ON by AC compatibility. The GP wrapper removes only those two bed rows when `--roof-colors` is set. The opt-in engine review patch uses the existing transition macro, normal effect placement and detected bar/section boundaries. Red/green phrases alternate between the two roofs; white only punctuates chorus arrivals. No video recolor, new channel assignments, or change to the default. The actual controller address lists are unchanged: upper W/R/G 9/71/78, lower 1/176/168.

**Reproduce:** from the clean engine checkout at `caf08ebf6b6c2cb43d815ba23804dedb998a3d65`, apply `docs/gp-heritage-arch-handoffs.patch` first, then `docs/gp-heritage-roof-colors.patch`. Set `HELIX_GP_ARCH_HANDOFFS=1` and use the GP repo's runner with `--roof-colors` on a locally authorized track. Enable nothing on main. The engine SHA alone does not identify a patched run.

**Verified:** 9 layout tests and 11 engine/piano tests passed; native 60-frame facade diagnostic matched all 94 cues. Fresh full-song xLights 2,538 × 256 output: 0 retired/unresolved activations, 0 broad ≥70%-yard rises, and no change to piano channel samples (3,162 mirrored active pairs). At threshold 24/255, white roof time was 126.9 s each before and 2.75/2.0 s after; all four red/green circuits saw 19–33 s each. The rerun re-evaluates other effect placement against new spatial inputs, so non-roof sample bytes were not claimed identical. [Decoded evidence](gp-heritage-driveway-roof-evidence.json).

**Remaining:** owner visual review of roof timing and exact cane/ribbon footings; do not address the ribbon fixture until a real 16-channel map is identified. Keep media private. No merge/release.

## Readable arches, ribbon expansion, and Nutrocker frame check

- Original Nutrocker: analyzed all 6,153 decoded frames and manually inspected 18 consecutive frames in each of four marked windows. At recording 45.407–45.764 s, separate arch sections become readable arcs; many other elements retreat while the arches remain bright. At 76.489–76.551 s a garage-floor accent changes independently of the right lawn. At 116.827–117.295 s roof color layers change separately from the red right lawn. Use this as behavioral evidence, not a copied timeline.
- Saved [LMS reference analysis](WADENA_NUTROCKER_REAL_WORLD_MAP.md) lists 32 cane circuits in two original banks, independent roof colors, separate roof/garage snowflake accents, and a sectional megatree. The 197.993 s private recording is not verified to align with the 246.93 s professional LMS. No raw historical cues, absolute sync, or inferred clock scaling. The canonical XML binds the large wreath to 6/26/27, and the saved LMS notes mention N and S three-color wreath families, not a verified 24-circuit map. No wreath addresses changed.
- Root issue in the rejected song render: programmed arch onsets were present but xLights-compatible effect selection substituted `Shimmer` for nominal `On`, cutting the held arc into little flashes. The opt-in transition macro now keeps arch and ribbon paths as sustained single-color On, with staggered neighbor overlap, existing bars, one arch featured at a time, and no retired apex circuit. Existing roofs retain section-limited white. The driveway view gives depth to the two 16-cane rows; addresses and mirror order are unchanged.
- Requested ribbon expansion is **optional**: `python tools/gp_export_preview.py xlights_rgbeffects.xml /tmp/gp-show/xlights_rgbeffects.xml --preview-ribbon`. It adds 16 review channels 257–272 to an xLights-only null controller, never consumes original unresolved 225–256, and never claims historical wiring. The default show still has exactly 256 positions. The separately editable unpowered support mesh stays visible for layout review. New LEDs follow existing macro/bar timing when the expanded bank is present and the review roof-color option is enabled.
- From clean S07 `caf08ebf`, apply the prior arch handoff and roof color review patches, in that order, then [gp-heritage-readable-arches.patch](gp-heritage-readable-arches.patch). Use the GP runner with `HELIX_GP_ARCH_HANDOFFS=1` and `--roof-colors`. Do not merge or set a new production default.
- Native 2026.21 tests: 10 layout tests and 11 engine tests. Layout diagnostic 126/126 cues; ribbon isolation/walk 32/32 cues. Song: 2,538 × 272 decoded slots, all 16 new ribbon circuits active, no retired or unresolved addresses lit, identical piano bytes. Per-arch frames with three adjacent sections simultaneously on: 5/3/4/2 became 92/85/84/71. The full XSQ On-effects audit found zero dark sample slots in 840 tested arch and 826 tested ribbon interiors (boundary frames excluded). [Machine-readable results](gp-heritage-arch-ribbon-evidence.json). Keep footage and synchronized audio/video private.
- Next: owner visual review and verify the 24-channel wreath against a real hardware reference before allocating any wreath addresses.

Visual refinement: moved the estimated ribbon footing slightly left and toward the street so the large boulevard tree doesn't obscure it in the chosen review view. This is a placement estimate, not a new wiring or sequencing decision.
