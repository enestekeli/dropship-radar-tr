"""Local evidence clusters, not confirmed product identities or sales estimates."""
from collections import defaultdict,Counter
from datetime import date
from functools import lru_cache
from hashlib import sha256
from itertools import combinations
from urllib.parse import urlsplit,parse_qsl,urlencode
import re
from ad_quality import extract_fields
from metadata import fold,PRODUCT_PATH
from media_archive import path_for,MAX_IMAGE
try:
    from PIL import Image
except ImportError:
    Image=None

TRACKING={'fbclid','gclid','ttclid','msclkid','ref','ref_src','mc_cid','mc_eid'}
STOP=set('the a an and or of to for in with is it your you this that our now buy shop free shipping get off today limited stock sale only from on at und der die das ein eine mit fur sie jetzt kaufen de la le les un une et el los las para con het een van voor'.split())
MAX_PAIR_CHECKS=200000
MAX_VISUAL_FILES=2000

def product_url(url):
    try:
        p=urlsplit(url)
        if p.scheme not in ('http','https') or not p.hostname or not PRODUCT_PATH.search(p.path):return ''
        query=urlencode(sorted((k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if not k.lower().startswith('utm_') and k.lower() not in TRACKING))
        return p.netloc.lower()+p.path.rstrip('/')+('?' +query if query else '')
    except (ValueError,TypeError):return ''

def words(copy):
    return frozenset(w for w in re.findall(r'[^\W\d_]{3,}',fold(copy)) if w not in STOP)

def similarity(a,b):
    return len(a&b)/len(a|b) if a and b else 0.0

def hamming(a,b):return (a^b).bit_count()

@lru_cache(maxsize=4096)
def _fingerprint(filename,mtime,size):
    if Image is None or size>MAX_IMAGE:return None
    try:
        with Image.open(filename) as im:
            if im.width*im.height>16000000 or min(im.size)<80:return None
            gray=im.convert('L')
            if gray.getextrema()[1]-gray.getextrema()[0]<24:return None
            pixels=list(gray.resize((9,8)).getdata())
            bits=0
            for y in range(8):
                for x in range(8):bits=(bits<<1)|int(pixels[y*9+x]>pixels[y*9+x+1])
            if not 8<=bits.bit_count()<=56:return None
            return bits
    except Exception:return None

def fingerprint(path):
    try:
        st=path.stat()
        return _fingerprint(str(path),st.st_mtime_ns,st.st_size)
    except OSError:return None

def span(ad):
    if ad.get('active')!='yes':return None
    try:
        start=date.fromisoformat(str(ad.get('start_date','')))
        seen=date.fromisoformat(str(ad.get('observed_at',''))[:10])
        days=(seen-start).days
        return days if days>=0 else None
    except ValueError:return None

def evidence(ad,visual_cache):
    files=[]
    for name in ad.get('media_files',[]):
        p=path_for(name)
        if p is not None:
            files.append(name)
            if name not in visual_cache and len(visual_cache)<MAX_VISUAL_FILES:
                visual_cache[name]=fingerprint(p)
    urls={u for x in ad.get('landing_urls',[]) if (u:=product_url(x))}
    return {'ad':ad,'seller':fold(ad.get('advertiser','')),'urls':urls,'words':words(ad.get('ad_copy','')),'files':set(files),'hashes':{visual_cache[n] for n in files if visual_cache.get(n) is not None},'copy':ad.get('copy_hash') or ''}

def relation(a,b):
    """Strong cluster links require an ID or an unambiguous same-seller product URL.
    Creative/text similarities remain review suggestions, not automatic merges."""
    if a['ad']['ad_id']==b['ad']['ad_id']:return 'same_ad_id'
    if a['seller'] and a['seller']==b['seller'] and len(a['urls'])==len(b['urls'])==1 and a['urls']==b['urls']:return 'same_product_url'
    return ''

def suggested(a,b):
    shared=a['files']&b['files']
    text=similarity(a['words'],b['words'])
    same_seller=bool(a['seller'] and a['seller']==b['seller'])
    if shared:return ('exact_creative',1.0)
    if a['hashes'] and b['hashes']:
        distance=min(hamming(x,y) for x in a['hashes'] for y in b['hashes'])
        if distance<=6:return ('similar_creative',round(1-distance/64,3))
    if same_seller and min(len(a['words']),len(b['words']))>=8 and text>=.72:return ('similar_text',round(text,3))
    if same_seller and a['copy'] and a['copy']==b['copy'] and min(len(a['words']),len(b['words']))>=5:return ('same_copy',1.0)
    return None

def ad_ref(a):return str(a.get('country',''))+':'+str(a['ad_id'])

def summarize(group,reason):
    rows=[e['ad'] for e in group]
    refs=sorted(ad_ref(a) for a in rows)
    ids={str(a['ad_id']) for a in rows}
    active={str(a['ad_id']) for a in rows if a.get('active')=='yes'}
    countries=sorted({a['country'] for a in rows if a.get('country')})
    advertisers=sorted({str(a['advertiser']) for a in rows if a.get('advertiser')})
    files=sorted(set().union(*(e['files'] for e in group)))
    urls=sorted(set().union(*(e['urls'] for e in group)))
    durations=[v for a in rows if (v:=span(a)) is not None]
    longest=max(durations,default=None)
    copies={e['copy'] for e in group if e['copy']}
    best=max(rows,key=lambda a:(a.get('candidate_score',0),bool(a.get('media_files')),ad_ref(a)))
    reviewed=sorted({str(a['product']).strip() for a in rows if a.get('product') and str(a.get('review_required')).lower()=='false'})
    title=reviewed[0] if len(reviewed)==1 else (str(best.get('advertiser') or 'Reklam')+' · '+(urls[0].split('/')[-1].split('?')[0][:65] if len(urls)==1 else 'ürün adayı'))
    physical=any(a.get('candidate_kind')=='physical_candidate' for a in rows)
    parts={'physical_evidence':min(30,round(max(a.get('candidate_score',0) for a in rows)*.3)) if physical else 0,
           'distinct_ads':min(20,5*len(ids)),'distinct_copies':min(10,2*len(copies)),
           'countries':min(10,5*len(countries)),'observed_active_span':min(15,(longest or 0)//4),
           'product_link':10 if urls else 0,'local_creative':5 if files else 0}
    return {'id':sha256('|'.join(refs).encode()).hexdigest()[:20],'title':title,'reason':reason,'score':sum(parts.values()),'score_parts':parts,'records':len(rows),'unique_ids':len(ids),'active_ids':len(active),'countries':countries,'advertisers':advertisers,'longest_observed_days':longest,'distinct_copies':len(copies),'media_files':files,'product_urls':urls,'physical_candidate':physical,'reviewed_names':reviewed,'refs':refs,'ads':[{'ref':ad_ref(a),**{k:a.get(k) for k in ('url','advertiser','country','start_date','active','observed_at','candidate_kind','candidate_score','landing_urls','media_files','ad_copy','category_queries')}} for a in rows]}

def build_radar(ads):
    visual_cache={};by_id=defaultdict(list);excluded=0
    for raw in ads:
        a=extract_fields(raw)
        if not a.get('ad_id') or a.get('country')=='TR' or a.get('candidate_kind') not in ('physical_candidate','unclear'):
            excluded+=1;continue
        by_id[str(a['ad_id'])].append(evidence(a,visual_cache))
    # ID groups first. Merge only if every member has the same single
    # product URL and same nonempty seller, avoiding transitive bridge merges.
    buckets=defaultdict(list)
    for aid,group in sorted(by_id.items()):
        urls={next(iter(e['urls'])) for e in group if len(e['urls'])==1}
        sellers={e['seller'] for e in group}
        if len(urls)==1 and len(sellers)==1 and '' not in sellers and all(len(e['urls'])==1 for e in group):
            k=('url',next(iter(sellers)),next(iter(urls)))
        else:k=('id',aid)
        buckets[k].extend(group)
    clusters=[];evidence_groups=[]
    for k,group in sorted(buckets.items()):
        reason='same_product_url' if len({e['ad']['ad_id'] for e in group})>1 else ('same_ad_id' if len(group)>1 else 'single_ad')
        clusters.append(summarize(group,reason));evidence_groups.append(group)
    # Suggestions are bounded and kept separate; no inferred product identity.
    index=defaultdict(set);visual_indexes=[]
    for i,group in enumerate(evidence_groups):
        for e in group:
            if e['seller']:index[('seller',e['seller'])].add(i)
            for f in e['files']:index[('file',f)].add(i)
        if any(e['hashes'] for e in group):visual_indexes.append(i)
    pairs=set();truncated=False
    def add_pairs(seq):
        nonlocal truncated
        for i,j in combinations(sorted(seq),2):
            if len(pairs)>=MAX_PAIR_CHECKS:truncated=True;break
            pairs.add((i,j))
    for _,seq in sorted(index.items()):add_pairs(seq)
    add_pairs(visual_indexes)
    suggestions=[];checks=0
    for i,j in sorted(pairs):
        best=None
        for a in evidence_groups[i]:
            for b in evidence_groups[j]:
                if checks>=MAX_PAIR_CHECKS:truncated=True;break
                checks+=1
                hit=suggested(a,b)
                if hit and (best is None or hit[1]>best[1]):best=hit
            if checks>=MAX_PAIR_CHECKS:break
        if best:suggestions.append({'left':clusters[i]['id'],'right':clusters[j]['id'],'reason':best[0],'similarity':best[1]})
        if checks>=MAX_PAIR_CHECKS:break
    suggestions.sort(key=lambda s:(-s['similarity'],s['left'],s['right']))
    clusters.sort(key=lambda g:(not g['physical_candidate'],-g['score'],-g['unique_ids'],g['id']))
    return {'clusters':clusters,'suggestions':suggestions[:300],'suggestion_count':len(suggestions),'pair_limit_reached':truncated,'excluded_records':excluded,'eligible_records':sum(g['records'] for g in clusters),'visual_available':Image is not None,'visual_files_read':len(visual_cache),'visual_fingerprints':sum(v is not None for v in visual_cache.values()),'visual_limit_reached':len(visual_cache)>=MAX_VISUAL_FILES}
