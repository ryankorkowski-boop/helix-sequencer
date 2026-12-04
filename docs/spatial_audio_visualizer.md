# Spatial audio visualizer (opt-in)

Status: experimental, **off by default**. With the flag unset the sequencer never
imports the visualizer and the XSQ is byte-identical to the default path.

The visualizer adds audio-reactive layers aimed at helixes, pixel trees,
matrices and other 3-D props. It uses its own mel-band analysis and the layout's
3-D coordinates, then writes native xLights effects driven by custom value
curves.

## Enable it

```bash
HELIX_SPATIAL_VIZ=1 python main.py --profile v27.3 -- \
  --template template.xsq --audio "song.mp3" \
  --layout-file path/to/xlights_rgbeffects.xml --single --output-dir out --variants 1 --no-prompt
```

A layout file is required, because targets and coordinates come from it.
Next to the XSQ the run writes `<song>,<version>.spatial_viz.json` with the
feature summary, targets, effect counts, the start budget and a flash proxy.

| Variable | Default | Meaning |
| --- | --- | --- |
| `HELIX_SPATIAL_VIZ` | unset (off) | `1`/`true`/`yes`/`on` turns the visualizer on |
| `HELIX_SPATIAL_VIZ_MODES` | `spectrum,dna,bloom,sparkle,hue` | comma list; `hue` switches colour from section hues to chroma/frequency hue |
| `HELIX_SPATIAL_VIZ_LAYER` | `split` | `split`: accent and motion above the show, bed below it; `top`: all above; `bottom`: all below |
| `HELIX_SPATIAL_VIZ_CONFIG` | unset | JSON file overriding any `helix_viz.config.SpatialVizConfig` field (for example `segment_s`, `max_start_fraction`, `bloom_reach`) |

## What it does

### 1. Audio features (`audio/mel_features.py`)

* A triangular, overlapping mel filterbank in the style of Lawson's `melbank.py`
  and LedFx. The default is six named bands (sub-bass 20–60 Hz, bass 60–250,
  low-mid 250–500, mid 500–2k, high-mid 2–4k and treble 4–16k), with each
  triangle peaking at the geometric centre of its range. With
  `MelFeatureConfig(n_bands=N)` you get N mel-spaced bands instead.
* Per-band attack/release EMA (Lawson `ExpFilter`). The defaults are a 20 ms
  attack and 220 ms release at about 40 fps. Gaussian smoothing over the band
  axis is optional (`band_sigma`).
* Onset novelty is spectral flux on a 32-band log-mel bank. It uses a short
  1024-sample window, so timing stays within one frame. Onsets need to pass an
  adaptive moving-median threshold and a minimum gap.
* Coarse section labels (`break`, `verse`, `build`, `chorus`) come from 4 s
  block energy and onset density. A beat grid comes from the flux curve.
* An optional 12-bin chromagram supplies harmonic hue.
* Pure numpy for the analysis, with librosa used only for loading and beat
  tracking. Results are deterministic and cached by audio SHA-256 plus config in
  `build/audio_analysis_cache/mel_features/`. A cached load reproduces a fresh
  computation exactly.

### 2. Spatial primitives (`helix_spatial/audio_mapping.py`)

`coords_from_points` normalizes points to height, radius and angle around a
vertical axis, path position and distance from an origin (base-centre by
default). The primitives built on it, all returning 0..1 per point, are:

* `height_mapped_spectrum`: lows at the base and highs at the tips, in
  `energy` or stacked `meter` mode, with optional `spatial_smooth` along height.
* `helix_phase_wave`: a DNA/spiral wave travelling along the strand. Two
  strands sit π apart, and the pixel angle is added so it follows the wrap.
* `radial_bloom` and `distance_wave`: expanding rings from an origin, fading
  with time, and their superposition over accent events.
* `frequency_to_hue` (band centroid: bass is red, treble is violet),
  `chroma_to_hue` (circle of fifths) and `hsv_to_rgb`.

### 3. Visualizers written to the XSQ (`helix_viz/`)

An XSQ cannot carry arbitrary per-pixel data. Each visualizer therefore samples
the spatial field at the model level (each target's normalized height, distance
and path position in the scene) and uses the closest native effect for
structure inside the model, animated by custom value curves:

