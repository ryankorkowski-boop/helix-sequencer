# HELIX MASTER TODO & AGENT HANDOFF LEDGER

> Canonical project roadmap and cross-agent handoff layer.

## Current mission
Build Helix into a reliable AI-assisted xLights auto-sequencer while preserving deterministic sequencing, verified artifacts, and cumulative behavior.

## Beta roadmap baseline status

This repo is currently in the beta-safety phase described by `ROADMAP_BETA_TODO.md`.

- [x] Phase 0 guidance is in place: beta roadmap, safety baseline, and support/data-use policy are documented.
- [x] Core beta docs are linked from the README and are available under `docs/`.
- [x] Agent task index is aligned with the roadmap and points to the current next tasks.
- [x] Sample beta tester feedback checklist exists and is documented for testers.
- [ ] Continue with Phase 0/1 execution in the exact order called out by the roadmap before moving into engine-facing refactors.
- [ ] Keep this ledger updated as each beta phase completes.

## Current priority
The current repo priority is the beta-readiness sequence defined in `ROADMAP_BETA_TODO.md`:

1. Add/maintain `TASKS.md` pointing to the beta roadmap.
2. Maintain `docs/SUPPORT_MATRIX.md` and `docs/BETA_POLICY.md`.
3. Normalize dependencies and CI with `requirements-dev.txt`.
4. Add repo-safe smoke fixtures and structural validation.
5. Add run manifest/output safety behavior.
6. Add GUI beta mode + dry-check behavior.
7. Add beta tester docs and issue templates.
8. Add Windows packaging smoke coverage.
9. Only then begin engine facade/extraction work.

## Drummer / band current state
- [x] Canonical nine-component drummer contract documented.
- [x] Runtime drummer state model changed to nine integrated hit components.
- [x] Structure catalog changed to nine drummer sequencing components.
- [x] XML exporter no longer emits the legacy `line0="1-4"` placeholder for drummer components.
- [x] Pose geometry spec now defines nine component composites with embedded contacting-stick geometry.
- [~] xLights model exporter still needs to emit the new component composites as the nine canonical sequencing submodels.
- [~] Drum detector uses HPSS/percussive onset analysis plus spectral features.
- [x] Classification now rejects high harmonic-contamination candidates when unsupported and suppresses ambiguous low-margin classifications into `drum_bus`.
- [ ] Add per-event source/stem provenance to rendered XSQ debug metadata.
- [ ] Validate detector against real-song audio and quantify false positives.
- [ ] Generate real-song XSQ.
- [ ] Render full-song MP4 with audio.
- [ ] Human visual review of rendered drummer timing.

## Canonical drummer components
1. `HX_SNOWMAN_DRUMMER_KICK` = KICK + KICK_RIM
2. `HX_SNOWMAN_DRUMMER_SNARE` = SNARE + SNARE_RIM + SNARE_CONTACT_STICK
3. `HX_SNOWMAN_DRUMMER_TOM_1` = TOM_1 + TOM_1_CONTACT_STICK
4. `HX_SNOWMAN_DRUMMER_TOM_2` = TOM_2 + TOM_2_CONTACT_STICK
5. `HX_SNOWMAN_DRUMMER_TOM_3` = TOM_3 + TOM_3_CONTACT_STICK
6. `HX_SNOWMAN_DRUMMER_TOM_4` = TOM_4 + TOM_4_CONTACT_STICK
7. `HX_SNOWMAN_DRUMMER_HI_HAT` = HI_HAT + HIHAT_CONTACT_STICK
8. `HX_SNOWMAN_DRUMMER_CYMBAL_LEFT` = CYMBAL_LEFT + CYMBAL_LEFT_CONTACT_STICK
9. `HX_SNOWMAN_DRUMMER_CYMBAL_RIGHT` = CYMBAL_RIGHT + CYMBAL_RIGHT_CONTACT_STICK

**Physical rule:** the contacting stick is part of the corresponding hit component. There are no independent stick sequencing channels. Kick has no stick.

