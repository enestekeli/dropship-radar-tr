"""Conservative multilingual metadata and evidence ranking; no external requests."""
import re
import unicodedata
from datetime import date
from urllib.parse import urlsplit

def fold(text):
    return ''.join(c for c in unicodedata.normalize('NFKD',str(text).casefold()) if not unicodedata.combining(c)).strip()

def line_key(text):
    return re.sub(r'\s+',' ',fold(text)).strip(' :')

ACTIVE={'active','aktiv','actif','activa','activo','actief','aktif'}
INACTIVE={'inactive','inaktiv','inactif','inactiva','inactivo','inactief','aktif degil','pasif'}
SPONSORED={'sponsored','gesponsert','sponsorise','sponsorisee','patrocinado','patrocinada','gesponsord','sponsorlu'}
MONTH_NAMES=(
    'jan january januar janvier januari enero ocak',
    'feb february februar fevrier februari febrero subat',
    'mar march marz maerz marz mars maart mrt marzo mart',
    'apr april avril abril nisan',
    'may mai mei mayo mayis',
    'jun june juni juin junio haziran',
    'jul july juli juillet julio temmuz',
    'aug august aout augustus agosto agustos',
    'sep sept september septembre septiembre setiembre eylul',
    'oct october okt oktober octobre octubre ekim',
    'nov november novembre noviembre kasim',
    'dec december dez dezember decembre diciembre aralik',
)
MONTHS={name:i for i,names in enumerate(MONTH_NAMES,1) for name in names.split()}
DATE_PREFIX=re.compile(r'^(?:started running on|seit dem|geschaltet seit|auslieferung seit|diffusion commencee le|diffusee depuis le|diffusion depuis le|inicio de circulacion|en circulacion desde el|en circulacion desde|empez[oó] a circular el|wordt weergegeven sinds|gestart op|yayinlanmaya baslama tarihi)\s*:?\s*')
DAY_MONTH=re.compile(r'(\d{1,2})\.?\s+(?:de\s+)?([a-z]+)\.?\s+(?:de\s+)?(\d{4})')
MONTH_DAY=re.compile(r'([a-z]+)\.?\s+(\d{1,2}),?\s+(\d{4})')
NUM_DATE=re.compile(r'(\d{1,2})\.(\d{1,2})\.(\d{4})')
ISO_DATE=re.compile(r'(\d{4})-(\d{2})-(\d{2})')
HEADER=re.compile(r'^(?:library id|library identifier|bibliothek[s-]*id|id de la bibliotheque|id de biblioteca|bibliotheek-id|kutuphane (?:kodu|kimligi)|platforms|plattformen|plateformes|plataformas|platformen|see (?:ad|summary) details|details ansehen|voir les details|ver detalles)(?:\b|:)')
GROUP=re.compile(r'^(\d+)\s+(?:ads use this creative and text|anzeigen verwenden dieses werbemittel und diesen text|publicites utilisent ce contenu publicitaire et ce texte|anuncios usan este contenido y texto|advertenties gebruiken dit advertentiemateriaal en deze tekst)$')

def parse_date(text):
    value=line_key(text)
    prefix=DATE_PREFIX.match(value)
    if not prefix:return ''
    value=value[prefix.end():].strip()
    try:
        m=DAY_MONTH.fullmatch(value)
        if m:return date(int(m[3]),MONTHS[m[2]],int(m[1])).isoformat()
        m=MONTH_DAY.fullmatch(value)
        if m:return date(int(m[3]),MONTHS[m[1]],int(m[2])).isoformat()
        m=NUM_DATE.fullmatch(value)
        if m:return date(int(m[3]),int(m[2]),int(m[1])).isoformat()
        m=ISO_DATE.fullmatch(value)
        if m:return date(int(m[1]),int(m[2]),int(m[3])).isoformat()
    except (ValueError,KeyError):pass
    return ''

