"""Local, content-addressed archive of already rendered ad images."""
from pathlib import Path
import hashlib,re
ROOT=Path(__file__).resolve().parent/'captures'/'media'
NAME=re.compile(r'^[0-9a-f]{64}\.png$')
MAX_IMAGE=5_000_000
MAX_ARCHIVE=50_000_000

def path_for(name):
    if not isinstance(name,str) or not NAME.fullmatch(name):return None
    p=ROOT/name
    return p if p.is_file() and not p.is_symlink() else None

def save_png(data):
    if not isinstance(data,bytes) or not data.startswith(b'\x89PNG\r\n\x1a\n') or len(data)>MAX_IMAGE:return ''
    name=hashlib.sha256(data).hexdigest()+'.png'
    ROOT.mkdir(parents=True,exist_ok=True)
    p=ROOT/name
    if not p.exists():p.write_bytes(data)
    return name

def clean_names(values):
    return list(dict.fromkeys(v for v in values if isinstance(v,str) and NAME.fullmatch(v)))[:12] if isinstance(values,list) else []

def bundle(packet):
    import io,json,zipfile
    names=list(dict.fromkeys(n for a in packet['ads'] for n in clean_names(a.get('media_files',[]))))
    included=[];missing=[];size=0;buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for n in names:
            p=path_for(n)
            if not p or p.stat().st_size>MAX_IMAGE or size+p.stat().st_size>MAX_ARCHIVE:missing.append(n);continue
            data=p.read_bytes();size+=len(data);z.writestr('media/'+n,data);included.append(n)
        z.writestr('research.json',json.dumps({**packet,'media_manifest':{'included':included,'missing_or_over_limit':missing}},ensure_ascii=False,indent=2))
    return buf.getvalue()