## Detection architecture
**audio → HPSS/percussive isolation → onset candidates → spectral/transient features → confidence-gated drum classification → nine-component mapper → XSQ**

## Ground-truth regression oracle
A prior drummer render was explicitly identified by the user as having the **correct drummer logic** and must be preserved as the behavioral reference while the implementation is upgraded.

- Known-good commit: `b27e8d77a63027ed32bcf6851dcff3925472c155`.
- Prior successful artifact lineage: **Helix Full Current 256 + Drummer**; published workflow run `35486153096` was previously identified as the MP4-producing run.
- The repository's dedicated ground-truth workflow at that point exercised the real V3 drummer submodels and generated deterministic audio/XSQ/preview artifacts.
- Current nine-component geometry remains authoritative for the new implementation: four tom zones and contacting-stick geometry integrated into the hit component.

**Rule:** do not discard or rewrite the behavior that made the prior render correct. New detection/mapping logic must be compared against the prior oracle before being accepted.

## Verification gate
**audio → detected events → mapped components → XSQ → full-song MP4 with real audio → compare against prior correct drummer render → human visual review**

Do not mark complete from unit tests alone.

## Change Ledger

### 2026-11-26 — Beta 1.4 packages the depth sweep for Windows and Android
**Agent:** Grok
**Branch:** `feature/restructure-core`

**Goal:** Ship the section planner, spatial chase, birdsong default, and depth-sweep row grouping in the Windows portable zip and Android APK, labeled Beta 1.4.

**Changed files/modules:**
- `core/helix_version.py` is `1.4.0-beta`, version code 10.
- Android `versionName`, window title strings, Windows version resource, changelog, and portable readme.
- `.github/workflows/beta-v1.4-packages.yml` builds `Helix-Windows-Beta-v1.4.zip` and `Helix-Android-Beta-v1.4.apk`.
- The 1.3 workflow no longer rebuilds when the engine changes, so it does not fail the new version check.

**Intentionally preserved behavior:** Package shape matches Beta 1.3: one-folder `Helix.exe` plus `HelixCLI.exe`, and a debug Chaquopy APK. Palette index behavior is still gated by the palette smoke. Release signing is still the owner's keystore.

**New behavior:** User-visible version is Beta 1.4. The packaged engine includes `depth_sweep` and the v27 section budget.

**Tests/evidence:** `tests/test_helix_version.py` and `tests/test_spatial_scene.py`. The package workflow checks the CLI prints `1.4.0-beta` and that the APK engine zip contains `depth_sweep`.

**Limitations:** This sandbox cannot cross-compile `Helix.exe` or assemble the APK. The artifacts come from the GitHub workflow on `feature/restructure-core`.

**Deferred work:** A signed release APK.

**Regression risks:** Installing over Beta 1.3 uses versionCode 10, so Android should treat it as an upgrade of the same application id. The debug certificate is unchanged, so an existing debug install should update in place.

### 2026-11-26 — Depth-sweep rows follow gaps, not a fixed 4% band
**Agent:** Grok
**Branch:** `feature/restructure-core` working tree

**Goal:** Keep a physical row on one delay, and still let an even depth ramp travel.

**Changed files/modules:**
- `core/spatial_scene.py` (`_row_gap_threshold`, `_depth_layer_ids`, `depth_sweep`)
- `tests/test_spatial_scene.py`

**Intentionally preserved behavior:** Delay and weight still come from the layer index. Front-to-back order, reverse, and the flat-layout fallback are unchanged. The chase still calls `depth_sweep` for prechorus and bridge only.

**New behavior:** Consecutive depth gaps are split with a 1D threshold when a large aisle is distinct from in-row jitter. Gaps under 1.2% of the span stay in the current row. An even ramp, which has no large aisle, still advances one layer per step.

**Tests/evidence:** `tests/test_spatial_scene.py` covers a noisy two-row yard and an even five-step ramp, plus the earlier delay, reverse, and shared-layer cases.