| Lane | Layer | Scene level | In-model effect |
| --- | --- | --- | --- |
| spectrum | bed | low bands on low props, highs on high props | tall models (tree, helix, matrix): `Color Wash` over a 4-colour palette, its brightness driven by the stacked mel meter (local contrast, delayed by distance so the trees ripple instead of rising together). Others: `On`, its brightness driven by the band at the prop's height (slow attack/release, capped at `bed_max`). Both levels ride on the palette's `C_VALUECURVE_Brightness` |
| dna | motion | per-target segment phase | `Spirals`: a 2-colour palette gives two strands, with a `Spirals_Thickness` value curve on low-band energy and one turn per bar. Helix models run it in every section but breaks, plain trees only in builds and choruses |
| sparkle | motion | chorus only, staggered left to right | `Twinkle` with a `Twinkle_Count` value curve on treble energy |
| bloom | accent | distance wave from a focal point (centre base, left or right), start = arrival time | `Shockwave` from the base on tall models, an `On` fade elsewhere |
| hue | – | chroma (or band centroid) per segment, quantized to 1/24 | palette colours |

Targets are root RGB pixel models that have a sequence row. Singer, drummer,
piano, guitar and bass characters, plus snowman face and mouth props, are
excluded so the band keeps its own choreography.

### 4. Composition and restraint (`helix_viz/composition.py`)

* The layer stack is bed (spectrum), then motion (DNA and sparkle), then accent
  (bloom).
* Section intensity is break 0.35, verse 0.6, build ramping from 0.6 to 1.0,
  and chorus 1.0. Accents keep a minimum gap per section (verse 3 s, build
  1.5 s, chorus 1 s, none in a break).
* **Whole-layout start budget**, following the #212 flash cap. The budget is
  seeded with the effect starts the existing show already has in each 500 ms
  window. A window may then reach at most 25% of all sequenced model rows when
  the show's starts and the viz starts are added together. On top of that, viz
  effects alone may start on at most 22% of the layout's root models per
  window, and accents on at most 10%. The strongest hits win and sparkle is
  delayed rather than dropped. Bed and DNA segments are 8 s long, staggered by
  each model's left-to-right position and snapped to beats. A boundary that
  would land in a full window moves to a later beat, up to 2 s, so the layout
  never restarts at once. The bed fades in left to right during the first few
  seconds.
* The sidecar reports `viz_start_burst`: the share of 500 ms windows in which
  more than 25% of models start a viz effect (the XSQ flash proxy).

## Preview without xLights

```bash
python tools/spatial_viz_preview.py --synthetic --out preview/
python tools/spatial_viz_preview.py --audio "song.mp3" --start 60 --duration 3 --frames 10 \
    --layout path/to/xlights_rgbeffects.xml --out preview/
```

This writes `<name>_bands.png`, a mel heatmap with flux, threshold, onsets and
sections, and `<name>_frames.png`, a frame strip of the per-pixel fields on a
synthetic DNA helix, a cone tree, a 32x16 matrix and, optionally, the layout's
model centres.

## Tests

```bash
python -m pytest -q tests/test_spatial_audio_viz.py
```

## xLights render findings (2026-12-03 A/B render)

A real render (stock xLights 2026.18 headless, panel 10, Tinsel Tornado) showed
two mechanisms that do not work in this xLights build, so the visualizer now
avoids them:

* `On_Transparency` is ignored when the effect is the only thing rendering on a
  model (no layer below to blend onto), so the old bed was a constant
  full-brightness wash. The level now rides on the palette's
  `C_VALUECURVE_Brightness` (0..400 scale, 100 = normal), which renders on any
  layer.
* `Fill` renders at 100% whatever `Fill_Position` is (slider or value curve),
  so the tree meter never moved. Tall models now use `Colour Wash` and the
  brightness curve.
* Whole-song normalised mel levels sit high and flat in a dense mix, so the
  curves barely moved. `local_contrast()` (rolling min/max, a Lawson-style gain
  follower) restores phrase- and beat-scale movement: 4 s window for the bed,
  1.5 s for the tree meter and the DNA thickness.

## Known limitations and next steps

* There is no per-pixel output inside a model. The spectrum on a tree is a
  brightness meter, not six independent height slices. True
  per-pixel output would need generated `Pictures`/`Video` assets per model,
  or per-band submodels.
* Value curves follow xLights' 1/200 x-grid, which is 40 ms on an 8 s segment.
* Section labels are energy-based and not yet reconciled with
  `core.effect_engine` song parts or `docs/sequence_plan_contract.md`. Feeding
  them into a sequence plan is the next integration step.
* Matrix-specific visualizers (spectrum bars, scrolling spectrogram, audio
  plasma) are deferred. Matrices currently get the brightness meter and `Shockwave`
  bloom.
* The viz layers are added after the power report is built, which only
  happens with `--power-metadata-file`, so that report does not count them.
* With the default `split` layering the bed sits under the main show. It fills
  dark moments rather than replacing the show, but on busy layouts it is mostly
  hidden.