def metadata(lines):
    sponsored=next((i for i,line in enumerate(lines) if line_key(line) in SPONSORED),None)
    header=lines[:sponsored] if sponsored is not None else lines[:20]
    statuses=set(); dates=set(); versions=None
    for i,line in enumerate(header[:20]):
        key=line_key(line)
        if i<8:
            if key in ACTIVE:statuses.add('yes')
            if key in INACTIVE:statuses.add('no')
        if i<16:
            day=parse_date(line)
            if day:dates.add(day)
        m=GROUP.fullmatch(key)
        if m:versions=int(m[1])
    advertiser=''
    if sponsored is not None and sponsored>0:
        candidate=lines[sponsored-1];key=line_key(candidate)
        if len(candidate)<=160 and key not in ACTIVE|INACTIVE|SPONSORED and not HEADER.match(key) and not DATE_PREFIX.match(key) and not GROUP.fullmatch(key) and not key.startswith(('http://','https://')):
            advertiser=candidate
    return advertiser,next(iter(dates)) if len(dates)==1 else '',next(iter(statuses)) if len(statuses)==1 else '',versions,sponsored

PRODUCT_PATH=re.compile(r'/(?:products?|produkt(?:e)?|produits?|productos?|artikelen|artikel|p|dp)/[^/]+',re.I)
PHYSICAL=re.compile(r'\b(?:lamp|light|brush|bottle|bag|tool|organizer|holder|cleaner|pillow|blanket|shoes|socks|jacket|toy|kettle|notebook|charger|vacuum|gloves|lampe|burste|tasche|werkzeug|kissen|schuhe|jouet|brosse|sac|lampara|cepillo|bolsa|almohada|speelgoed|borstel|kussen)\b')
OFFER=re.compile(r'\b(?:shop now|buy now|free shipping|money back|add to cart|limited stock|jetzt kaufen|kostenloser versand|acheter maintenant|livraison gratuite|compra ahora|envio gratis|bestel nu|gratis verzending)\b')
DIGITAL=re.compile(r'\b(?:online course|digital download|ebook|e-book|software subscription|download our app|install the app|cours en ligne|curso online|online kurs|digitale download)\b')
SERVICE=re.compile(r'\b(?:book your appointment|book a consultation|request a quote|apply for a loan|insurance quote|flight tickets|termin buchen|devis gratuit|reserva tu cita)\b')

def candidate_evidence(ad):
    text=fold(ad.get('ad_copy',''))
    tag=ad.get('discovery_tag')
    links=ad.get('landing_urls',[])
    path=any(PRODUCT_PATH.search(urlsplit(u).path) for u in links)
    physical=bool(PHYSICAL.search(text))
    offer=bool(OFFER.search(text))
    reasons=[];score=0
    if tag=='restricted_candidate':kind='restricted'
    elif tag=='marketplace_or_large_brand':kind='marketplace'
    elif ad.get('app_store_evidence'):kind='app'
    elif tag=='service_candidate':kind='service'
    elif DIGITAL.search(text) and not (physical or path):kind='digital'
    elif SERVICE.search(text) and not (physical or path):kind='service'
    elif physical or path:kind='physical_candidate'
    else:kind='unclear'
    for condition,points,reason in (
        (path,30,'product_path'),(physical,25,'physical_term'),(offer,10,'commerce_language'),
        (bool(links),10,'external_link'),(bool(ad.get('image_urls') or ad.get('media_files')),10,'creative_reference'),
        (ad.get('active')=='yes',5,'observed_active'),(bool(ad.get('start_date')),5,'start_date'),
        (bool(ad.get('advertiser')),5,'advertiser')):
        if condition:score+=points;reasons.append(reason)
    if kind in ('restricted','marketplace','app','service','digital'):score=0
    elif kind=='unclear':score=min(score,39)
    return {'candidate_kind':kind,'candidate_score':score,'candidate_signals':reasons}
