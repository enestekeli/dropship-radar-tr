"""Local, evidence-first product research engine. Prices are TRY, VAT-inclusive inputs."""
import csv, io, re, json, math, unicodedata
from datetime import date, datetime, timezone
from urllib.parse import urlencode, urlparse
from defusedxml import ElementTree as ET

SUPPLIERS = [('BEZOS','https://bezos.com.tr/'),('BayilikXML','https://www.bayilikxml.com/'),('Toptancı XML','https://www.toptancixml.com/'),('ABCtoptan','https://abctoptan.com.tr/'),('Kargolat','https://www.kargolat.com/'),('Toptanci.com','https://www.toptanci.com/'),('Droptedarik','https://www.droptedarik.com/')]

def now(): return datetime.now(timezone.utc).isoformat()
def normalize(s):
    s=str(s).lower().replace('ı','i'); s=unicodedata.normalize('NFKD',s)
    return ' '.join(re.findall(r'[a-z0-9]+',''.join(c for c in s if not unicodedata.combining(c))))
def number(v):
    if v is None or str(v).strip()=='': return None
    s=str(v).strip().replace('₺','').replace('TL','').replace(' ','')
    if ',' in s: s=s.replace('.','').replace(',','.')
    try: x=float(s)
    except ValueError: return None
    return x if math.isfinite(x) and x>=0 else None

def checked_url(s):
    u=urlparse(str(s or '')); return str(s) if u.scheme in ('http','https') and u.netloc and not u.username else ''

def csv_rows(raw):
    return list(csv.DictReader(io.StringIO(raw.lstrip('\ufeff'))))

def xml_rows(raw, mapping):
    root=ET.fromstring(raw)
    path=mapping.get('item','product'); nodes=[root] if root.tag==path else root.findall('.//'+path)
    result=[]
    for node in nodes:
        row={k:node.findtext(v,default='') for k,v in mapping.items() if k!='item' and v}
        result.append(row)
    return result

def overlap(a,b):
    x,y=set(normalize(a).split()),set(normalize(b).split())
    return len(x&y)/len(x|y) if x and y else 0

def match(product,row):
    a,b=str(product.get('barcode','')).strip(),str(row.get('barcode','')).strip()
    if a and b: return (1,'barcode') if a==b else (0,'barcode_mismatch')
    score=overlap(product.get('name',''),row.get('name',''))
    return score,'name_review'

def offers(product, rows, volume=100):
    out=[]
    for row in rows:
        score,method=match(product,row)
        if score<.55: continue
        price,shipping,fee,annual,moq=[number(row.get(k)) for k in ('price','shipping','drop_fee','annual_fee','moq')]
        # Do not treat missing costs as zero. Require explicit VAT-inclusive flag.
        complete=all(v is not None for v in (price,shipping,fee,annual,moq)) and str(row.get('vat_included','')).lower() in ('yes','true','1','evet')
        cost=round(price+shipping+fee+annual/max(1,volume),2) if complete else None
        stock=number(row.get('stock'))
        eligible=complete and moq==1 and stock is not None and stock>0 and str(row.get('dropship','')).lower() in ('yes','true','1','evet') and bool(checked_url(row.get('url'))) and (method=='barcode' or str(row.get('confirmed_match','')).lower() in ('yes','true','1','evet'))
        out.append({**row,'url':checked_url(row.get('url')),'match_score':round(score,2),'match_method':method,'unit_cost':cost,'eligible':eligible})
    return sorted(out,key=lambda x:(x['unit_cost'] is None,x['unit_cost'] if x['unit_cost'] is not None else float('inf')))

def ad_signals(product,ads):
    found={}
    for a in ads:
        if a.get('country','').upper()=='TR' or overlap(product.get('name',''),a.get('product',''))<.75: continue
        key=a.get('ad_id') or a.get('url')
        if not key: continue
        found[key]=a
    active=[a for a in found.values() if str(a.get('active','')).lower() in ('yes','true','1','evet') and str(a.get('review_required','')).lower() not in ('yes','true','1','evet')]
    ages=[]
    for a in active:
        try: ages.append(max(0,(date.today()-date.fromisoformat(a['start_date'])).days))
        except (ValueError,KeyError): pass
    return {'ads':len(found),'active':len(active),'advertisers':len({normalize(a.get('advertiser','')) for a in active if a.get('advertiser')}),'longest_active_days':max(ages) if ages else None,'countries':sorted({a.get('country') for a in found.values() if a.get('country')}),'evidence':list(found.values())}

