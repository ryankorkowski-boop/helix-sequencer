"""Read xLights' real FSEQ output. Sparse omitted addresses are zero."""
from __future__ import annotations
import argparse
from collections import Counter
import json
from pathlib import Path
from struct import unpack_from
import sys
import xml.etree.ElementTree as ET

from gp_show_sequence import UNAVAILABLE


def read(path):
    b=Path(path).read_bytes()
    if b[:4] not in (b'PSEQ',b'FSEQ'):
        raise ValueError("not an FSEQ")
    data_offset=unpack_from('<H',b,4)[0]
    channels, frames = unpack_from('<II',b,10)
    if b[7] == 1:
        raw=b[data_offset:data_offset+frames*channels]
        ranges=[(0, channels)]
    elif b[7] == 2:
        compression=b[20]&15
        blocks=b[21] | ((b[20]>>4)<<8)
        sparse=b[22]
        ranges=[]
        p=32+blocks*8
        for _ in range(sparse):
            ranges.append(tuple(int.from_bytes(b[p+i:p+i+3],'little') for i in (0,3)));p+=6
        if not ranges: ranges=[(0,channels)]
        if compression==0:
            raw=b[data_offset:data_offset+frames*channels]
        else:
            raw=b'';p=data_offset
            if compression==1:
                import zstandard
            elif compression==2:
                import zlib
            else:
                raise ValueError(f"unknown FSEQ compression {compression}")
            for j in range(blocks):
                _,n=unpack_from('<II',b,32+8*j)
                if not n: continue
                comp=b[p:p+n];p+=n
                if compression==1:
                    with zstandard.ZstdDecompressor().stream_reader(comp) as rdr: raw+=rdr.read()
                else: raw+=zlib.decompress(comp)
    else:
        raise ValueError(f'unsupported FSEQ version {b[7]}')
    if len(raw)!=channels*frames or sum(n for _,n in ranges)!=channels:
        raise ValueError(('invalid native frame sizes',path,len(raw),channels,frames,ranges))
    width=272 if max(base+n for base,n in ranges)>256 else 256
    assert all(0<=base<width and base+n<=width for base,n in ranges)
    normalized=[]
    for i in range(frames):
        decoded=bytearray(width);offset=i*channels
        for base,n in ranges:
            decoded[base:base+n]=raw[offset:offset+n]
            offset+=n
        normalized.append(bytes(decoded))
    return normalized,b[18],ranges


def audit(path, diagnostic=None, xsq=None):
    frames,frame_ms,ranges=read(path)
    energized={i+1 for i in range(len(frames[0])) if any(r[i] for r in frames)}
    assert not energized & UNAVAILABLE
    occupied=[sum(v>8 for v in r) for r in frames]
    group_together=0
    for prev,cur in zip(frames,frames[1:]):
        raised=sum(cur[i]-prev[i]>=32 for i in range(256) if i+1 not in UNAVAILABLE)
        group_together+=int(raised>=.70*(256-len(UNAVAILABLE)))
    diag_result=None
    if diagnostic and xsq:
        root=ET.parse(xsq).getroot()
        layout=ET.parse(Path(xsq).parent/'xlights_rgbeffects.xml').getroot()
        by_name={m.get("name"):int(m.get("StartChannel")) for m in layout.find("models")}
        expected=[]
        for elem in root.find('ElementEffects'):
            for e in elem.findall('.//Effect'):
                if e.get('name')=='On':
                    expected.append((by_name[elem.get('name')],int(e.get('startTime')),int(e.get('endTime'))))
        for i,row in enumerate(frames):
            right={ch for ch,a,b in expected if a<=i*frame_ms<b}
            actual={j+1 for j,v in enumerate(row) if v}
            assert right==actual,(diagnostic,i,right^actual)
        diag_result=dict(match=True,checked_cues=len(expected))
    both=[]; diff=[]; either=0
    for r in frames:
        n,a=r[192:208],r[208:224][::-1]
        either+=int(any(n) or any(a));both.append(sum(bool(u) and bool(v) for u,v in zip(n,a)))
        diff.append(sum(bool(u)!=bool(v) for u,v in zip(n,a)))
    return dict(frames=len(frames),frame_ms=frame_ms,stored_ranges_zero_based=ranges,live_addresses=len(energized),
                retired_and_unresolved_energized=sorted(energized & UNAVAILABLE),
                min_active=min(occupied),median_active=sorted(occupied)[len(occupied)//2],max_active=max(occupied),
                broad_simultaneous_rises=group_together,piano_frames_active=either,
                piano_mirrored_active_pairs=sum(both),piano_mirrored_activation_mismatches=sum(diff),diagnostic=diag_result)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("fseq");p.add_argument("--diagnostic")
    p.add_argument("--xsq");args=p.parse_args()
    print(json.dumps(audit(args.fseq,args.diagnostic,args.xsq),indent=2))
