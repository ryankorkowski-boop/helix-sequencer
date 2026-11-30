"""Download only five source-pinned public AlbumDB WAV members. Do not publish audio."""
import concurrent.futures as cf, pathlib, hashlib, json, re, struct, subprocess, zipfile
manifest=pathlib.Path('fixtures/diagnostic_audio/e08_albumdb_sources.json').resolve()
wanted=json.loads(manifest.read_text())
import os
output=pathlib.Path('source-audio')
output.mkdir(exist_ok=True)
os.chdir(output)
for archive,key in [('masters_stereo.zip','masters'),('stems_raw.zip','stems')]:
 subprocess.run(['curl','-fsS','--retry','2','--max-time','45','--max-filesize','1100000',
   '-D',key+'.hdr','-H','Range: bytes=-1048576',
   f'https://zenodo.org/records/19683001/files/{archive}?part=e08-native-tail',
   '-o',key+'.tail'],check=True)

def fetch(row):
 archive=row['archive']
 key='masters' if archive.startswith('masters') else 'stems'
 head=pathlib.Path(key+'.tail').read_bytes()
 total=int(re.search(r'content-range: bytes \d+-\d+/(\d+)',pathlib.Path(key+'.hdr').read_text(),re.I)[1])
 index=key+'.index.zip'
 with zipfile.ZipFile(index) as z: x=z.getinfo(row['member'])
 start=x.header_offset; end=start+30+2*65535+x.compress_size-1
 leaf=pathlib.Path(row['path']).name
 partial=pathlib.Path(leaf+'.part')
 url=f"https://zenodo.org/records/19683001/files/{archive}?part=dot-e08-{start}"
 r=subprocess.run(['curl','-fsS','--retry','2','--max-time','120','--max-filesize',str(end-start+1),'-D','-','-H',f'Range: bytes={start}-{end}',url,'-o',str(partial)],capture_output=True,check=True)
 assert f'content-range: bytes {start}-{end}/{total}' in r.stdout.decode().lower()
 raw=partial.read_bytes(); assert len(raw)==end-start+1 and raw[:4]==b'PK\x03\x04'
 n,e=struct.unpack_from('<HH',raw,26); assert raw[30:30+n].decode()==x.filename
 with open(leaf+'.sparse','wb') as f:
  f.seek(start);f.write(raw[:30+n+e+x.compress_size]);f.seek(total-len(head));f.write(head)
 with zipfile.ZipFile(leaf+'.sparse') as z: b=z.read(x.filename)
 assert hashlib.sha256(b).hexdigest()==row['sha256']
 pathlib.Path(leaf).write_bytes(b)
 pathlib.Path(leaf+'.sparse').unlink();partial.unlink()
 print(leaf, f'{x.CRC:08x}', row['sha256'],flush=True)
for key in ['masters','stems']:
 head=pathlib.Path(key+'.tail').read_bytes()
 total=int(re.search(r'content-range: bytes \d+-\d+/(\d+)',pathlib.Path(key+'.hdr').read_text(),re.I)[1])
 with open(key+'.index.zip','wb') as f: f.seek(total-len(head));f.write(head)
with cf.ThreadPoolExecutor(max_workers=3) as exe: list(exe.map(fetch,wanted))
