"""Place a finished local video on one xLights screen in a copy of a show."""
from __future__ import annotations

import argparse
import math
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

from xlights.layout_sync import new_display_model_entry, new_effect_model_entry


def _milliseconds(seconds: str) -> int:
    value = float(seconds)
    if not math.isfinite(value) or value <= 0 or round(value * 1000) < 1:
        raise ValueError("Duration must be a positive number of milliseconds.")
    return round(value * 1000)


def _video_duration(path: Path) -> int:
    if path.suffix.lower() != ".mp4" or not path.is_file():
        raise ValueError(f"Select an existing MP4 file: {path}")
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "V:0", "-show_entries",
             "stream=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, check=True, timeout=30,
        )
        return _milliseconds(result.stdout.strip())
    except FileNotFoundError as exc:
        raise ValueError("Install FFmpeg with ffprobe to read the video duration.") from exc
    except (ValueError, subprocess.SubprocessError) as exc:
        raise ValueError(f"Could not read a timed video stream from {path.name}.") from exc


def _model_row(section: ET.Element, model: str, make_row) -> ET.Element:
    rows = [row for row in section.findall("Element") if row.get("name") == model]
    if rows:
        if len(rows) != 1 or rows[0].get("type", "model") != "model":
            raise ValueError(f"Ambiguous or non-model sequence row: {model}")
        return rows[0]
    row = make_row(model)
    section.append(row)
    return row


def write_screen_video(sequence: Path, video: Path, model: str, start_ms: int,
                       output: Path, layout: Path) -> tuple[int, int]:
    sequence, video, output = sequence.resolve(), video.resolve(), output.resolve()
    if output.parent != sequence.parent or output.suffix.lower() != ".xsq":
        raise ValueError("Save the XSQ beside the source to preserve its existing media references.")
    if output.exists():
        raise FileExistsError(f"Output already exists: {output}")
    layout = layout.resolve()
    models = [m for m in ET.parse(layout).getroot().iter("model") if m.get("name") == model]
    if len(models) != 1 or models[0].get("DisplayAs", "").casefold() not in {
            "matrix", "vert matrix", "horiz matrix", "custom"}:
        raise ValueError(f"Select one exact matrix or custom screen model in the layout: {model}")

    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True, insert_pis=True))
    tree = ET.parse(sequence, parser=parser)
    root = tree.getroot()
    display, effects = root.find("DisplayElements"), root.find("ElementEffects")
    if root.tag != "xsequence" or display is None or effects is None:
        raise ValueError("The selected file lacks xLights sequence model rows.")
    sequence_ms = _milliseconds(root.findtext("head/sequenceDuration", ""))
    if not 0 <= start_ms < sequence_ms:
        raise ValueError("The video start must fall inside the sequence.")
    end_ms = min(sequence_ms, start_ms + _video_duration(video))
    _model_row(display, model, new_display_model_entry)
    target = _model_row(effects, model, new_effect_model_entry)
    layers = [layer for layer in target.findall("EffectLayer") if layer.get("name") == "Helix screen video"]
    if len(layers) > 1:
        raise ValueError("The screen has multiple Helix screen video layers.")
    layer = layers[0] if layers else ET.Element("EffectLayer", name="Helix screen video")
    if any(start_ms < int(e.get("endTime", "")) and int(e.get("startTime", "")) < end_ms
           for e in layer.findall("Effect")):
        raise ValueError("The requested interval overlaps an existing Helix screen video.")
    if not layers:
        target.insert(0, layer)

    media = video.relative_to(layout.parent) if video.is_relative_to(layout.parent) else video
    filename = media.as_posix().replace("&", "&amp;").replace(",", "&comma;")
    settings = (f"E_FILEPICKERCTRL_Video_Filename={filename},E_CHOICE_Video_DurationTreatment=Normal No Blue,"
                "E_CHECKBOX_Video_AspectRatio=1,E_CHECKBOX_SynchroniseWithAudio=0,E_TEXTCTRL_Video_Starttime=0")
    table = root.find("EffectDB")
    if table is None:
        table = ET.SubElement(root, "EffectDB")
    # xLights resolves table indices as it reads top-level elements in order.
    # Some Helix sequences create these tables after their effect rows.
    for lookup in (root.find("ColorPalettes"), table):
        if lookup is not None and list(root).index(lookup) > list(root).index(effects):
            root.remove(lookup)
            root.insert(list(root).index(effects), lookup)
    entries = [node.text for node in table.findall("Effect")]
    if settings not in entries:
        ET.SubElement(table, "Effect").text = settings
        entries.append(settings)
    next_id = root.find("nextid")
    if next_id is None:
        next_id = ET.SubElement(root, "nextid")
    largest = max((int(e.get("id")) for e in effects.iter("Effect") if e.get("id", "").isdigit()), default=0)
    effect_id = max(largest + 1, int(next_id.text or "1"))
    ET.SubElement(layer, "Effect", name="Video", startTime=str(start_ms), endTime=str(end_ms),
                  ref=str(entries.index(settings)), id=str(effect_id))
    next_id.text = str(effect_id + 1)

    data = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    with output.open("xb") as stream:
        try:
            stream.write(data)
            stream.flush()
        except OSError:
            stream.close()
            output.unlink()
            raise
    return start_ms, end_ms


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="helix screen-video", description=__doc__)
    parser.add_argument("--sequence", type=Path, required=True)
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--model", required=True, help="Exact matrix or custom screen name in the layout")
    parser.add_argument("--start-ms", type=int, default=0)
    parser.add_argument("--layout", type=Path, help="Defaults to xlights_rgbeffects.xml beside the sequence")
    parser.add_argument("--output", type=Path, help="New XSQ beside the source; defaults to <name>.screen.xsq")
    args = parser.parse_args(argv)
    output = args.output or args.sequence.with_suffix(".screen.xsq")
    layout = args.layout or args.sequence.with_name("xlights_rgbeffects.xml")
    try:
        start, end = write_screen_video(args.sequence, args.video, args.model, args.start_ms, output, layout)
    except (ValueError, OSError, ET.ParseError) as exc:
        parser.error(str(exc))
    print(f"{output}: {args.model} plays {args.video.name} from {start} to {end} ms.")
    return 0
