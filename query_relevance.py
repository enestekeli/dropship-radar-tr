"""Conservative lexical relevance from already captured ad evidence, no network."""
import re, unicodedata
from urllib.parse import urlsplit, unquote

def fold(value):
    return ' '.join(re.sub(r'[^a-z0-9]+',' ',''.join(c for c in unicodedata.normalize('NFKD',str(value or '').casefold()) if not unicodedata.combining(c))).split())

# Generic words alone never establish product relevance.
GENERIC=set('under the a an of for to in on with and reusable adjustable foldable portable space saving organizer organiser storage tool tools holder clips clip brush cleaner cleaning management support rack accessory set kit product rangement organisateur support outil brosse boite gain de place pour avec organizer organizador soporte cepillo herramienta para con opbergen houder reiniger bürste halter verstellbar wiederverwendbar unter mit fur'.split())
ALIASES={
 'under sink':('under the sink','under sink','sink cabinet','under cabinet sink'),
 'pet hair':('pet hair','dog hair','cat hair','pet fur','dog fur','cat fur'),
 'window track':('window track','window tracks','window groove','window grooves','sliding window rail'),
 'seat gap':('seat gap','seat gaps','between seats','between car seats'),
 'drain hair':('drain hair','hair drain','shower drain','drain strainer'),
 'cable management':('cable management','cord management','cable organizer','cord organizer'),
 'pot lid':('pot lid','pot lids','pan lid','pan lids','lid rack'),
 'jar opener':('jar opener','jar opening','jar lids','open jars'),
 'furniture moving':('furniture moving','move furniture','furniture sliders'),
 'slow feeder':('slow feeder','slow feeding','anti gulp','anti schling'),
 'laptop stand':('laptop stand','notebook stand','laptop riser'),
 'paw cleaner':('paw cleaner','paw cleaning','clean paws'),
 'unter spule':('unter spule','unter der spule','spulenunterschrank'),
}
def stem(word):
    if len(word)>5 and word.endswith('ies'):return word[:-3]+'y'
    if len(word)>4 and word.endswith('s') and not word.endswith(('ss','us','is')):return word[:-1]
    return word

def phrase_present(text,phrase):
    return ' '+fold(phrase)+' ' in ' '+text+' '

def evidence_text(ad):
    # Never match the search URL, keyword, advertiser name, or library chrome.
    copy=str(ad.get('ad_copy') or '')[:10000]
    paths=[]
    for url in ad.get('landing_urls') or []:
        try:
            parsed=urlsplit(url)
            if parsed.scheme in ('http','https') and parsed.hostname:
                paths.append(unquote(parsed.path)[:1000])
        except (ValueError,TypeError):pass
    return fold(' '.join([copy,*paths])),fold(copy)

def relevance(ad,query):
    q=fold(query)
    text,copy=evidence_text(ad)
    if not q or not text:return {'state':'uncertain','reason':'Ürün metni veya sorgu yetersiz','matches':[]}
    tokens={stem(x) for x in text.split()}
    words=[stem(x) for x in q.split() if len(x)>=3]
    anchors={stem(x) for x in q.split() if len(x)>=3 and x not in GENERIC}
    matched=sorted(anchors & tokens)
    if anchors and phrase_present(text,q):
        return {'state':'relevant','reason':'Ürün sorgusu metin/ürün yolunda bulundu','matches':matched}
    for phrase,variants in ALIASES.items():
        if phrase_present(q,phrase) and any(phrase_present(text,v) for v in variants):
            return {'state':'relevant','reason':'Ürün işlevi eş anlamlı ifadeyle eşleşti','matches':matched}
    all_hits=set(words)&tokens
    # Multiword queries require specific anchors, not just generic category words.
    if len(matched)>=2 and len(matched)/len(anchors)>=.66:
        return {'state':'relevant','reason':'Birden çok ayırt edici sorgu sözcüğü eşleşti','matches':matched}
    if len(anchors)==1 and matched and (len(all_hits)>=2 or (len(words)==1 and len(words[0])>=7)):
        return {'state':'relevant','reason':'Ayırt edici ürün sözcüğü eşleşti','matches':matched}
    if len(copy.split())>=12 and anchors and not matched:
        return {'state':'unmatched','reason':'Yeterli metinde ayırt edici sorgu sözcüğü bulunamadı','matches':[]}
    return {'state':'uncertain','reason':'Eşleşme zayıf; görsel veya manuel inceleme gerekli','matches':matched}

def observations(ad):
    raw=ad.get('category_queries') or []
    if not isinstance(raw,list):return []
    return list(dict.fromkeys(x.strip() for x in raw if isinstance(x,str) and 0<len(x.strip())<=120))[:50]

def relevance_summary(ad):
    terms=observations(ad)
    if not terms:return {'state':'untracked','reason':'Kategori sorgusu kaydedilmemiş','queries':[]}
    rows=[{'query':q,**relevance(ad,q)} for q in terms]
    best=next((x for x in rows if x['state']=='relevant'),None) or next((x for x in rows if x['state']=='uncertain'),None) or rows[0]
    return {'state':best['state'],'reason':best['reason'],'queries':rows}