**Limitations:** The split is on normalized depth of the models passed in, not on raw world units. A slice that contains only one row will not invent extra rows.

**Deferred work:** None for this grouping rule.

**Regression risks:** Yards whose row spacing is almost the same as their in-row scatter can stay one layer or split too finely. The 2x gap test is the guard.

### 2026-11-26 — Depth sweep travels on Z instead of a shared onset
**Agent:** Grok
**Branch:** `feature/restructure-core` working tree

**Goal:** Make a build move front to back through the yard instead of lighting every model on the beat.

**Changed files/modules:**
- `core/spatial_scene.py` adds `depth_sweep`.
- `core/effect_engine.py` uses it for prechorus and bridge spatial chases.
- `tests/test_spatial_scene.py`.

**Intentionally preserved behavior:** Verse, chorus, intro, and outro chases stay on the existing path. `directional_wave` and `path_travel` are unchanged. A 2D layout still falls back to height, matching the depth-sweep route.

**New behavior:** Hits are ordered on Z (or Y when the layout is flat). Props in the same depth layer share a delay. Later layers arrive later and lose weight by `hop_decay`. A build beat sweeps only a short slice of that order, and the slice advances on the next beat. A falling pitch reverses the sweep.

**Tests/evidence:** `tests/test_spatial_scene.py` covers delay, reverse, shared layers, and the flat-layout fallback.

**Limitations:** The sweep runs only when a spatial scene exists and the section is prechorus or bridge. It does not yet shorten travel from measured section loudness, only from spatial awareness.

**Deferred work:** Chorus radial burst from the hero, and binding pitch to height.

**Regression risks:** Prechorus and bridge chases are no longer left-to-right waves. A layout with bad Z values will sweep in the wrong direction.

### 2026-11-26 — Section plans, 3D chase, birdsong, no whole-yard beat pulse
**Agent:** Grok
**Branch:** `feature/restructure-core` working tree

**Goal:** Keep 3D spatial routing, birdsong, and verse/build/chorus planning on by default, and stop every model from hitting the beat together.

**Changed files/modules:**
- `core/effect_engine.py`
- `core/orchestration_balance.py`
- `core/youtube_show_scorer.py`
- `tests/test_orchestration_balance.py`

**Intentionally preserved behavior:** Older profiles (through v23) still use their existing whole-group color hits. hardKor still disables birdsong. `--no-birdsong`, `--spatial-awareness 0`, and `--chase-style none` still turn the new defaults off. Small layouts still cap a section at 5 families.

**New behavior:** With a layout file, spatial awareness defaults to 0.85 and the chase style to `wave`, so the 3D scene orders the chase. Birdsong defaults on. v24–v27 take bass, vocals, and keyboard routes from `intentional_scene_blueprint` (verse, prechorus/build, chorus) and light one model on the route instead of the cluster. Green VU walks at most three spatially ordered models. All-red, all-green, all-white, house, and garage no longer pulse together on those profiles. Large layouts may light more than five families; support lanes stay on the focal family plus one companion.

**Tests/evidence:** `tests/test_orchestration_balance.py`, `tests/test_youtube_show_scorer.py`.

**Limitations:** The effects orchestrator still builds its own equal-length intro/verse/build/chorus/finale graph before the engine runs. The engine now follows detected section labels rather than that graph's timestamps.

**Deferred work:** Feeding detected section times back into the orchestrator seed graph.

**Regression risks:** v27 sequences will be much less dense. Keyboard support lanes are off for v24–v27. Spatial chase adds staggered hits whenever a layout file is present.

### 2026-11-13 — Beta 1.3 packages the palette fix for Windows and Android
**Agent:** Cursor cloud agent
**Branch:** `cursor/beta-1-3-release-1aae`

**Goal:** Ship the white-output fix from pull request #218 in the Windows portable zip and Android APK testers install, labeled Beta 1.3.

