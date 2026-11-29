"""Bind existing production musician cues to literal canonical native surfaces.

This adapter does not analyze audio, infer stems, transpose pitches or generate
events. Source detector confidence/limitations remain in the retained band plan.
"""
import xml.etree.ElementTree as ET
from xlights.xsq_writer import EffectTemplate, add_effect
from tools.drummer_v3_visual_masks import KICK_CENTER_RGB, KICK_RIM_RGB


def refresh_models(garden, layout):
    from tools.build_helpers.ultimate_showcase import model_xml
    tree=ET.parse(layout)
    models=tree.find('models')
    for child in list(models):models.remove(child)
    for model in garden.models:models.append(model_xml(model))
    tree.write(layout,encoding='utf-8',xml_declaration=True)


def export_drums(root, garden, plan):
    """Route known detected components; never turn every drum into a tom.

    Use retained tom-class evidence when present; abstain when it is absent.
    Cymbal side and snare hand remain staging assignments, not acoustic facts.
    """
    model=next(m for m in garden.models if m.details.get('review_role')=='drummer')
    duration=round(float(root.findtext('head/sequenceDuration'))*1000)
    elements=root.find('ElementEffects');displays=root.find('DisplayElements')
    for container in (elements,displays):
        for child in list(container):
            if child.get('name')==model.name or child.get('name','').startswith(model.name+'/'):
                container.remove(child)
    ET.SubElement(displays,'Element',type='model',name=model.name,visible='1',collapsed='1')
    ET.SubElement(ET.SubElement(elements,'Element',type='model',name=model.name),'EffectLayer')
    layers={};windows={};counts={};unresolved=[]
    def emit(part,a,b,color,level,end_level=None,source=None):
        if not model.submodels.get(part) or b<=a:return
        if part not in layers:
            el=ET.SubElement(elements,'Element',type='model',name=model.name+'/'+part)
            layers[part]=ET.SubElement(el,'EffectLayer')
        # An actual strike must rise above the25% nonmusical kit visibility.
        display_level=.25+.75*level if source is not None else level
        bright=round(max(.01,min(1,display_level))*100)
        effect=add_effect(layers[part],a,min(b,duration),'On',EffectTemplate(
            settings=f'E_TEXTCTRL_Eff_On_Start={bright},E_TEXTCTRL_Eff_On_End={bright if end_level is None else round(end_level*100)}',
            palette=f'C_BUTTON_Palette1={color},C_CHECKBOX_Palette1=1'))
        effect.set('sourceMethod','retained_production_drum_plan' if source else 'nonmusical_kit_visibility')
        if source:
            effect.set('sourceComponent',part);effect.set('sourceStartMs',str(a))
        windows.setdefault(part,[]).append((a,b))
    prefix='HX_SNOWMAN_DRUMMER_V3_'
    kick_lanes = (prefix+'KICK_RIM', prefix+'KICK_CENTER')
    kick_colors = {lane:'#%02X%02X%02X' % rgb
                   for lane, rgb in zip(kick_lanes, (KICK_RIM_RGB, KICK_CENTER_RGB))}
    # Activate the split only when it is an exact partition of the original
    # surface. A legacy or partially imported layout keeps the old behavior.
    rim, center = (set(model.submodels.get(lane, ())) for lane in kick_lanes)
    split_kick = bool(rim and center and not rim & center and
                      rim | center == set(model.submodels.get(prefix+'KICK_SURFACE', ())))
    snare_index = 0
    crash_index = 0
    for cue in plan.get('cues',{}).get('drummer',[]):
        component={'kick':'KICK','snare':'SNARE','hihat':'HI_HAT','ride':'RIDE'}.get(cue['kind'])
        if cue['kind']=='cymbal':
            # Crashes alternate left/right. The production mapper's assignment
            # is kept when the retained plan carries it.
            named=str(cue.get('component') or '').removeprefix(prefix)
            component=named if named in ('CYMBAL_LEFT','CYMBAL_RIGHT') else ('CYMBAL_LEFT','CYMBAL_RIGHT')[crash_index%2]
            crash_index+=1
        if cue['kind']=='tom':
            # The production plan retains the detector's physical tom class.
            # Do not discard it merely because the top-level kind is "tom",
            # and use the same class/alias contract as the production mapper.
            from audio.drum_classification import DrumEvent
            from mapping.drum_mapper import tom_class_for_event
            event=DrumEvent(timestamp=cue['start_ms']/1000,
                velocity=cue.get('velocity',.8),confidence=cue.get('confidence',0),
                frequency_band_info=cue.get('frequency_band_info',{}),
                cluster_id=cue.get('cluster_id'),drum_type='tom',source=cue.get('source','retained_plan'))
            try:
                component='TOM_'+{'high':'HIGH','mid':'MID','floor':'FLOOR'}[tom_class_for_event(event)]
            except ValueError:
                pass
        if component is None:
            unresolved.append(dict(start_ms=cue['start_ms'],kind=cue['kind'],reason='No localized tom identity in retained source plan'))
            continue
        a,b=int(cue['start_ms']),min(duration,int(cue['end_ms']))
        level=max(.1,min(1,float(cue.get('velocity',.8))))
        parts=list(kick_lanes) if component=='KICK' and split_kick else [prefix+component+'_SURFACE']
        if component=='HI_HAT':parts.append(prefix+'HI_HAT_FOOT')
        elif component not in ('KICK',):
            pose=('SNARE_RIGHT' if snare_index%2 else 'SNARE') if component=='SNARE' else component
            parts += [prefix+pose+'_ARM_STICK_WOOD',prefix+pose+'_ARM_STICK_NEUTRAL']
        if component=='SNARE':snare_index+=1
        for part in parts:
            color = ('#E8C883' if 'CYMBAL' in component or component in ('HI_HAT','RIDE')
                     else '#BFEAFF')
            emit(part,a,b,kick_colors.get(part,color),level,max(.03,level*.15),source=cue)
        counts[component]=counts.get(component,0)+1
    # Each kit surface remains visible through genuine event complements.
    for component in ('KICK','SNARE','HI_HAT','TOM_HIGH','TOM_MID','TOM_FLOOR','CYMBAL_LEFT','CYMBAL_RIGHT','RIDE'):
        parts = kick_lanes if component=='KICK' and split_kick else (prefix+component+'_SURFACE',)
        for part in parts:
            cursor=0
            color=kick_colors.get(part,'#A8BECB')
            for a,b in sorted(list(windows.get(part,[]))):
                if a>cursor:emit(part,cursor,a,color,.25)
                cursor=max(cursor,b)
            if cursor<duration:emit(part,cursor,duration,color,.25)
    return dict(source='retained production band plan',component_events=counts,
        unresolved_events=unresolved,hi_hat_is_foot_only=True,
        cymbal_side='alternating left/right staging assignment; source side unverified',
        snare_hand='alternating visualization assignment; source hand unverified',
        event_timing_preserved=True,independent_component_ground_truth_verified=False)


