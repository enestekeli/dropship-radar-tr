"""Local, content-addressed archive of already rendered ad images."""
from pathlib import Path
import hashlib,re
ROOT=Path(__file__).resolve().parent/'captures'/'media'
NAME=re.compile(r'^[0-9a-f]{64}\.(?:png|jpg|webp|gif)
MAX_IMAGE=5_000_000
MAX_ARCHIVE=50_000_000

def path_for(name):
    if not isinstance(name,str) or not NAME.fullmatch(name):return None
    p=ROOT/name
    return p if p.is_file() and not p.is_symlink() else None

def image_extension(data):
    if not isinstance(data,bytes) or len(data)>MAX_IMAGE:return ''
    if len(data)>=24 and data.startswith(b'\x89PNG\r\n\x1a\n') and data[12:16]==b'IHDR':return 'png'
    if len(data)>=4 and data.startswith(b'\xff\xd8\xff') and data.endswith(b'\xff\xd9'):return 'jpg'
    if len(data)>=20 and data[:4]==b'RIFF' and data[8:12]==b'WEBP' and data[12:16] in (b'VP8 ',b'VP8L',b'VP8X'):return 'webp'
    if len(data)>=14 and data[:6] in (b'GIF87a',b'GIF89a') and data.endswith(b';'):return 'gif'
    return ''

def mime_for(name):
    return MIME.get(name.rsplit('.',1)[-1],'application/octet-stream')

def save_image(data):
    ext=image_extension(data)
    if not ext:return ''
    name=hashlib.sha256(data).hexdigest()+'.'+ext
    ROOT.mkdir(parents=True,exist_ok=True)
    p=ROOT/name
    if not p.exists():p.write_bytes(data)
    return name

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
)
MIME={'png':'image/png','jpg':'image/jpeg','webp':'image/webp','gif':'image/gif'}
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
