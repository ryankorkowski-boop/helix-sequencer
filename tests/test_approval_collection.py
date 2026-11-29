import xml.etree.ElementTree as ET
from types import SimpleNamespace
from models.approval_layouts import build_layout, NAMES
from tools.canonical_band_cues import export_instruments, export_drums
from tools.build_snowman_ensemble import NativeSequence


def test_twelve_layouts_have_unique_models_and_exact_ac_budgets():
    assert len(NAMES)==len(set(NAMES))==12
    for number in range(1,13):
        garden=build_layout(number)
        assert len({m.name for m in garden.models})==len(garden.models)
        assert all(m.points.size and m.channels>0 for m in garden.models)
        if number<=3:
            assert sum(m.channels for m in garden.models)=={1:16,2:64,3:256}[number]
            assert all(m.kind=='ac' for m in garden.models)
            if number==3:
                assert len([m for m in garden.models if m.details.get('generic_singer')])==2
                assert any('SPINNER' in m.name for m in garden.models)
        if number==9:
            hero=next(m for m in garden.models if m.name=='HX_CENTER_KEYBOARD_HELIX')
            assert all(hero.submodels[f'KEY_MIDI_{p:03d}'] for p in range(21,109))
        if number in (7,8,12):
            roles=[m.details['review_role'] for m in garden.models if m.details.get('review_role')]
            assert len(roles)==6
            assert set(roles)=={'drummer','bass','guitar','piano','lead','harmony'}


def test_native_musician_adapter_preserves_source_clock_and_reports_omissions():
    garden=build_layout(7)
    sequence=NativeSequence(garden,1,'','test')
    plan={'cues':{'bassist':[dict(start_ms=103,end_ms=207,string_index=2)],
        'guitarist':[dict(start_ms=301,end_ms=419,kind='strum')],
        'keyboardist':[dict(start_ms=503,end_ms=617,pitch_midi=60),
                       dict(start_ms=701,end_ms=817,pitch_midi=110)]}}
    report=export_instruments(sequence.root,garden,plan)
    assert report['models']['HX_SNOW_PIANO']['unmapped_pitch_events']==1
    assert report['models']['HX_SNOW_PIANO']['unmapped_events']==[dict(
        start_ms=701,end_ms=817,pitch_midi=110,string_index=None,
        reason='Authored instrument has no matching native note/string submodel')]
    element=sequence.root.find("ElementEffects/Element[@name='HX_SNOW_PIANO/NOTE_MIDI_60']")
    effect=element.find('EffectLayer/Effect')
    assert (effect.get('startTime'),effect.get('endTime'))==('503','617')
    for role in ('BASS','GUITAR','PIANO'):
        names=[e.get('name') for e in sequence.root.findall('DisplayElements/Element')]
        assert len(names)==len(set(names))
        assert 'HX_SNOW_'+role in names
    piano=next(m for m in garden.models if m.name.endswith('PIANO'))
    assert piano.submodels['INSTRUMENT_IDLE_NOTE_MIDI_60']
    assert set(piano.submodels['ARM_LEFT_IDLE']).isdisjoint(piano.submodels['ARM_LEFT_ACTIVE'])


def test_real_drum_classes_do_not_collapse_to_one_tom_or_hihat_sticks():
    garden=build_layout(7);sequence=NativeSequence(garden,1,'','test')
    cues=[dict(start_ms=103,end_ms=207,kind='kick',velocity=.8),
          dict(start_ms=301,end_ms=419,kind='hihat',velocity=.7),
          dict(start_ms=501,end_ms=619,kind='snare',velocity=.9),
          dict(start_ms=701,end_ms=819,kind='tom',velocity=.5)]
    report=export_drums(sequence.root,garden,{'cues':{'drummer':cues}})
    assert report['component_events']=={'KICK':1,'HI_HAT':1,'SNARE':1}
    assert len(report['unresolved_events'])==1
    effects=list(sequence.root.iter('Effect'))
    actual=[e for e in effects if e.get('sourceMethod')=='retained_production_drum_plan']
    kicks=[e for e in actual if e.get('sourceStartMs')=='103']
    assert {e.get('sourceComponent').removeprefix('HX_SNOWMAN_DRUMMER_V3_') for e in kicks} == {
        'KICK_RIM', 'KICK_CENTER'
    }
    assert any(e.get('sourceStartMs')=='301' and e.get('sourceComponent').endswith('HI_HAT_FOOT') for e in actual)
    assert not any('HI_HAT' in e.get('sourceComponent','') and 'STICK' in e.get('sourceComponent','') for e in actual)


