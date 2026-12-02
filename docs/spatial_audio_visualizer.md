# Spatial Audio Visualizer

The sequencer can reserve part of its existing overlay allowance for two authored RGB groups. It reuses the ordinary audio analysis's power STFT, not a separate analyzer or conductor. Ten overlapping HTK mel bands run through a 35 ms attack / 140 ms release envelope, and positive log spectral flux drives sparse blooms. Existing song parts and blackout windows remain authoritative.

## Use

Create native xLights groups named `HX Viz Spectrum` and/or `HX Viz Bloom`. Each group needs 3–64 independently addressed RGB root models with authored geometry. A spectrum group needs distinct world Y positions; minimum Y represents the lowest band. A bloom group uses XYZ distance from the group centroid, with one fixture per radial step and a delay proportional to distance. Give the groups distinct fixtures. Do not place singers, drummers, other performers, or single-color AC props in them.

The feature is enabled by default on this review branch. Use normal engine arguments:

```bash
python main.py --profile master -- --template show.xsq --audio track.wav \
  --layout-file xlights_rgbeffects.xml --output-dir out --variants 1 \
  --single --no-prompt
```

Optional: `--spatial-viz-smooth` blends neighboring bands, for a softer response along the mapped height. `--spatial-viz-palette '#369AFF,#8862F4,#FFAA58'` controls color from low/near to high/far. Use `--no-spatial-audio-visualizer` to disable the feature or `--spatial-audio-visualizer` to explicitly enable it.

Disabling the feature or omitting qualifying groups adds no analysis, cues, or report key. Accepted cues use native xLights On envelopes. They share the existing timed placement, family, and section budgets and reserve at most half the overlay allowance in a one-second bucket. Ordinary cues can use the remaining budget, and conflicting ordinary cues cannot wash over an explicit spatial slot. The group targets are intentional authoring; nothing is inferred from untagged fixtures. The report's `spatial_visualizer` key records proposals, placements and holds. Plans should count these as part of the existing overlay lane, not as more show capacity.

## Scope and verification

This slice is a restrained height-mapped dominant-band spectrum and a three-step 3D bloom, not a continuous per-pixel visualizer. Matrices, scrolling spectrograms, chroma analysis, a strand/DNA-specific wave, and replacement of the section detector are future work; they are not enabled by this flag. Native comparison checks should use the same media excerpt, authored layout, and camera with this single toggle changed. Use the marker sources `HelixSpatialVizSpectrum` and `HelixSpatialVizBloom` when auditing the XSQ.

```bash
python -m unittest discover -s tests -p 'test_spatial_audio_visualizer.py'
```
