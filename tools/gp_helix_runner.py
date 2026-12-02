"""Run the existing Helix release spine for a GP show.

Requires an integration checkout that includes S07/piano-prop-mode, plus the
usual Helix dependencies. No trained separation is asserted: this is the
existing local HPSS review profile for private instrumentation checks.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from gp_export_preview import export, eligibility_layout
from gp_show_sequence import prepare, safe_sequence, UNAVAILABLE

ROOT=Path(__file__).resolve().parents[1]


def run(engine,source_audio,show,name,*,roof_colors=False):
    engine,source_audio,show=(Path(p).resolve() for p in (engine,source_audio,show))
    if not source_audio.is_file(): raise FileNotFoundError(source_audio)
    if not (engine/"main.py").is_file(): raise FileNotFoundError(engine/"main.py")
    show.mkdir(parents=True,exist_ok=True)
    layout=show/"xlights_rgbeffects.xml"
    if not layout.is_file(): export(ROOT/"xlights_rgbeffects.xml",layout)
    with tempfile.TemporaryDirectory(prefix="gp-stage-") as directory:
        stage=Path(directory)
        eligibility_dir=stage/"eligibility"; eligibility_dir.mkdir()
        planner_layout=eligibility_dir/"xlights_rgbeffects.xml"
        eligibility_layout(layout,planner_layout,UNAVAILABLE)
        shutil.copyfile(show/"xlights_networks.xml",eligibility_dir/"xlights_networks.xml")
        template=stage/"GP-planning-template.xsq"
        prepare(ROOT/"template.xsq",layout,template,audio=source_audio)
        generated=stage/"raw"
        cmd=[sys.executable,str(engine/"main.py"),"--","--template",str(template),
             "--audio",str(source_audio),"--layout-file",str(planner_layout),
             "--output-dir",str(generated),"--ac-lights-only","--no-prompt",
             "--no-workspace-history","--no-learning-memory","--no-save-settings",
             "--no-pixel-reactive","--no-matrix-intelligence","--no-birdsong-auto",
             "--flash-guard",".88","--chase-style","group_to_group",
             "--spatial-awareness",".9","--piano-prop-mode","heritage"]
        env=dict(os.environ,HELIX_REQUIRE_NEURAL_STEMS="0",HELIX_USE_DEMUCS="0",HELIX_VIVID="0")
        if roof_colors:
            env["HELIX_GP_ROOF_COLORS"]="1"
        with (show/f"{name}.engine.log").open("w") as log:
            subprocess.run(cmd,cwd=engine,env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
        raws=list(generated.glob("*.xsq"))
        if len(raws)!=1: raise ValueError(f"Expected one sequence, got {len(raws)}")
        audio_target=show/source_audio.name
        if audio_target!=source_audio: shutil.copyfile(source_audio,audio_target)
        result=show/f"{name}.xsq"
        eligibility=safe_sequence(raws[0],layout,result,audio_target,heritage_roof_colors=roof_colors)
        report=raws[0].with_suffix(".report.json")
        if report.exists():
            shutil.copyfile(report,show/f"{name}.engine-report.json")
        sha=subprocess.check_output(["git","rev-parse","HEAD"],cwd=engine,text=True).strip()
        evidence=dict(eligibility,engine_commit=sha,analysis="HPSS diagnostic; no isolated stem qualification",
                      audio_sha256=hashlib.sha256(audio_target.read_bytes()).hexdigest())
        (show/f"{name}.eligibility.json").write_text(json.dumps(evidence,indent=2)+"\n")
        return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--engine",required=True);p.add_argument("--audio",required=True)
    p.add_argument("--show",required=True);p.add_argument("--name",default="GP-Heritage")
    p.add_argument("--roof-colors",action="store_true",help="Opt in with the Heritage roof cue review patch applied")
    a=p.parse_args();print(run(a.engine,a.audio,a.show,a.name,roof_colors=a.roof_colors))