def export_instruments(root, garden, plan, *, qualified_keyboard=False):
    duration = round(float(root.findtext('head/sequenceDuration')) * 1000)
    elements = root.find('ElementEffects')
    report = dict(source='retained production snowman_band plan', detected_instrument_identity_verified=False,
                  transposed_notes=0, models={})
    for model in garden.models:
        role = model.details.get('review_role')
        if role not in ('bass', 'guitar', 'piano', 'xylophone'):
            continue
        # Dedicated surface lanes own performance; remove generic BODY/notes
        # placement so source strings and keys cannot be hidden by broad effects.
        for el in list(elements):
            if el.get('name') == model.name or el.get('name','').startswith(model.name+'/'):
                elements.remove(el)
        displays = root.find('DisplayElements')
        for el in list(displays):
            if el.get('name') == model.name or el.get('name','').startswith(model.name+'/'):
                displays.remove(el)
        # xLights needs the real parent model in DisplayElements even when
        # every musical effect is placed on a dedicated submodel row.
        ET.SubElement(displays,'Element',type='model',name=model.name,visible='1',collapsed='1')
        parent=ET.SubElement(elements,'Element',type='model',name=model.name)
        ET.SubElement(parent,'EffectLayer')
        layers, windows = {}, {}
        def cue(part, source, color, strength=1, *, musical=True, gesture=False, hold=False):
            if not model.submodels.get(part):
                return False
            a, b = int(source['start_ms']), min(duration, int(source['end_ms']))
            if not 0 <= a < b <= duration:
                raise ValueError('Invalid production musician clock')
            source_end = b
            if gesture:
                # A source attack moves a hand; sustaining its key/string
                # must not pin the entire arm in the contact pose. Instrument
                # lighting above retains the full measured note interval.
                b = min(b, a + 90)
            if part not in layers:
                el=ET.SubElement(elements,'Element',name=model.name+'/'+part,type='model')
                layers[part]=ET.SubElement(el,'EffectLayer')
            level=max(.05,min(1,float(strength)))
            bright=round((.22+.78*level if musical else level)*100)
            e=add_effect(layers[part],a,b,'On',EffectTemplate(
                settings=f'E_TEXTCTRL_Eff_On_Start={bright},E_TEXTCTRL_Eff_On_End={max(3,round(bright*.28)) if musical and not hold else bright}',
                palette=f'C_BUTTON_Palette1={color},C_CHECKBOX_Palette1=1'))
            e.set('sourceMethod','retained_production_band_plan' if musical else 'nonmusical_instrument_visibility')
            if musical:
                e.set('sourceStartMs',str(a)); e.set('sourceEndMs',str(source_end))
            if gesture:
                e.set('sourceGesture', 'attack_contact')
            windows.setdefault(part,[]).append((a,b))
            return True
        counts=dict(source_events=0, mapped_events=0, unmapped_pitch_events=0, unmapped_events=[])
        def unmapped(source,reason):
            counts['unmapped_pitch_events']+=1
            counts['unmapped_events'].append(dict(start_ms=source['start_ms'],end_ms=source['end_ms'],
                pitch_midi=source.get('pitch_midi'),string_index=source.get('string_index'),reason=reason))
        key={'bass':'bassist','guitar':'guitarist','piano':'keyboardist','xylophone':'xylophonist'}[role]
        if role=='xylophone' and key not in plan.get('cues',{}):
            # Owner requests both pitched performers. Shared note evidence is
            # explicit choreography, never a claim of an isolated mallet stem.
            key='keyboardist'
        counts['source_lane']=key
        counts['arm_contact_omissions']=[]
        counts['arm_gestures'] = 0
        if qualified_keyboard and role=='piano':
            counts['keyboard_source_abstentions']=0
        last_contacts = {}
        if model.details.get('native_string_contacts'):
            from models.band_performance_scene import TUNINGS, string_assignment

            for source in sorted(plan.get('cues', {}).get(key, []), key=lambda e: e.get('source_start_ms', e['start_ms'])):
                counts['source_events'] += 1
                pitch = source.get('pitch_midi')
                kind = source.get('kind')
                if kind in ('chord_change', 'transition'):
                    continue
                assignment = string_assignment(round(pitch), role) if pitch is not None else None
                is_strum = role == 'guitar' and kind == 'strum'
                if assignment is None and not is_strum:
                    unmapped(source, 'Missing or out-of-range source pitch')
                    continue
                a = int(source.get('source_start_ms', source['start_ms'] - source.get('motion', {}).get('humanized_offset_ms', 0)))
                b = int(source.get('source_end_ms', source['end_ms']))
                if not 0 <= a < min(b, duration):
                    continue
                attack = dict(source, start_ms=a, end_ms=b)
                strength = source.get('velocity', source.get('expression', {}).get('brightness', .8))
                strings = range(len(TUNINGS[role])) if is_strum else (assignment[0],)
                mapped = False
                for string in strings:
                    mapped = cue(f'STRING_{string}', attack, '#FFF1AD', strength) or mapped
                counts['mapped_events'] += int(mapped)
                if assignment is not None:
                    string, fret = assignment
                    fret = round(fret / 2) * 2
                    part = f'ARM_FINGER_STRING_{string}_FRET_{fret}'
                    contacts = last_contacts.setdefault('FINGER', {})
                    contacts[a] = (part, attack)
                if kind in ('strum', 'picking', 'pluck'):
                    side = 'STRUM' if role == 'guitar' else 'PLUCK'
                    last_string = len(TUNINGS[role]) - 1
                    string = (0 if source.get('motion', {}).get('stroke') == 'upstroke' else last_string) if is_strum else assignment[0]
                    contacts = last_contacts.setdefault(side, {})
                    contacts[a] = (f'ARM_{side}_STRING_{string}', dict(attack, end_ms=min(b, a + (150 if is_strum else 110))))
            for side, contacts in last_contacts.items():
                starts = sorted(contacts)
                for i, a in enumerate(starts):
                    part, attack = contacts[a]
                    b = min(attack['end_ms'], starts[i + 1] if i + 1 < len(starts) else duration)
                    if b > a and cue(part, dict(attack, end_ms=b), '#D1B899', .95, hold=True):
                        counts['arm_gestures'] += 1
                        windows.setdefault(f'ARM_{side}_ACTIVE', []).append((a, min(b, duration)))
                    elif b > a:
                        counts['arm_contact_omissions'].append(dict(start_ms=a, part=part, reason='Unreachable native pose'))
            sources = []
        else:
            sources = sorted(plan.get('cues',{}).get(key,[]), key=lambda e: e['start_ms'])
            if role in ('bass', 'guitar'):
                counts['out_of_clip_events'] = 0
        gestures = set()
        claimed_contacts = set()
        last_mallet_side='RIGHT'
        for source in sources:
            counts['source_events']+=1
            level=source.get('velocity',source.get('expression',{}).get('brightness',.8))
            if role=='piano' and qualified_keyboard:
                from core.source_ownership import SourceOwnership, resolve_owner
                raw=source.get('source_owner')
                owner=SourceOwnership(**raw) if raw else None
                qualified=resolve_owner(owner if owner and owner.origin=='detected' else None,
                                        owner if owner and owner.origin=='estimated' else None)
                if qualified.performer!='keyboardist':
                    counts['keyboard_source_abstentions']+=1
                    continue
            if role in ('piano','xylophone'):
                pitch=float(source['pitch_midi'])
                if pitch != round(pitch):
                    unmapped(source,'Non-integer source MIDI pitch; no rounding/transposition'); continue
                parts=['NOTE_MIDI_'+str(round(pitch))]
            elif role=='bass':
                parts=['STRING_'+str(int(source.get('string_index',1))-1)]
            elif source.get('kind')=='chord_change':
                # A fret change alone is not an acoustic attack.
                continue
            elif source.get('kind')=='strum':
                parts=['STRING_'+str(i) for i in range(6)]
            else:
                pitch=source.get('pitch_midi',64)
                tuning=(40,45,50,55,59,64)
                possible=[i for i,p in enumerate(tuning) if 0 <= pitch-p <= 24]
                if not possible:
                    unmapped(source,'Pitch outside physical guitar string/fret range'); continue
                parts=['STRING_'+str(possible[-1])]
            if role in ('bass', 'guitar'):
                start, end = int(source['start_ms']), int(source['end_ms'])
                # Standard strings keep their humanized clock. A valid shifted
                # attack can land wholly beyond the clip; do not pull it back
                # onto the last frame. Let cue() clip tails and reject bad clocks.
                if end > start >= duration:
                    counts['out_of_clip_events'] += 1
                    continue
            mapped=any([cue(p,source,'#FFF1AD' if role!='piano' else '#81EDFF',level) for p in parts])
            counts['mapped_events']+=int(mapped)
            if not mapped:
                unmapped(source,'Authored instrument has no matching native note/string submodel')
            if mapped:
                if role=='xylophone':
                    pitch=round(source['pitch_midi'])
                    preferred='LEFT' if last_mallet_side=='RIGHT' else 'RIGHT'
                    candidates=[s for s in (preferred,last_mallet_side) if model.submodels.get(f'ARM_{s}_NOTE_{pitch}')]
                    if candidates:
                        side=candidates[0];last_mallet_side=side
                        cue(f'ARM_{side}_NOTE_{pitch}',source,'#C5D6DD',.9)
                        # Idle complements use the same real source windows.
                        windows.setdefault('ARM_'+side+'_ACTIVE',[]).append((int(source['start_ms']),min(duration,int(source['end_ms']))))
                    else:
                        counts['arm_contact_omissions'].append(dict(start_ms=source['start_ms'],pitch_midi=pitch,
                            reason='No reachable authored mallet contact pose'))
                elif role=='piano' and model.details.get('native_keyboard_contacts'):
                    pitch=int(source['pitch_midi'])
                    sides=[s for s in ('LEFT','RIGHT') if model.submodels.get(f'ARM_{s}_NOTE_{pitch}')]
                    if not sides:
                        counts['arm_contact_omissions'].append(dict(start_ms=source['start_ms'],pitch_midi=pitch,
                            reason='Source key outside the authored hand region or connected arm reach'))
                    else:
                        side=sides[0];attack=(side,int(source['start_ms']))
                        if attack not in claimed_contacts:
                            claimed_contacts.add(attack)
                            part=f'ARM_{side}_NOTE_{pitch}'
                            if cue(part,source,'#C5D6DD',.9,gesture=True):
                                counts['arm_gestures']+=1
                                a=int(source['start_ms']);b=min(duration,int(source['end_ms']),a+90)
                                active='ARM_'+side+'_ACTIVE'
                                previous=last_contacts.get(side)
                                if previous is not None and a<previous[2]:
                                    # One physical hand cannot occupy two note
                                    # poses. A new actual attack ends the old
                                    # contact; key sustain remains independent.
                                    previous[0].set('endTime',str(a))
                                    windows[active][-1]=(previous[1],a)
                                    windows[previous[3]][previous[4]]=(previous[1],a)
                                windows.setdefault(active,[]).append((a,b))
                                last_contacts[side]=(layers[part].findall('Effect')[-1],a,b,part,len(windows[part])-1)
                else:
                    side = ('LEFT' if source.get('pitch_midi',60)<66 else 'RIGHT') if role=='piano' else ('STRUM' if role=='guitar' else 'PLUCK')
                    part = 'ARM_'+side+'_ACTIVE'
                    interval = (part, int(source['start_ms']), min(duration,int(source['end_ms']),int(source['start_ms'])+90))
                    # Simultaneous chord notes share a physical hand gesture;
                    # each key illumination remains independently source timed.
                    if interval not in gestures:
                        gestures.add(interval)
                        counts['arm_gestures'] += int(cue(part,source,'#C5D6DD',.9,gesture=True))
        # Rest complements keep source-timed contact and idle poses exclusive.
        for part in model.submodels:
            if not part.endswith('_IDLE') or not part.startswith('ARM_'):
                continue
            active=part.removesuffix('_IDLE')+'_ACTIVE'
            cursor=0
            for a,b in sorted(windows.get(active,[])):
                if a>cursor:cue(part,dict(start_ms=cursor,end_ms=a),'#BFA485',.65,musical=False)
                cursor=max(cursor,b)
            if cursor<duration:cue(part,dict(start_ms=cursor,end_ms=duration),'#BFA485',.65,musical=False)
        for part,nodes in list(model.submodels.items()):
            if not nodes or not part.startswith(('NOTE_MIDI_','STRING_')):continue
            alias='INSTRUMENT_IDLE_'+part
            model.submodels[alias]=list(nodes)
            cursor=0
            for a,b in sorted(windows.get(part,[])):
                if a>cursor:cue(alias,dict(start_ms=cursor,end_ms=a),'#A8C1CE',.22,musical=False)
                cursor=max(cursor,b)
            if cursor<duration:cue(alias,dict(start_ms=cursor,end_ms=duration),'#A8C1CE',.22,musical=False)
        report['models'][model.name]=counts
    report['limitations']=['Pitch outside each authored instrument range is reported and omitted, never octave-folded',
                          'Native two-pose arm banks use fixed shoulders and source-bound attack contacts; continuous contact motion unverified',
                          'Mixed-bus production instrument labels are estimates, not isolated-stem ground truth']
    return report