def test_comparison_optional_labels_keep_all_streams_and_one_soundtrack(tmp_path, monkeypatch):
    import tools.render_approval_collection as collection
    captured=[]
    def produce(args):
        captured.extend(args)
        from pathlib import Path
        Path(args[-1]).write_bytes(b'completed comparison')
    monkeypatch.setattr(collection,'command',produce)
    monkeypatch.setattr(collection,'probe_media',lambda *args:{'streams':[]})
    target=tmp_path/'comparison.mp4'
    collection.comparison([tmp_path/'a.mp4',tmp_path/'b.mp4'],[],target,tmp_path/'source.mp3',2,1)
    graph=captured[captured.index('-filter_complex')+1]
    assert '[0:v]setpts=PTS-STARTPTS' in graph
    assert '[1:v]setpts=PTS-STARTPTS' in graph
    assert '2:a:0' in captured
    assert target.read_bytes()==b'completed comparison'
    assert not list(tmp_path.glob('.comparison-*'))


def test_failed_comparison_preserves_existing_movie_and_removes_partial(tmp_path, monkeypatch):
    import tools.render_approval_collection as collection
    import pytest
    def fail(args):
        from pathlib import Path
        Path(args[-1]).write_bytes(b'partial')
        raise RuntimeError('encoder rejected input')
    monkeypatch.setattr(collection,'command',fail)
    target=tmp_path/'comparison.mp4';target.write_bytes(b'previous verified movie')
    with pytest.raises(RuntimeError,match='encoder rejected'):
        collection.comparison([tmp_path/'a.mp4',tmp_path/'b.mp4'],[],target,tmp_path/'source.mp3',2,1)
    assert target.read_bytes()==b'previous verified movie'
    assert not list(tmp_path.glob('.comparison-*'))


def test_sixteen_layout_compositor_uses_a_1080p_grid_and_one_original_track(tmp_path, monkeypatch):
    from pathlib import Path
    import tools.render_approval_collection as collection

    captured = []

    def produce(args):
        captured.extend(args)
        Path(args[-1]).write_bytes(b'completed comparison')

    monkeypatch.setattr(collection, 'command', produce)
    monkeypatch.setattr(collection, 'probe_media', lambda *args: {'streams': []})
    paths = [tmp_path / f'{i}.mp4' for i in range(16)]
    collection.comparison(paths, [str(i) for i in range(16)], tmp_path / 'grid.mp4',
                          tmp_path / 'original.mp3', 4, 4, duration=264.84)

    graph = captured[captured.index('-filter_complex') + 1]
    assert graph.count('fps=30,scale=480:270:') == 16
    assert 'xstack=inputs=16:layout=0_0|480_0|960_0|1440_0|' in graph
    assert graph.endswith('1440_810:fill=black[v]')
    assert [captured[i + 1] for i, flag in enumerate(captured) if flag == '-map'] == ['[v]', '16:a:0']
    assert captured[captured.index('-t') + 1] == '264.84'
    assert captured[captured.index('-crf') + 1] == '22'


def test_static_band_materials_hold_authored_color_and_preserve_instrument_cues():
    from tools.phoneme_vocal_export import export_static_materials

    root = ET.fromstring(
        '<xsequence><DisplayElements/><ElementEffects>'
        '<Element name="HX_SNOW_BASS"><EffectLayer/></Element>'
        '<Element name="HX_SNOW_BASS/STRING_0"><EffectLayer>'
        '<Effect name="On" startTime="103" endTime="207" '
        'settings="E_TEXTCTRL_Eff_On_Start=80,E_TEXTCTRL_Eff_On_End=25" '
        'palette="C_BUTTON_Palette1=#22CCFF,C_CHECKBOX_Palette1=1"/>'
        '</EffectLayer></Element></ElementEffects></xsequence>'
    )
    string_path = "./ElementEffects/Element[@name='HX_SNOW_BASS/STRING_0']"
    original_string = ET.tostring(root.find(string_path))
    model = SimpleNamespace(name='HX_SNOW_BASS', submodels={'STATIC_RGB_D4AA44': [1], 'STRING_0': [2]})
    export_static_materials(root, SimpleNamespace(models=[model]), 1000)

    effects = root.findall("./ElementEffects/Element[@name='HX_SNOW_BASS/STATIC_RGB_D4AA44']/EffectLayer/Effect")
    assert len(effects) == 1
    assert effects[0].attrib == {
        'name': 'On',
        'startTime': '0',
        'endTime': '1000',
        'settings': 'E_TEXTCTRL_Eff_On_Start=90,E_TEXTCTRL_Eff_On_End=90',
        'palette': 'C_BUTTON_Palette1=#D4AA44,C_CHECKBOX_Palette1=1',
        'sourceRole': 'static_authored_material',
    }
    string_rows = root.findall(string_path)
    assert len(string_rows) == 1
    assert ET.tostring(string_rows[0]) == original_string


