"""Opt-in audio-reactive spatial visualizers (HELIX_SPATIAL_VIZ=1).

Off by default. When the flag is unset the sequencing path never imports the
heavy parts of this package and the XSQ output is unchanged.

* ``config``       - flag and tuning knobs (env / JSON)
* ``targets``      - which layout models the visualizers may paint, with
                     scene-normalized height / distance / angle / path
* ``value_curves`` - xLights custom value-curve strings
* ``visualizers``  - mel spectrum, bloom / distance wave, DNA spiral,
                     chorus sparkle, frequency-to-hue color
* ``composition``  - layer stack, section intensity and the start budget
                     that keeps the whole layout from flashing at once
* ``xsq_apply``    - write the planned effects into an XSQ tree
"""
from helix_viz.config import ENV_FLAG, SpatialVizConfig, spatial_viz_enabled

__all__ = ["ENV_FLAG", "SpatialVizConfig", "spatial_viz_enabled"]
