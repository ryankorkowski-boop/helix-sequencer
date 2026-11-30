"""Offline E08 mouth wiring diagnostic. Role references, not blind inference."""
import argparse
from itertools import groupby
from pathlib import Path
import hashlib
import json
import wave
import xml.etree.ElementTree as ET

import numpy as np

from core.native_face_instructions import face_template
from core.singing_face_discovery import detect_singing_faces
from tools.layout_bench.xlights_fseq import render_sequence_to_fseq
from tools.native_mouth_selectors import selectors
from tools.native_vocal_activity_bridge import observed_activity, audit_native
from tools.quality.native import read_frames
from xlights.xml_io import add_effect, materialize_native_effect_tables

NAMES = ("E08_Lead", "E08_Harmony")
FACE = "E08 original NodeRange"
SOURCES = ("01 - Extraordinary.wav", "vox_lead.wav", "vox_backing_chorus_l.wav",
           "vox_backing_chorus_r.wav", "vox_backing_verse.wav")
GRID = ("1,0,0,0,0,0,2","0,3,0,0,0,4,0","0,0,0,5,0,0,0",
        "0,6,7,8,9,10,0","0,0,11,12,13,0,0")
MOUTH = {"REST":"7-9","AI":"6,10-14","E":"6-10","O":"7,9,11-13"}

def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def xml(root, path):
    ET.indent(root)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)

def load_sources(folder, manifest):
    arrays = []
    for name in SOURCES:
        path = folder/name
        assert digest(path) == manifest[name]
        with wave.open(str(path), "rb") as f:
            assert f.getframerate() == 44100 and f.getsampwidth() == 2 and f.getnframes() == 5037984
            assert f.getnchannels() == (2 if not arrays else 1)
            arrays.append(np.frombuffer(f.readframes(f.getnframes()),dtype="<i2").reshape(-1,f.getnchannels()))
    return arrays

def layout(path):
    root = ET.Element("xrgb")
    models = ET.SubElement(root,"models")
    for i,name in enumerate(NAMES):
        grid = list(GRID)
        grid[-1] = "0,0,11,12,13,14,0"
        model=ET.SubElement(models,"model",name=name,DisplayAs="Custom",StringType="RGB Nodes",
            StartChannel=str(1+i*42),Controller="",LayoutGroup="Default",parm1="7",parm2="5",parm3="1",
            CustomWidth="7",CustomHeight="5",Depth="1",CustomModel=";".join(grid),
            WorldPosX=str(-6+i*12), WorldPosY="0", WorldPosZ="0",
            ScaleX="1",ScaleY="1",ScaleZ="1",PixelSize="2")
        ET.SubElement(model,"faceInfo",Name=FACE,Type="NodeRange",**{
          **{"Mouth-"+(k.lower() if k=="REST" else k):v for k,v in MOUTH.items()},"Eyes-Open":"3-4", "Eyes-Closed":"3-4",
          "FaceOutline":"1-2,5"})
    for tag in ("modelGroups","views","view_objects","palettes","layoutGroups","settings"):
        ET.SubElement(root,tag)
    xml(root,path)