def test_native_toms_retain_detected_physical_class_and_source_timestamps():
    garden=build_layout(7);sequence=NativeSequence(garden,2,'','detected toms')
    cues=[dict(start_ms=103+i*300,end_ms=207+i*300,kind='tom',velocity=.8,
               frequency_band_info={'tom_class':kind,'tom_class_confidence':.8})
          for i,kind in enumerate(('high','mid','floor'))]
    cues.append(dict(start_ms=1500,end_ms=1600,kind='tom',velocity=.8))
    report=export_drums(sequence.root,garden,{'cues':{'drummer':cues}})
    assert report['component_events']=={'TOM_HIGH':1,'TOM_MID':1,'TOM_FLOOR':1}
    assert len(report['unresolved_events'])==1
    actual=[e for e in sequence.root.iter('Effect')
            if e.get('sourceMethod')=='retained_production_drum_plan']
    for cue,part in zip(cues,('TOM_HIGH','TOM_MID','TOM_FLOOR')):
        assert any(e.get('sourceComponent')=='HX_SNOWMAN_DRUMMER_V3_'+part+'_SURFACE'
                   and e.get('startTime')==str(cue['start_ms'])
                   and e.get('endTime')==str(cue['end_ms']) for e in actual)
    assert not any(e.get('sourceStartMs')=='1500' for e in actual)


def test_snare_hand_alternation_counts_snares_independently_of_other_hits():
    garden=build_layout(7);sequence=NativeSequence(garden,2,'','snare independence')
    cues=[dict(start_ms=a,end_ms=a+100,kind=kind,velocity=.8)
          for a,kind in [(100,'snare'),(300,'kick'),(500,'snare'),(700,'hihat'),(900,'snare')]]
    export_drums(sequence.root,garden,{'cues':{'drummer':cues}})
    actual=[e for e in sequence.root.iter('Effect')
            if e.get('sourceMethod')=='retained_production_drum_plan'
            and e.get('sourceComponent','').endswith('ARM_STICK_WOOD')]
    assert sorted((e.get('sourceStartMs'),e.get('sourceComponent')) for e in actual)==[
        ('100','HX_SNOWMAN_DRUMMER_V3_SNARE_ARM_STICK_WOOD'),
        ('500','HX_SNOWMAN_DRUMMER_V3_SNARE_RIGHT_ARM_STICK_WOOD'),
        ('900','HX_SNOWMAN_DRUMMER_V3_SNARE_ARM_STICK_WOOD')]


def test_pilot_layout_selection_rejects_ambiguous_or_out_of_range_requests(tmp_path):
    import pytest
    from tools.build_approval_collection import build
    for numbers in ([],[7,7],[0],[13],[True],['7']):
        with pytest.raises(ValueError,match='unique layout numbers'):
            build(tmp_path/'no-source',tmp_path/'no-output',numbers=numbers)
    assert not (tmp_path/'no-output').exists()


def test_quiet_real_note_starts_brighter_than_nonmusical_idle_visibility():
    garden=build_layout(7);sequence=NativeSequence(garden,1,'','quiet key')
    export_instruments(sequence.root,garden,{'cues':{'keyboardist':[
        dict(start_ms=203,end_ms=407,pitch_midi=60,velocity=.06)]}})
    note=sequence.root.find("ElementEffects/Element[@name='HX_SNOW_PIANO/NOTE_MIDI_60']/EffectLayer/Effect")
    idle=sequence.root.find("ElementEffects/Element[@name='HX_SNOW_PIANO/INSTRUMENT_IDLE_NOTE_MIDI_60']/EffectLayer/Effect")
    def start(effect):
        return int(next(token.split('=')[1] for token in effect.get('settings','').split(',') if token.startswith('E_TEXTCTRL_Eff_On_Start=')))
    assert start(note)>start(idle)
    assert idle.get('sourceMethod')=='nonmusical_instrument_visibility'
    assert idle.get('sourceStartMs') is None
    assert (note.get('startTime'),note.get('endTime'))==('203','407')


def test_final_presentation_comparison_grids_match_native_compositor():
    import pytest
    from tools.finish_approval_presentation import _comparison_groups

    for layout_count in (9, 12):
        groups = _comparison_groups(layout_count)
        assert len(groups) == (2 if layout_count == 9 else 3)
        for name, panel_numbers, columns, rows in groups:
            assert len(panel_numbers) == columns * rows
            assert len(set(panel_numbers)) == len(panel_numbers)
            assert all(1 <= number <= layout_count for number in panel_numbers)
            if name == 'Helix_12_Layout_Comparison.mp4':
                assert (columns, rows) == (4, 3)
            if name == 'Helix_6_Layout_Comparison.mp4':
                assert (columns, rows) == (3, 2)
    with pytest.raises(ValueError, match='nine or twelve'):
        _comparison_groups(11)