def economics(sale,cost,cpa,commission,payment,returns,other):
    vals=[number(x) for x in (sale,cost,cpa,commission,payment,returns,other)]
    if any(x is None for x in vals): return None
    sale,cost,cpa,commission,payment,returns,other=vals
    if sale<=0 or commission+payment>100: return None
    # returns is expected TRY reserve/order; other includes estimated net VAT burden etc.
    break_even=sale-cost-sale*(commission+payment)/100-returns-other
    profit=break_even-cpa
    return {'profit':round(profit,2),'margin_pct':round(100*profit/sale,2),'break_even_cpa':round(break_even,2),'break_even_roas':round(sale/break_even,2) if break_even>0 else None}

def search_links(name):
    def google(q):return 'https://www.google.com/search?'+urlencode({'q':q})
    links=[{'name':'Meta TR','url':'https://www.facebook.com/ads/library/?'+urlencode({'active_status':'active','ad_type':'all','country':'TR','q':name,'search_type':'keyword_unordered'})},{'name':'Google Trends TR','url':'https://trends.google.com/trends/explore?'+urlencode({'geo':'TR','q':name})}]
    links += [{'name':n,'url':google(name+' site:'+urlparse(u).netloc)} for n,u in SUPPLIERS]
    links += [{'name':n,'url':google(name+' site:'+domain)} for n,domain in [('Akakçe','akakce.com'),('Cimri','cimri.com'),('Trendyol','trendyol.com'),('Hepsiburada','hepsiburada.com'),('N11','n11.com')]]
    links += [{'name':'Toptan / ithalatçı araması','url':google(name+' toptan ithalatçı Türkiye') }]
    return links

RULES=[(['kedi','kopek','pet','evcil'],'Evcil hayvan sahipleri','Bakım kolaylığı, temizlik, güvenlik'),(['mutfak','dograyici','saklama','suzgec'],'Evde yemek hazırlayan yetişkinler','Zaman tasarrufu, pratiklik'),(['araba','arac','oto'],'Araç sahipleri','Konfor, düzen, pratik kullanım'),(['masa','kablo','monitor','klavye'],'Evden çalışanlar ve masa başı kullanıcıları','Düzen, ergonomi'),(['spor','fitness','egzersiz'],'Evde egzersiz yapan yetişkinler','Kullanım kolaylığı, taşınabilirlik'),(['organizer','duzenleyici','raf'],'Ev düzenine ilgi duyan yetişkinler','Alan kazanımı, düzen')]
def audience(name):
    words=set(normalize(name).split()); matches=[]
    for keys,seg,need in RULES:
        if words.intersection(keys):matches.append({'segment':seg,'need':need,'creative':'Önce/sonra veya gerçek kullanım demosu','status':'Hipotez; satış verisiyle doğrulanmadı'})
    return matches or [{'segment':'Ürünün çözdüğü problemi yaşayan yetişkinler','need':'Ürün ihtiyacı henüz doğrulanmadı','creative':'Problem–çözüm demosu ve geniş kitle testi','status':'Hipotez; segment belirlemek için veri gerekli'}]

def report(product,ads,rows,market,config):
    a=ad_signals(product,ads); o=offers(product,rows,number(config.get('volume')) or 100)
    eligible=[x for x in o if x['eligible']]; cost=eligible[0]['unit_cost'] if eligible else None
    m=[]
    for row in market:
        score,method=match(product,row); p=number(row.get('price'))
        if score>=.55 and p is not None and checked_url(row.get('url')) and (method=='barcode' or str(row.get('confirmed_match','')).lower() in ('yes','true','1','evet')):m.append({**row,'price':p})
    m.sort(key=lambda x:x['price'])
    e=economics(config.get('sale'),cost,config.get('cpa'),config.get('commission'),config.get('payment'),config.get('returns'),config.get('other'))
    # Evidence coverage, not sales probability. Score only fully supported components.
    score=(min(a['advertisers']*5,20)+min((a['longest_active_days'] or 0),30)/30*15+ (25 if eligible else 0)+(15 if m else 0)+(25 if e and e['profit']>0 else 0))
    return {'product':product,'ads':a,'offers':o,'market':m,'audience':audience(product['name']),'economics':e,'evidence_score':round(score,1),'links':search_links(product['name']),'warnings':['Reklam süresi satış veya ROAS kanıtı değildir.','Hedef kitleler hipotezdir.','Fiyatları, KDV ve stok durumunu satın almadan önce doğrulayın.']}
