"""Native three-second HELIX Starry Night six-panel xLights review entrypoint."""
import argparse
from pathlib import Path
import os
import shutil

from models.starry_night_six_native import NAMES, build
from tools.render_full_song_comparison import prepare, render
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