**Changed files/modules:**
- Merged #218 (`core/effect_engine.py`, `tests/test_palette_not_white.py`).
- `core/helix_version.py`, desktop title/About, CLI `--version`, Android `versionName` `1.3.0-beta` / versionCode 9, and the Windows version resource.
- Restored the November Drive packaging shape: `windows_portable.spec` one-folder zip and the Chaquopy `android/` debug project, with `.github/workflows/beta-v1.3-packages.yml`.
- `tools/palette_smoke.py` generates a synthetic sequence and fails if effects still resolve to a white-only palette.

**Intentionally preserved behavior:** Effect choice, timing, and model targeting from the merged default branch. A template palette that already enables a chromatic color is left unchanged. Release signing still requires the owner's keystore; the handoff APK stays the debug build testers already install. Layouts that are not on this branch were dropped from the Android sample list.

**New behavior:** User-visible version is Beta 1.3. Packaged effects point at section palette rows instead of a white-only palette 0.

**Tests/evidence:** `tests/test_palette_not_white.py` and `tests/test_helix_version.py`. Full suite: 916 passed, 19 failed, 5 skipped, 1 xfailed, 1 collection error in `tests/test_drum_mapping.py`. The 19 failures are the pre-existing band, drummer, preview-mux, and xsq-validation tests. A local synthetic-tone sequence wrote 2128 named effects, none on a white-only palette, across palette indexes 3–8. Packaged Windows and Android evidence is produced by `.github/workflows/beta-v1.3-packages.yml`.

**Limitations:** The historical `windows-portable.yml` and `android-offline.yml` files are not on this branch, so the new workflow rebuilds that package shape without the emulator matrix or release keystore. The cloud agent token cannot call `workflow_dispatch` (Actions permission denied), so the workflow also starts on a push that changes the packaging files. Run 43430925127 failed in the workflow, not the engine: the smoke command passed a bare `--` that argparse rejected, and `android-actions/setup-android@v3` asked sdkmanager for the removed `tools` package. Android code that depended on `core.band_visibility`, `core.output_provenance`, and later-only CLI flags is skipped when those modules are absent. The separate palette-variety pull request is not included.

**Deferred work:** Production Android signing (`HELIX_ANDROID_KEYSTORE`, `HELIX_ANDROID_STORE_PASSWORD`, `HELIX_ANDROID_KEY_ALIAS`, `HELIX_ANDROID_KEY_PASSWORD`) and the API 30/36 emulator matrix from `android-offline.yml`.

**Regression risks:** Desktop About/title text moved the layout-preset row down one. Android LOR runs use AC-safe effects without the later source-LMS binder.

### 2026-11-13 — Default sequences no longer collapse to a white-only palette
**Agent:** Cursor cloud agent
**Branch:** `cursor/rich-palettes-f36b`

**Goal:** Master-profile output should use multiple hues, change color with the song section, and reserve white for accent effects.

**Changed files/modules:**
- `core/effect_engine.py` replaces a white-only template palette (including palette index `0`) before effects are written, on both `add_model` and the all-models showcase path.
- The polish pass no longer copies a white-only template palette back onto effects near section boundaries.
- `tests/test_palette_not_white.py` fails if that path returns palette `0` or any white-only palette again.

**Intentionally preserved behavior:** A template palette that already enables a chromatic color is left unchanged. Effect choice, timing, and model targeting are unchanged. `palette_mode=template` still starts from the template palette.

**New behavior:** When the resolved palette enables only near-white, Helix appends a ColorPalettes row of section hues and sets the effect palette to that index. xLights ignores an inline palette string and falls back to palette 0, so an index is required. Twinkle, Shimmer, Strobe, Snowflake, and Sparkle also check a white accent. Other effects do not.