def test_final_twelve_comparison_keeps_explicit_layout_names(tmp_path):
    from tools.finish_approval_presentation import _comparison_groups, _comparison_labels

    movies = {i: tmp_path / f'{i:02d}_Distinct_Layout.mp4' for i in range(1, 13)}
    groups = _comparison_groups(12)
    for name, indexes, columns, rows in groups:
        labels = _comparison_labels(indexes, movies)
        if name == 'Helix_12_Layout_Comparison.mp4':
            assert len(labels) == 12
            assert len(set(labels)) == 12
            assert labels[0] == '01 Distinct Layout'
            assert (columns, rows) == (4, 3)
        else:
            assert labels == []
    assert _comparison_labels(list(range(1, 10)), movies) == []


def test_advanced_customer_props_follow_geometry_not_global_pulses():
    import numpy as np
    from types import SimpleNamespace
    from tools.source_spatial_direction import parts_for

    points=np.array([[float(i),float(i)*.4,float(i)*.7] for i in range(120)])
    model=SimpleNamespace(name='CUSTOMER_DEPTH_CORRIDOR',zone='DEPTH',kind='pixel',
                          display='Custom',points=points,details={},submodels={'ALL':list(range(1,121))})
    parts=parts_for(model)
    assert len(parts)>=8
    assert all(part.startswith('SPATIAL_PATH_') for part in parts)
    assert sorted(n for part in parts for n in model.submodels[part])==list(range(1,121))
    assert all(len(model.submodels[part])<120 for part in parts)
    # Reordering pixel insertion must not alter spatial bin membership.
    shuffled=points[::-1].copy()
    second=SimpleNamespace(name=model.name,zone='DEPTH',kind='pixel',
                           display='Custom',points=shuffled,details={},submodels={})
    again=parts_for(second)
    assert len(again)==len(parts)
    assert [sorted(points[np.array(model.submodels[p])-1,0].tolist()) for p in parts] == [
        sorted(shuffled[np.array(second.submodels[p])-1,0].tolist()) for p in again]
    ac=SimpleNamespace(name='LEGACY_AC',zone='DEPTH',kind='ac',display='Custom',
                       points=points,details={},submodels={'CIRCUIT_01':[1]})
    assert parts_for(ac)==['CIRCUIT_01']
    starter=SimpleNamespace(name='STARTER',zone='HOUSE',kind='pixel',display='Custom',
                            points=points,details={},submodels={})
    assert parts_for(starter)==['ALL']


def test_kick_rim_and_snowflake_keep_native_clock_and_legacy_fallback():
    garden=build_layout(7)
    model=next(m for m in garden.models if m.details.get("review_role")=="drummer")
    prefix="HX_SNOWMAN_DRUMMER_V3_"
    rim, center, surface = (set(model.submodels[prefix+s]) for s in ("KICK_RIM","KICK_CENTER","KICK_SURFACE"))
    assert rim and center and rim.isdisjoint(center)
    assert rim | center == surface == set(model.submodels[prefix+"KICK"])
    assert len(surface)==180 and surface.isdisjoint(model.submodels[prefix+"SNARE_SURFACE"])
    kick=dict(start_ms=200,end_ms=400,kind="kick",velocity=.8)
    seq=NativeSequence(garden,1,"","test")
    report=export_drums(seq.root,garden,{"cues":{"drummer":[kick]}})
    assert report["component_events"]=={"KICK":1}
    def lane(suffix):
        return seq.root.findall(f"ElementEffects/Element[@name='{model.name}/{prefix}{suffix}']/EffectLayer/Effect")
    assert not lane("KICK_SURFACE")
    for name,color in (("KICK_RIM","#DC2D1C"),("KICK_CENTER","#2387D2")):
        events=lane(name)
        assert [(e.get("startTime"),e.get("endTime")) for e in events]==[
            ("200","400"),("0","200"),("400","1000")]
        assert all(color in e.get("palette","") for e in events)
        assert "Eff_On_Start=85" in events[0].get("settings","")
        assert "Eff_On_End=12" in events[0].get("settings","")
        assert events[0].get("sourceMethod")=="retained_production_drum_plan"
    seq=NativeSequence(garden,1,"","test")
    export_drums(seq.root,garden,{"cues":{"drummer":[]}})
    assert all(len(lane(name))==1 and lane(name)[0].get("sourceMethod")=="nonmusical_kit_visibility"
               for name in ("KICK_RIM","KICK_CENTER"))
    model.submodels.pop(prefix+"KICK_CENTER")
    seq=NativeSequence(garden,1,"","test")
    export_drums(seq.root,garden,{"cues":{"drummer":[kick]}})
    assert not lane("KICK_RIM")
    assert len(lane("KICK_SURFACE"))==3
    assert "#BFEAFF" in lane("KICK_SURFACE")[0].get("palette","")
