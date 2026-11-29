"""Native three-second HELIX Starry Night six-panel xLights review entrypoint."""
import argparse
from pathlib import Path
import os
import shutil

from models.starry_night_six_native import NAMES, build
from tools.render_full_song_comparison import prepare, render
import tools.render_full_song_comparison as pipeline
from tools.render_approval_collection import comparison as original_comparison
import subprocess


def six_comparison(paths, labels, target, audio, cols, rows, *, duration):
    temporary = target.with_name('six_grid_raw.mp4')
    original_comparison(paths, labels, temporary, audio, cols, rows, duration=duration)
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(temporary),'-vf',
                    'scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:black,setsar=1,fps=30',
                    '-map','0:v:0','-map','0:a:0','-c:v','libx264','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',str(target)],check=True)
    temporary.unlink()

pipeline.comparison = six_comparison
from tools.phoneme_source import digest


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("audio",type=Path)
    parser.add_argument("work",type=Path)
    parser.add_argument("--expected-sha256",required=True)
    parser.add_argument("--xlights",required=True)
    args=parser.parse_args()
    source=args.audio.resolve(strict=True)
    work=args.work.resolve()
    if digest(source)!=args.expected_sha256:
        raise ValueError("Bells of Mathmas excerpt hash mismatch")
    binary=Path(shutil.which(args.xlights) or args.xlights).resolve(strict=True)
    if not os.access(binary,os.X_OK):
        raise ValueError("Native xLights renderer is not executable")
    identity=prepare(source,work,args.expected_sha256,instrumental=True,vocals=None,
                     names=NAMES,layout_builder=build,preserve_addresses=())
    render(source,work,str(binary),identity,names=NAMES,cols=3,rows=2,
           ac_budgets=(),movie_stem="HELIX_Starry_Night_Six_Native")


if __name__=="__main__":
    main()