**Tests/evidence:** `tests/test_palette_not_white.py` (4 passed) plus `tests/test_palette_discipline.py` (8 passed). Full suite: 914 passed, 19 failed, 5 skipped, 1 xfailed, 1 collection error in `tests/test_drum_mapping.py`. The 19 failures are pre-existing band, drummer, preview-mux, and xsq-validation tests. Imageio is installed in this environment, so the previously cited 24 imageio failures are not all present. Before the change, real xLights 2026.19 FSEQ renders averaged 91.1% near-white lit RGB pixel-frames across 22 layout/song pairs. After the index fix the same metric is 0.040% (highest pair 0.169% on wow_spinners / north_pole_overdrive). AC layouts have no multi-pixel RGB nodes, so they stay out of that metric; their visible color is still the model color times intensity. An isolated probe rendered palette index 0 red and an inline blue string red as well, confirming xLights discards the inline string.

**Limitations:** Color still follows song sections already detected by Helix. A song that stays in one section keeps one hue family, with the lead color rotating per effect. Single-channel AC props are not recolored by this change.

**Deferred work:** None for this item. V01-NPO-ALL16 and V06-CLF-WOW12 were re-rendered from the new FSEQ files.

**Regression risks:** Sequences whose template palette 0 was intentionally white-only will now gain color. That is the requested change. The sequence gains extra ColorPalette rows.

### 2026-10-02 — Beta tester feedback checklist documented
**Agent:** GitHub Copilot
**Branch:** `feature/restructure-core`

**Recorded:**
- Added a repo-safe beta tester feedback checklist document for single-run evidence collection.
- Linked the checklist from the root README so testers can find it from the main entrypoint.
- Kept the checklist focused on privacy-safe, local-only evidence collection without requiring private asset disclosure.

**Limitations:**
- This is a documentation gate only; it does not claim xLights import success or visual quality.
- The beta roadmap still requires run manifest, GUI, and packaging safety work before broader beta claims.

### 2026-10-02 — Beta roadmap baseline alignment
**Agent:** GitHub Copilot
**Branch:** `feature/restructure-core`

**Recorded:**
- Restored the task index to the beta-roadmap-first workflow required by `ROADMAP_BETA_TODO.md`.
- Added a repo-level beta baseline status note to this ledger so the project continues in the intended order.
- Preserved the active drummer work while making the higher-priority beta safety work explicit.

**Limitations:**
- This does not replace the deeper engineering work required for drum detection or xLights import validation.
- Beta-safety milestones must still be executed in order before engine refactor work begins.

### 2026-09-30 — Ground-truth regression oracle locked
**Agent:** ChatGPT/GitHub
**Branch:** `feature/restructure-core`

**Recorded:**
- Prior known-good drummer behavior is anchored to commit `b27e8d77a63027ed32bcf6851dcff3925472c155`.
- The historical 8-submodel V3 workflow is retained as a behavioral regression reference while the physical model evolves to nine components.

### 2026-09-30 — Confidence-gated drum classification
**Agent:** ChatGPT/GitHub
**Branch:** `feature/restructure-core`
**Commit:** `b8e7f8fa5ab5044c774b3ca482711b47b89fb61c`

**Changed:** `audio/drum_classification.py`
- Added harmonic-contamination gating using the existing percussive/harmonic ratio.
- Added a minimum score-margin requirement between the best and runner-up drum classes.
- Ambiguous or weak events now become `drum_bus` instead of being confidently misclassified.

**Preserved:** existing kick/snare/tom/hat/cymbal feature scoring and six-stream event schema.

**Not yet verified:** real-song false-positive rate, XSQ output, and MP4 behavior.

### 2026-09-30 — Nine-component drummer geometry spec
**Agent:** ChatGPT/GitHub
**Branch:** `feature/restructure-core`

**Changed:** `fixtures/band_geometry/drummer_v3_pose_spec.json`
- Four distinct tom zones and nine canonical hit composites.
- Contacting sticks are embedded in snare/tom/hi-hat/cymbal components.

**Known limitation:** xmodel exporter still needs to make the nine composites the canonical sequencing submodels.

