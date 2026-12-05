import shutil
import subprocess
from types import SimpleNamespace as S
import xml.etree.ElementTree as ET

import pytest

from core import vocal_timeline as vt
from core.snowman_band import build_snowman_band_plan
from xlights import screen_video


def test_short_lyric_onsets_and_rest_reach_the_existing_conductor(tmp_path):
    layout = tmp_path / "xlights_rgbeffects.xml"
    layout.write_text('<xrgb><models><model name="Singer"><faceInfo Name="Owner" Type="NodeRange" '
                      'Mouth-AI="1" Mouth-FV="2" Mouth-L="3" Mouth-WQ="4" Mouth-rest="5"/>'
                      '</model></models></xrgb>')
    lyrics = [S(text="five", start_ms=90, end_ms=109),
              S(text="low", start_ms=220, end_ms=280),
              S(text="wet", start_ms=300, end_ms=400)]
    plan = build_snowman_band_plan(
        parsed_layout=S(path=layout, models={"Singer": S()}),
        parts=[S(label="VERSE", start_ms=0, end_ms=1000, energy=0.5)], lyric_events=lyrics,
        note_events=[], beat_ms=[], kicks=[], snares=[], hats=[], bass_peaks=[],
        vocal_peaks=[], build_lifts=[], releases=[],
    )
    cues = [row for row in plan["xlights_translation"]["sequence_effect_instructions"]
            if row["performer"] == "lead_singer" and row.get("mouth_shape")]
    for event, shape in zip(lyrics, ["mouth_FV", "mouth_L", "mouth_WQ"]):
        matches = [row for row in cues if event.start_ms <= row["start_ms"] < event.end_ms]
        assert matches[0]["target_model"] == "Singer"
        assert matches[0]["mouth_shape"] == shape
        assert matches[-1]["end_ms"] == event.end_ms
    for row in cues:
        assert any(e.start_ms <= row["start_ms"] < row["end_ms"] <= e.end_ms for e in lyrics)
    spans = [(row["start_ms"], row["end_ms"]) for row in cues]
    assert all(first[1] <= second[0] for first, second in zip(spans, spans[1:]))


def test_dense_lyrics_never_allocate_time_outside_the_annotation():
    events = [S(text="boom", start_ms=0, end_ms=0), S(text="a e i o u", start_ms=21, end_ms=23)]
    timeline = vt.build_lyric_timeline(events)
    assert [(e.start_ms, e.end_ms) for e in timeline.phoneme_events] == [(21, 22), (22, 23)]
    assert not any(e.phoneme == "WQ" for e in vt.build_phoneme_events_for_word(vt.LyricWord("write", 0, 1)))


@pytest.fixture
def show(tmp_path):
    layout = tmp_path / "xlights_rgbeffects.xml"
    layout.write_text('<xrgb><models><model name="Screen" DisplayAs="Vert Matrix"/>'
                      '<model name="Rim" DisplayAs="Circle"/></models></xrgb>')
    sequence = tmp_path / "show.xsq"
    sequence.write_text('<xsequence><head><sequenceDuration>1.25</sequenceDuration>'
                        '<mediaFile>song.wav</mediaFile></head><nextid>40</nextid>'
                        '<EffectDB><Effect>old-settings</Effect></EffectDB><DisplayElements>'
                        '<Element type="model" name="Rim"/></DisplayElements><ElementEffects>'
                        '<Element type="model" name="Rim"><EffectLayer><Effect name="On" ref="0" id="4" '
                        'startTime="0" endTime="1250"/></EffectLayer></Element></ElementEffects></xsequence>')
    return sequence, layout


