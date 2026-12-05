"""Controlled native acceptance probe for the lip-sync trial, no owner media."""
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace as S
import wave
import xml.etree.ElementTree as ET

from core.native_face_instructions import face_template
from core.singing_face_discovery import detect_singing_faces
from core.snowman_band import build_snowman_band_plan
from tools.quality.native import read_frames
from xlights import xml_io
from xlights.screen_video import write_screen_video

folder = Path(os.environ["RUNNER_TEMP"]) / "lip-sync-native"
folder.mkdir()
layout = folder / "xlights_rgbeffects.xml"
layout.write_text('<xrgb><models><model name="Screen" DisplayAs="Vert Matrix" StringType="RGB Nodes" '
                  'StartChannel="1" parm1="4" parm2="4" parm3="1" Dir="L" StartSide="B" LayoutGroup="Default"/>'
                  '<model name="Singer" DisplayAs="Single Line" StringType="RGB Nodes" StartChannel="49" '
                  'parm1="1" parm2="5" parm3="1" LayoutGroup="Default"><faceInfo Name="Owner" Type="NodeRange" '
                  'Mouth-FV="1" Mouth-AI="2" Mouth-E="3" Mouth-L="4" Mouth-rest="5"/>'
                  '</model></models><modelGroups/><settings LayoutMode3D="0"/></xrgb>')
(folder / "xlights_networks.xml").write_text('<Networks computer="" GlobalFPPProxy=""/>')
with wave.open(str(folder / "guide.wav"), "wb") as audio:
    audio.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
    audio.writeframes(bytes(64000))
mp4 = folder / "visual.mp4"
subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=lime:s=32x32:r=20:d=0.5",
                "-f", "lavfi", "-i", "color=magenta:s=32x32:r=20:d=0.5", "-filter_complex",
                "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-c:v", "mpeg4", str(mp4)], check=True)
source = folder / "control.xsq"
root = ET.fromstring('<xsequence BaseChannel="0" FixedPointTiming="1" ModelBlending="true"><head>'
                     '<version>2026.18</version><sequenceTiming>50 ms</sequenceTiming>'
                     '<sequenceType>Media</sequenceType><mediaFile>guide.wav</mediaFile>'
                     '<sequenceDuration>2.000</sequenceDuration></head><nextid>1</nextid><DisplayElements>'
                     '<Element type="model" name="Singer" visible="1"/><Element type="model" name="Screen" visible="1"/>'
                     '</DisplayElements><ElementEffects><Element type="model" name="Singer"><EffectLayer/>'
                     '</Element><Element type="model" name="Screen"><EffectLayer/></Element></ElementEffects></xsequence>')
layer = root.find("./ElementEffects/Element[@name='Singer']/EffectLayer")
lyric = [S(text="fa", start_ms=200, end_ms=500), S(text="la", start_ms=1050, end_ms=1350)]
plan = build_snowman_band_plan(parsed_layout=S(path=layout, models={"Screen": S(), "Singer": S()}),
                               parts=[S(label="VERSE", start_ms=0, end_ms=2000, energy=0.5)],
                               lyric_events=lyric, note_events=[], beat_ms=[], kicks=[], snares=[],
                               hats=[], bass_peaks=[], vocal_peaks=[], build_lifts=[], releases=[])
faces = detect_singing_faces(layout)
for cue in plan["xlights_translation"]["sequence_effect_instructions"]:
    if cue["performer"] != "lead_singer" or not cue.get("mouth_shape"):
        continue
    template = face_template(cue, faces, "C_BUTTON_Palette1=#FFFFFF,C_CHECKBOX_Palette1=1")
    assert template is not None, cue
    xml_io.add_effect(layer, cue["start_ms"], cue["end_ms"], "Faces", template)
xml_io.materialize_native_effect_tables(root)
ET.ElementTree(root).write(source, encoding="utf-8", xml_declaration=True)
target = folder / "trial.xsq"
assert write_screen_video(source, mp4, "Screen", 500, target, layout) == (500, 1500)
# Compare native entry points without assuming a successful render resolved the video.
from shutil import copyfile
import hashlib
original = target.read_bytes()
for mode, absolute, workdir in [
        ("headless", False, Path.cwd()), ("headless", True, Path.cwd()),
        ("headless", False, folder), ("batch", False, Path.cwd()), ("batch", True, folder)]:
    path = folder / ("diagnostic-" + mode + ("-absolute" if absolute else "-relative") + ".xsq")
    if absolute:
        tree = ET.fromstring(original)
        entry = next(e for e in tree.findall("./EffectDB/Effect") if "Video_Filename=" in (e.text or ""))
        entry.text = entry.text.replace("Filename=visual.mp4", "Filename=" + str(mp4))
        ET.ElementTree(tree).write(path, encoding="utf-8", xml_declaration=True)
    else:
        path.write_bytes(original)
    fseq = path.with_suffix(".fseq")
    fseq.unlink(missing_ok=True)
    flags = ["--headless", "-q", "-s", str(folder), "-m", str(folder), "-od", str(folder)] if mode == "headless" else ["-r", "-q", "-s", str(folder), "-m", str(folder)]
    try:
        subprocess.run([os.environ["NATIVE_XLIGHTS"], *flags, str(path)], check=True, timeout=85, cwd=workdir)
        data, width, count, step = read_frames(fseq)
    except (subprocess.SubprocessError, OSError, ValueError) as exc:
        print("native-entry-error", mode, absolute, workdir, str(exc), flush=True)
        continue
    assert count == 40 and step == 50 and width >= 63, (width, count, step)
    samples = [data[index * width:(index + 1) * width] for index in range(count)]
    print("native-entry-result", mode, absolute, workdir,
          "screen sample", list(samples[12][:3]), list(samples[25][:3]),
          "mouth sample", list(samples[5][48:63]), list(samples[22][48:63]), flush=True)
    if samples[12][1] > 160 and samples[12][0] < 45 and samples[25][2] > 160:
        copyfile(fseq, target.with_suffix(".fseq"))
        print("checked-source", "absolute diagnostic" if absolute else "candidate output", flush=True)
        break
else:
    raise AssertionError("no xLights entry produced both reference colours")
for i in range(40):
    pixels = samples[i][:48]
    if i < 10 or i >= 30:
        assert not any(pixels), ("screen outside clip", i, list(pixels[:3]))
    elif 11 <= i <= 18:
        assert all(g > 160 and r < 45 and b < 45 for r, g, b in zip(*[iter(pixels)] * 3)), ("lime", i, list(pixels[:3]))
    elif 21 <= i <= 28:
        assert all(r > 160 and g < 45 and b > 160 for r, g, b in zip(*[iter(pixels)] * 3)), ("magenta", i, list(pixels[:3]))
    mouth = samples[i][48:63]
    if i < 4 or 10 <= i < 21 or i >= 27:
        assert not any(mouth), ("mouth in rest", i, list(mouth))
assert max(samples[5][48:51]) > 160, ("FV", list(samples[5][48:63]))
assert max(samples[22][57:60]) > 160, ("L", list(samples[22][48:63]))
print(json.dumps(dict(renderer="xLights 2026.18", frames=count, frame_ms=step, matrix_pixels=16,
                      fv_frame=5, l_frame=22, between_word_dark_frames=11,
                      source="authored word clock and synthetic two-colour MP4", commit=os.environ["TRIAL_HEAD"])))