## Next actions
1. Preserve the prior known-good drummer behavior as the regression baseline.
2. Reconcile xLights drummer geometry with the nine canonical composites.
3. Add event provenance/debug output.
4. Run detector on the repository's real song and inspect event counts by class/confidence.
5. Generate full-song XSQ.
6. Render full-song MP4 with real audio.
7. Compare rendered component flashes to actual audible drum events and the prior known-good render.
8. Iterate only on measured false positives/false negatives.

### GP Heritage 256 reconstruction and native review
- [x] Owner placement correction: move the row of four arches 3 feet left and 16 feet farther from the street in the review geometry. Only 32 active arch model positions changed; widths, directions, eight-section order, all 256 channel identities and all groups are unchanged. Six layout tests passed; native 60-frame arch/mega diagnostic matched 58 planned channel events. Exact measured offsets remain open to owner visual review.
- [x] Preserve the 256 address identities and 59 original group definitions; archive-only source XML and template unchanged. Explicitly resolve source RGB overlap at address 164 as one AC intensity circuit; keep four retired arches and 32 unidentified addresses silent.
- [x] Build 12 owner-defined spiral trees, 26-circuit back-right megatree, four 8-section arches, two mirrored candy-cane banks, residential geometry, independent AC colors, and zero-channel scenery. Native positive/negative channel audits for 3-second diagnostics and 30/191-second existing Helix runs passed.
- [ ] Owner to review actual placement and Native House Preview MP4s. Obscured arch placement, BLVD_CENTER appearance, original LED ribbon address binding, and undisclosed physical controller outputs remain unverified. Full handoff and reproduction: [GP Heritage 3D](docs/GP_HERITAGE_3D_HANDOFF.md).
- [x] GP arch choreography follow-up on the recovered engine: opt-in eight-section bar-aligned handoffs through the current transition macro. Native full-song A/B: all non-arch samples identical; all retired/unresolved circuits silent; zero broad rises and mirrored mismatch. [Patch, test notes, and next step](docs/GP_HERITAGE_3D_HANDOFF.md#opt-in-native-arch-handoff-review); approval remains open, no integration merge.
- [x] GP footage/owner revision: center the projection wreath at the roof break; position independent white/red/green strings on both roofs and move the existing stars and snowflakes to the left cable and right roof respectively. Widen boulevard spacing, refine both mini-tree families, and show an unpowered 16-section ribbon-tree proxy. All 256 existing addresses, model groups, and arch models are preserved. See [geometry review and next steps](docs/GP_HERITAGE_3D_HANDOFF.md#footage-guided-facade-and-yard-revision).
- [x] Native preview check: separated the three wreath strings visually so inactive colors no longer hide an active outline; controller output unchanged. See the facade handoff above.
- [x] GP owner driveway correction: left-side unpowered ribbon proxy, mirrored banks on the actual drive, and opt-in section-timed red/green roof phrasing in place of the AC white bed. Native checks validate exact piano output and support inspection of the actual sequence. [Handoff and evidence](docs/GP_HERITAGE_3D_HANDOFF.md#driveway-placement-and-roof-color-cues); owner review still pending.
- [x] GP visual regression: restored readable adjacent arch movement; verified 16 canes on each driveway edge and built an optional separate 16-circuit ribbon preview at 257–272. Canonical legacy addresses remain unchanged. See [verification and Nutrocker handoff](docs/GP_HERITAGE_3D_HANDOFF.md#readable-arches-ribbon-expansion-and-nutrocker-frame-check). Owner review remains open.
- [x] Separated the ribbon tree visually from the near boulevard tree in the street review angle; all addresses and cues retained.
- [x] Readable GP cane profiles, phrase-based red/green large wreath, and sustained ribbon tree holds: verified in xLights frames of the actual music run. Legacy output addresses and mirrored piano unchanged. [Review notes](docs/GP_HERITAGE_3D_HANDOFF.md#cane-silhouette-and-music-run-color-visibility); owner geometry acceptance still pending.
