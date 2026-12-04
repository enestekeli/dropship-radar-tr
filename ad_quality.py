"""Evidence-only extraction from already captured public ad card text and DOM."""
import re, hashlib
from collections import Counter
from datetime import datetime, date
from urllib.parse import urlsplit, parse_qs, urlunsplit
from radar import checked_url, normalize
from media_archive import clean_names, path_for
from metadata import metadata, candidate_evidence

MONTHS={name:i for i,name in enumerate('jan feb mar apr may jun jul aug sep oct nov dec'.split(),1)}
DATE_RE=re.compile(r'^Started running on (\d{1,2}) ([A-Za-z]+) (\d{4})$',re.I)
URL_RE=re.compile(r'https?://[^\s<>"\u200b]+',re.I)
DOMAIN_RE=re.compile(r'^(?:www\.)?(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}(?:/[^\s]*)?$')
GROUP_RE=re.compile(r'^(\d+) ads use this creative and text$',re.I)
MARKETPLACES={'aliexpress','alibaba com','alibaba','amazon','amazon fashion eu','temu','joybuy deutschland','ebay','ikea','about you'}
SERVICES={'paypal','mobile de','uber eats','national express','glowify app selfie enhancer filters'}
RESTRICTED_RE=re.compile(r'confirm your age by logging in|log in to confirm your age|age.restricted content',re.I)
NONSTORE_RE=re.compile(r'\b(?:fachverband|industry association|trade association|professional association)\b',re.I)
APP_DOMAINS=('play.google.com','apps.apple.com','itunes.apple.com')
APP_NAME=re.compile(r'\b(?:app|software|ai avatar|selfie enhancer|photo editor|vpn)\b',re.I)
META_HOSTS=('facebook.com','fb.com','instagram.com','messenger.com')
def host_is(host,domain):return host==domain or host.endswith('.'+domain)

def external_url(value):
    try:
        if not isinstance(value,str) or not checked_url(value):return ''
        p=urlsplit(value);host=(p.hostname or '').lower()
        if host in ('l.facebook.com','lm.facebook.com') and p.path=='/l.php':
            value=parse_qs(p.query).get('u',[''])[0]
            if not checked_url(value):return ''
            p=urlsplit(value);host=(p.hostname or '').lower()
        if not host or any(host_is(host,d) for d in META_HOSTS):return ''
        return urlunsplit((p.scheme,p.netloc,p.path,p.query,''))
    except ValueError:return ''

def image_url(value):
    try:
        if not isinstance(value,str) or not checked_url(value):return ''
        p=urlsplit(value)
        return value if p.scheme=='https' and p.hostname else ''
    except ValueError:return ''

def unique(values):return list(dict.fromkeys(v for v in values if v))
def extract_fields(ad):
    raw=str(ad.get('raw_text') or '')
    lines=[s.strip() for s in raw.replace('\u200b','').splitlines() if s.strip()]
    out=dict(ad)
    advertiser,start,active,versions,sponsored=metadata(lines)
    for k,v in [('advertiser',advertiser),('start_date',start),('active',active)]:
        if not out.get(k) and v:out[k]=v
    if not out.get('creative_ad_count') and versions is not None:out['creative_ad_count']=versions
    if sponsored is not None:
        content=lines[sponsored+1:]
        out['ad_copy']='\n'.join(content)[:10000]
        # Exact normalized copy fingerprint, not proof of identical images or product.
        canonical=re.sub(r'\b\d+:\d+\s*/\s*\d+:\d+\b','',out['ad_copy'])
        canonical=re.sub(r'\s+',' ',canonical).strip().casefold()
        if canonical:
            key=(normalize(out.get('advertiser',''))+'|'+canonical).encode()
            out['copy_hash']=hashlib.sha256(key).hexdigest()[:24]
    links=out.get('landing_urls') or []
    if not isinstance(links,list):links=[]
    links=unique([external_url(u) for u in links]+[external_url(u.rstrip('.,;!?)\u201d')) for u in URL_RE.findall(raw)])
    out['landing_urls']=links[:20]
    domains=unique([(urlsplit(u).hostname or '').lower() for u in links]+[line.lower().split('/')[0] for line in lines[sponsored+1:] if DOMAIN_RE.fullmatch(line)] if sponsored is not None else [(urlsplit(u).hostname or '').lower() for u in links])
    out['display_domains']=domains[:20]
    images=out.get('image_urls') or []
    if not isinstance(images,list):images=[]
    out['image_urls']=unique(image_url(u) for u in images)[:12]
    out['media_files']=clean_names(out.get('media_files',[]))
    brand=normalize(out.get('advertiser',''))
    app_link=any(host_is(d,host) for d in out['display_domains'] for host in APP_DOMAINS)
    if RESTRICTED_RE.search(raw):tag='restricted_candidate'
    elif brand in MARKETPLACES or brand.startswith(('amazon ','aliexpress ','temu ')):tag='marketplace_or_large_brand'
    elif brand in SERVICES or NONSTORE_RE.search(str(out.get('advertiser',''))) or (APP_NAME.search(str(out.get('advertiser',''))) and (app_link or re.search(r'\b(?:install now|app download|download the app|installieren)\b',raw,re.I))):tag='service_candidate'
    elif sponsored is None or not out.get('ad_copy'):tag='unclear'
    else:tag='review_candidate'
    out['discovery_tag']=tag
    out['app_store_evidence']=app_link and bool(APP_NAME.search(str(out.get('advertiser',''))) or re.search(r'\b(?:install now|download the app|installieren)\b',raw,re.I))
    out.update(candidate_evidence(out))
    return out

def quality_report(ads):
    ads=[extract_fields(a) for a in ads]
    by_id={}
    for a in ads:
        if a.get('ad_id'):by_id.setdefault(str(a['ad_id']),set()).add(a.get('country',''))
    counts=Counter(a.get('discovery_tag','unclear') for a in ads)
    sellers=Counter(a.get('advertiser') for a in ads if a.get('advertiser'))
    hashes=Counter(a['copy_hash'] for a in ads if a.get('copy_hash'))
    fields=('raw_text','advertiser','start_date','active','landing_urls','image_urls','media_files','copy_hash')
    return {'total':len(ads),'unique_ad_ids':len(by_id),'multi_country_ids':sum(len(c)>1 for c in by_id.values()),'fields':{k:sum(bool(a.get(k)) if k!='media_files' else any(path_for(n) for n in a.get(k,[])) for a in ads) for k in fields},'tags':dict(counts),'candidate_kinds':dict(Counter(a['candidate_kind'] for a in ads)),'priority_count':sum(a['candidate_kind']=='physical_candidate' and a['candidate_score']>=50 for a in ads),'top_advertisers':[{'name':n,'count':c} for n,c in sellers.most_common(15)],'copy_groups':sum(v>1 for v in hashes.values()),'unique_copy_hashes':len(hashes)}