def sequence(path, labels, model_layout, mode):
    root=ET.Element("xsequence",BaseChannel="1",FixedPointTiming="1",ModelBlending="true")
    head=ET.SubElement(root,"head")
    for key,val in dict(version="2026.18",author="Helix",song="Extraordinary",sequenceTiming="50 ms",
                       sequenceType="Media",sequenceDuration="3.000",mediaFile="excerpt.wav").items():
        ET.SubElement(head,key).text=val
    ET.SubElement(root,"nextid").text="100"
    for tag in ("ColorPalettes","EffectDB","DisplayElements","ElementEffects"):
        ET.SubElement(root,tag)
    definitions=detect_singing_faces(model_layout)
    for i,name in enumerate(NAMES):
        ET.SubElement(root.find("DisplayElements"),"Element",name=name,type="model",visible="1",collapsed="1")
        el=ET.SubElement(root.find("ElementEffects"),"Element",name=name,type="model")
        layer=ET.SubElement(el,"EffectLayer")
        shape = [("AI" if t[i] else "REST") for t in labels]
        if mode=="mirrored" and i==1:
            shape=[("AI" if t[0] else "REST") for t in labels]
        if mode=="address":
            shape=[("AI" if (k//10)%3==i else "REST") for k in range(60)]
        offset=0
        for mouth, group in groupby(shape):
            count=sum(1 for _ in group)
            cue={"target_model":name,"mouth_shape":"mouth_"+mouth,"face_definition":FACE}
            template=face_template(cue,definitions,"C_BUTTON_Palette1=#FFFFFF,C_CHECKBOX_Palette1=1")
            assert template is not None,(name,mouth)
            add_effect(layer,offset*50,(offset+count)*50,"Faces",template)
            offset+=count
    materialize_native_effect_tables(root)
    xml(root,path)

def prepare(folder,out,manifest):
    master,*voices=load_sources(folder,manifest)
    rms=[np.sqrt(np.mean((v[:(len(v)//2205)*2205].astype(np.float64).reshape(-1,2205)/32768)**2,axis=1)) for v in voices]
    states=(rms[0]>=0.01).astype(int)+2*(np.max(rms[1:],axis=0)>=0.01)
    rank=lambda i: (min(np.bincount(states[i:i+60],minlength=4)),
                     np.count_nonzero(np.diff(states[i:i+60])), -i)
    i=max(range(len(states)-59),key=rank)
    hits=states[i:i+60]
    labels=[[bool(x&1),bool(x&2)] for x in hits]
    out.mkdir(parents=True,exist_ok=True)
    with wave.open(str(out/"excerpt.wav"),"wb") as f:
        f.setparams((2,2,44100,0,"NONE","not compressed"))
        f.writeframes(master[i*2205:(i+60)*2205].tobytes())
    path=out/"xlights_rgbeffects.xml"
    layout(path)
    for mode in ("address","mirrored","role_inputs"):
        sequence(out/(mode+".xsq"),labels,path,mode)
    r=dict(source="AlbumDB / Extraordinary / CC BY 4.0 / McKenzie, Moliner Juanpere, Wright",
        source_md5_not_recomputed="Individual WAV SHA-256 matched previously verified manifest",
        sources_sha256=manifest, audio_sha256=digest(out/"excerpt.wav"),
        source_start_sample=i*2205,source_end_sample=(i+60)*2205,reference=labels,
        source_state_counts=dict(zip(("neither","lead_only","harmony_only","both"),map(int,np.bincount(hits,minlength=4)))),
        interpretation="Role filename plus fixed -40 dBFS 50 ms RMS; not physical singer identity or phoneme verification")
    (out/"source_receipt.json").write_text(json.dumps(r,indent=2)+"\n")
    return r

def run(out,r):
    path=out/"xlights_rgbeffects.xml"
    mouths={role:selectors(path,name,FACE)["channels"] for role,name in zip(("lead","harmony"),NAMES)}
    digest_by_trial={}; results={}
    for mode in ("address","mirrored","role_inputs"):
        fseq=out/(mode+".fseq")
        version=render_sequence_to_fseq(layout_xml=path,xsq_path=out/(mode+".xsq"),
          media_path=out/"excerpt.wav",fseq_path=fseq,show_dir=out/(mode+"_native"))
        assert "2026.18" in version,version
        observed,step,sha=observed_activity(fseq,mouths)
        assert (len(observed),step)==(60,50),(len(observed),step)
        digest_by_trial[mode]=sha
        if mode=="address":
            assert observed==[(k//10%3==0,k//10%3==1) for k in range(60)],observed
            payload,width,frames,_=read_frames(fseq)
            for k in range(frames):
                lit={j for j in range(width) if payload[k*width+j]}
                for n in range(2):
                    a=n*42
                    expected=MOUTH["AI"] if k//10%3==n else MOUTH["REST"]
                    from tools.native_mouth_selectors import nodes
                    assert {j for j in lit if a<=j<a+42}=={a+3*(node-1)+c for node in nodes(expected) for c in range(3)}, (k,n,lit)
            continue
        m=dict(schema="helix.native_mouth_audit_input.v1",reference_basis="independently_annotated",
            mouth_map_basis="verified_native_mouth_only",channel_index_base=0,mouth_channels=mouths,
            reference=r["reference"],frame_ms=50,fseq_sha256=sha)
        results[mode]=audit_native(fseq,m)
    report=dict(renderer=version,mouth_channels=mouths,fseq_sha256=digest_by_trial,audits=results,
        audio_sha256=r["audio_sha256"],status="reference_input_transport_only_not_blind_or_gate_a")
    (out/"native_report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
    truth=[tuple(row) for row in r["reference"]]
    assert observed_activity(out/"role_inputs.fseq",mouths)[0]==truth
    assert observed_activity(out/"mirrored.fseq",mouths)[0]!=truth

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("audio",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--prepare-only",action="store_true")
    args=p.parse_args()
    manifest=json.loads(Path("fixtures/diagnostic_audio/e08_albumdb_sources.json").read_text())
    hashes={Path(row["path"]).name:row["sha256"] for row in manifest}
    receipt=prepare(args.audio,args.output,hashes)
    if not args.prepare_only:
        run(args.output,receipt)