def test_real_mp4_through_helix_cli_preserves_the_show(show, tmp_path):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("FFmpeg unavailable")
    from core.sequence_builder import main
    sequence, _ = show
    source = sequence.read_bytes()
    media = tmp_path / "take, A&B.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=white:s=16x16:r=10:d=0.4",
                    "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-t", "1.0", "-c:v", "mpeg4",
                    "-c:a", "aac", str(media)], check=True)
    assert main(["screen-video", "--sequence", str(sequence), "--video", str(media),
                 "--model", "Screen", "--start-ms", "200"]) == 0
    output = sequence.with_suffix(".screen.xsq")
    root = ET.parse(output).getroot()
    row = root.find("./ElementEffects/Element[@name='Screen']/EffectLayer/Effect")
    assert (row.get("name"), row.get("startTime"), row.get("endTime"), row.get("id")) == ("Video", "200", "600", "40")
    settings = root.findall("./EffectDB/Effect")[int(row.get("ref"))].text
    assert "Filename=take&comma; A&amp;B.mp4," in settings
    assert "Video_DurationTreatment=Normal No Blue" in settings
    assert root.findtext("head/mediaFile") == "song.wav"
    assert root.find("./ElementEffects/Element[@name='Rim']/EffectLayer/Effect").get("ref") == "0"
    assert sequence.read_bytes() == source


def test_screen_conflicts_and_sequence_end(show, tmp_path, monkeypatch):
    source, layout = show
    video = tmp_path / "clip.mp4"
    monkeypatch.setattr(screen_video, "_video_duration", lambda _: 1000)
    output = tmp_path / "test.xsq"
    with pytest.raises(ValueError, match="matrix"):
        screen_video.write_screen_video(source, video, "Rim", 0, output, layout)
    assert not output.exists()
    assert screen_video.write_screen_video(source, video, "Screen", 900, output, layout) == (900, 1250)
    saved = output.read_bytes()
    with pytest.raises(FileExistsError):
        screen_video.write_screen_video(source, video, "Screen", 900, output, layout)
    other = tmp_path / "second.xsq"
    with pytest.raises(ValueError, match="overlap"):
        screen_video.write_screen_video(output, video, "Screen", 950, other, layout)
    assert output.read_bytes() == saved and not other.exists()


def test_late_native_tables_precede_all_references_in_screen_copy(show, tmp_path, monkeypatch):
    source, layout = show
    tree = ET.parse(source)
    root = tree.getroot()
    table = root.find("EffectDB")
    root.remove(table)
    root.append(table)
    palettes = ET.SubElement(root, "ColorPalettes")
    ET.SubElement(palettes, "ColorPalette").text = "C_BUTTON_Palette1=#FFFFFF,C_CHECKBOX_Palette1=1"
    tree.write(source)
    monkeypatch.setattr(screen_video, "_video_duration", lambda _: 100)
    output = tmp_path / "trial.xsq"
    screen_video.write_screen_video(source, tmp_path / "clip.mp4", "Screen", 0, output, layout)
    result = ET.parse(output).getroot()
    tags = [node.tag for node in result]
    assert max(tags.index("ColorPalettes"), tags.index("EffectDB")) < tags.index("ElementEffects")
    assert result.findall("./EffectDB/Effect")[0].text == "old-settings"
    assert result.find("./ElementEffects/Element[@name='Rim']/EffectLayer/Effect").get("ref") == "0"


def test_native_face_export_orders_new_tables_for_a_screenless_show():
    from xlights.xml_io import materialize_native_effect_tables
    root = ET.fromstring('<xsequence><ElementEffects><Element type="model" name="Singer">'
                         '<EffectLayer><Effect name="Faces" startTime="0" endTime="150" '
                         'settings="E_CHOICE_Faces_Phoneme=FV" palette="C_CHECKBOX_Palette1=1"/>'
                         '</EffectLayer></Element></ElementEffects></xsequence>')
    materialize_native_effect_tables(root)
    tags = [node.tag for node in root]
    assert max(tags.index("EffectDB"), tags.index("ColorPalettes")) < tags.index("ElementEffects")
    effect = root.find("./ElementEffects/Element/EffectLayer/Effect")
    assert root.findall("./EffectDB/Effect")[int(effect.get("ref"))].text == "E_CHOICE_Faces_Phoneme=FV"
