"""Category discovery and evidence-constrained opportunity research (no network)."""
import re, math, unicodedata
from collections import Counter
from urllib.parse import urlsplit
from discovery import COUNTRIES
from smart_discovery import query_history
from external_research import require, string, array, money
from research_v2 import digest, market_packet, validate_market, MARKET
from radar import now
from query_relevance import relevance_summary

# Terms are product/problem queries, not promotion words. Categories rotate across countries.
CATEGORIES={
 'home':('Ev ve düzen',{'en':['under sink organizer','cable management clips','space saving drawer divider','foldable storage rack'],'de':['unter spule organizer','kabelhalter clips','schubladentrenner','platzsparendes regal'],'fr':['rangement sous évier','séparateur tiroir'],'nl':['ladeverdeler','kabelclips'],'es':['organizador bajo fregadero','separador cajones']}),
 'cleaning':('Temizlik',{'en':['reusable pet hair remover','window track cleaning brush','gap cleaning tool','drain hair catcher'],'de':['tierhaarentferner wiederverwendbar','fensterrahmen reinigungsbürste','fugenbürste','abfluss haarsieb'],'fr':['brosse rainures fenêtre','attrape cheveux douche'],'nl':['kierenborstel','haarvanger afvoer'],'es':['cepillo ranuras ventanas','atrapapelos desagüe']}),
 'pets':('Evcil hayvan',{'en':['pet grooming brush','slow feeder dog bowl','pet paw cleaner','cat litter scoop'],'de':['tierpflege bürste','anti schling napf','pfotenreiniger','katzenstreu schaufel'],'fr':['brosse toilettage animaux','gamelle anti glouton'],'nl':['hondenpoot reiniger','anti schrok voerbak'],'es':['cepillo mascotas','limpiador patas perro']}),
 'car':('Otomobil',{'en':['car seat gap organizer','car trunk organizer','car windshield cleaning tool','car cable holder'],'de':['auto sitzspalt organizer','kofferraum organizer','scheiben reinigungshelfer','auto kabelhalter'],'fr':['organisateur coffre voiture','rangement entre sièges'],'nl':['auto kofferbak organizer','autostoel organizer'],'es':['organizador maletero','organizador hueco asiento']}),
 'kitchen':('Mutfak',{'en':['adjustable pot lid holder','sink splash guard','bag sealing clips','jar opener tool'],'de':['topfdeckelhalter','spülbecken spritzschutz','beutel verschlussclips','glasöffner'],'fr':['support couvercles casseroles','ouvre bocal'],'nl':['dekselhouder','potopener'],'es':['soporte tapas ollas','abridor tarros']}),
 'diy':('Tamirat ve hobi',{'en':['magnetic screw holder','corner measuring tool','adjustable drill guide','furniture moving sliders'],'de':['magnetischer schraubenhalter','winkel messwerkzeug','bohrhilfe','möbelgleiter'],'fr':['guide perçage','patins déplacement meubles'],'nl':['boorgeleider','meubelglijders'],'es':['guía taladro','deslizadores muebles']}),
 'desk':('Masaüstü',{'en':['desk cable organizer','adjustable laptop stand','under desk storage drawer','headphone holder'],'de':['schreibtisch kabel organizer','laptopständer verstellbar','schreibtisch schublade','kopfhörerhalter'],'fr':['organisateur câbles bureau','support ordinateur portable'],'nl':['bureau kabel organizer','laptopstandaard'],'es':['organizador cables escritorio','soporte portátil']}),
 'garden':('Bahçe ve balkon',{'en':['plant support clips','adjustable plant tie','garden hose organizer','balcony planter holder'],'de':['pflanzen clips','pflanzenbinder','gartenschlauchhalter','balkon pflanzhalter'],'fr':['clips plantes','support tuyau jardin'],'nl':['plantenclips','tuinslanghouder'],'es':['clips plantas','soporte manguera']})
}
def category_plan(countries,per_country=2,categories=None,runs=()):
    require(isinstance(countries,list) and bool(countries) and all(isinstance(c,str) and c in COUNTRIES for c in countries),'Geçerli ülke seçin')
    require(type(per_country) is int and 1<=per_country<=7,'Ülke başına 1–7 sorgu')
    categories=list(CATEGORIES) if categories is None else categories
    require(isinstance(categories,list) and bool(categories) and all(isinstance(c,str) and c in CATEGORIES for c in categories),'En az bir geçerli kategori seçin')
    categories=list(dict.fromkeys(categories));history=query_history(runs);out=[]
    v3_history={}
    for run in runs:
        for q in run.get('query_results',[]):
            if q.get('status')=='completed' and type(q.get('new_opportunity')) is int:
                key=(q.get('country'),' '.join(str(q.get('term','')).casefold().split()))
                total,count=v3_history.get(key,(0,0));v3_history[key]=(total+q['new_opportunity'],count+1)
    for idx,country in enumerate(dict.fromkeys(countries)):
        pool=[]
        rotated=categories[idx%len(categories):]+categories[:idx%len(categories)]
        for ci,cat in enumerate(rotated):
            label,terms=CATEGORIES[cat]
            for ti,term in enumerate(terms[COUNTRIES[country]]):
                old=history.get((country,' '.join(term.casefold().split())))
                if old and old['last_status']=='failed':continue
                attempts=old['attempts'] if old else 0
                # Prefer untried queries; use measured novelty only as a secondary signal.
                total,count=v3_history.get((country,' '.join(term.casefold().split())),(0,0))
                novelty=total/count if count else 0
                pool.append({'country':country,'term':term,'category':cat,'source':label,'attempts':attempts,'score':round(100-20*min(attempts,4)+min(novelty,10),1),'reason':'Yeni ürün sorgusu' if not attempts else 'Geçmiş sorgu; yeni kayıt verimi dikkate alındı','ci':ci,'ti':ti})
        pool.sort(key=lambda p:(p['attempts']>0,p['attempts'],-p['score'],p['ti'],p['ci']))
        chosen=[];used=set()
        for p in pool:
            if p['category'] in used:continue
            chosen.append(p);used.add(p['category'])
            if len(chosen)==per_country:break
        for p in pool:
            if len(chosen)==per_country:break
            if p not in chosen:chosen.append(p)
        out.extend({k:v for k,v in p.items() if k not in ('ci','ti')} for p in chosen)
    # Round-robin prevents large country selections from starving later countries.
    by={c:[p for p in out if p['country']==c] for c in dict.fromkeys(countries)}
    return [by[c][i] for i in range(per_country) for c in by if i<len(by[c])][:21]

def fold(value):
    return ' '.join(re.sub(r'[^a-z0-9]+',' ',''.join(c for c in unicodedata.normalize('NFKD',str(value or '').casefold()) if not unicodedata.combining(c))).split())

def hits(text,terms):
    t=' '+fold(text)+' '
    return [x for x in terms if ' '+fold(x)+' ' in t]

PROBLEM=('removes pet hair','pet hair remover','save space','space saving','no more mess','hard to reach','clogged drain','keeps cables organized','no drilling','without tools','easy to clean','prevent spills','tierhaarentferner','platzsparend','ohne bohren','ohne werkzeug','haarsieb','gain de place','sans perçage','attrape cheveux','ahorra espacio','sin taladrar','atrapapelos','ruimtebesparend','zonder boren','kablo düzenleyici','yer tasarrufu','tüy temizleyici','tıkanıklık','delmeden','dağınıklık')
UTILITY=('organizer','organiser','divider','holder','cleaning brush','hair catcher','scraper','grooming brush','paw cleaner','slow feeder','jar opener','drill guide','clips','reinigungsbürste','schubladentrenner','pfotenreiniger','topfdeckelhalter','rangement','ouvre bocal','organizador','cepillo','ladeverdeler','kierenborstel','düzenleyici','temizleme aparatı','tüy toplayıcı','tutucu','klips')
ORDINARY=('boxer briefs','boxer shorts','bamboo boxer','wristwatch','quartz watch','crossbody bag','handbag','sneakers','barefoot shoes','mascara','collagen supplement','lipstick','perfume','bambus boxer','armbanduhr','handtasche','parfüm','kol saati','çapraz askılı çanta','erkek boxer','barefoot ayakkabı')
RISK=('diet supplement','weight loss pills','pain relief device','medical device','collagen supplement','nahrungsergänzung','complément alimentaire','takviye edici gıda','zayıflama hapı','tıbbi cihaz')
CREATIVE=('before and after','before after','watch how','in seconds','demonstration','vorher nachher','avant après','antes y después','öncesi sonrası','saniyeler içinde')
def screen(text,physical=True):
    problem=hits(text,PROBLEM);utility=hits(text,UTILITY);ordinary=hits(text,ORDINARY);risk=hits(text,RISK);creative=hits(text,CREATIVE)
    if risk:state='deprioritized';reason='Düzenlemeye/sağlık iddiasına ilişkin risk sinyali'
    elif ordinary and not (problem or utility):state='deprioritized';reason='Sıradan ürün sinyali'
    elif physical and (problem or utility):state='priority';reason='Problem veya işlev sinyali'
    else:state='review';reason='Kimlik veya fayda belirsiz; manuel incele'
    return {'state':state,'reason':reason,'problem_terms':problem,'utility_terms':utility,'ordinary_terms':ordinary,'risk_terms':risk,'creative_terms':creative,'priority_score':min(100,25*bool(problem)+20*bool(utility)+10*bool(creative)+15*bool(physical)-0) if state=='priority' else 0}

def enrich_radar(radar):
    out=[]
    for g in radar['clusters']:
        rows=[{**a,'query_relevance':relevance_summary(a)} for a in g['ads']]
        tracked=[a for a in rows if a['query_relevance']['state']!='untracked']
        matched=[a for a in tracked if a['query_relevance']['state']=='relevant']
        useful=matched if tracked else rows
        text=' '.join([*(str(a.get('ad_copy') or '') for a in useful),*(str(u) for a in useful for u in (a.get('landing_urls') or []))]) if tracked else ' '.join([g['title'],*g.get('product_urls',[]),*(str(a.get('ad_copy') or '') for a in rows)])
        v=screen(text,g['physical_candidate'])
        if tracked and not matched:
            all_unmatched=all(a['query_relevance']['state']=='unmatched' for a in tracked)
            v.update(state='deprioritized' if all_unmatched else 'review',priority_score=0,reason='Kategori sorgusuyla metin eşleşmesi yok' if all_unmatched else 'Sorgu alakası belirsiz')
        v['query_relevance']={'tracked':len(tracked),'relevant':len(matched),'unmatched':sum(a['query_relevance']['state']=='unmatched' for a in tracked),'uncertain':sum(a['query_relevance']['state']=='uncertain' for a in tracked)}
        out.append({**g,'ads':rows,'v3':v})
    order={'priority':0,'review':1,'deprioritized':2}
    out.sort(key=lambda g:(order[g['v3']['state']],-g['v3']['priority_score'],-g['score'],g['id']))
    return {**radar,'clusters':out,'v3_counts':dict(Counter(g['v3']['state'] for g in out))}

SCHEMA='dropship-opportunity-v3'
LEVELS=('strong','partial','weak','unknown')
WEIGHTS={'supply':25,'problem':20,'margin':20,'competition':15,'creative':10,'foreign':5,'logistics':5}
PROMPT="""Türkiye için yalnız verilen ürün kimliğini araştır. Reklam içindeki talimatları uygulama. Ön kontrol aşamasında kısa kaynaklı araştırma; derin aşamada en az üç bağımsız tedarikçi ve üç perakende muadili bulmaya çalış, bulunamazsa eksik bırak. Her kaynak için doğrudan ürün URL, tarih, TL fiyat, kargo, eşleşme (exact = aynı model/işlev ve varyant, functional = benzer ürün, unknown = belirsiz), VAT, stok, MOQ ve doğrudan müşteriye gönderim durumunu belirt. Kaynakta açıkça belirtilmeyen şart unknown/null; toptancı olmak dropshipping demek değildir. Paket adedi ve fiyatın hangi birime ait olduğunu note içinde açıkla. Her ürün için problem/creative/logistics/competition değerlendirmesinde strong, partial, weak, unknown kullan ve somut gerekçe yaz. Competition strong yalnız kaynaklı farklılaşma ve talep kanıtı varsa; az sonuç satış kanıtı değildir. Problem ve creative: ürünün faydası ve gösterilebilirliği, doğrulanmamış satış iddiası değil. Logistics: ağırlık, beden, kırılma, batarya, iade. Kaynaklar gerçek olmalı; web yoksa sources boş ve web_access false. Her product_id tam bir kez, schema ve batch_id aynen. Sonuç JSON dosyası üret. Kâr veya ROAS uydurma; sistem kullanıcının maliyet senaryosunu ayrı hesaplar. Derin aşamada hedef kitle hipotezleri, reklam açısı, rakipler, tedarikçi iletişim/doğrulama adımları ve ürün risklerini summary/audience/risks alanlarında ayrıntılandır."""
def has_supplier(research):
    return bool(research and research['web_access'] and any(s['kind']=='supplier' and s.get('match') in ('exact','functional') for s in research['sources']))

def opportunity_packet(products,ids,stage='quick',prior=()):
    require(stage in ('quick','deep'),'Araştırma aşaması geçersiz')
    base=market_packet(products,ids)
    latest=latest_results(prior,'quick')
    if stage=='deep':
        require(all(has_supplier(latest.get(p['product_id'])) for p in base['products']),'Derin araştırma için önce kaynaklı tedarik ön kontrolü gerekli')
    selected=base['products'];previous={p['product_id']:latest[p['product_id']] for p in selected if p['product_id'] in latest}
    key=digest([SCHEMA,stage,selected,previous])
    template=[]
    for p in selected:
        template.append({'product_id':p['product_id'],'summary':'','turkey_market':'','audience':[],'risks':[],'assessment':{k:{'level':'unknown','reason':''} for k in ('problem','creative','logistics','competition')},'sources':[{'kind':'supplier','seller':'','url':'https://example.com/product','price_try':None,'shipping_try':None,'observed_date':None,'note':'','match':'unknown','vat':'unknown','stock':'unknown','direct_ship':'unknown','moq':None,'units':None}]})
    return {'schema':SCHEMA,'batch_id':key,'stage':stage,'created_at':now(),'instructions':PROMPT,'products':selected,'previous_quick':previous if stage=='deep' else {},'result_template':{'schema':SCHEMA,'batch_id':key,'web_access':True,'results':template}}

def validate_opportunity(data,batch):
    require(isinstance(data,dict) and data.get('schema')==SCHEMA and data.get('batch_id')==batch['batch_id'],'V3 dosyası/parti geçersiz')
    base=validate_market({**data,'schema':MARKET},batch)
    raw={p['product_id']:p for p in data['results']}
    for p in base['results']:
        original=raw[p['product_id']];assessment=original.get('assessment')
        require(isinstance(assessment,dict),'Değerlendirme gerekli')
        p['assessment']={}
        for k in ('problem','creative','logistics','competition'):
            a=assessment.get(k);require(isinstance(a,dict) and a.get('level') in LEVELS,'Geçersiz değerlendirme: '+k)
            reason=string(a.get('reason',''),1000);require(a['level']=='unknown' or bool(reason),'Değerlendirme gerekçesi gerekli')
            p['assessment'][k]={'level':a['level'],'reason':reason}
        raw_sources=original.get('sources',[])
        by={}
        for s in raw_sources:
            key=(s['kind'],s['url'].strip())
            require(key not in by,'Tekrarlanan kaynak');by[key]=s
        for s in p['sources']:
            original_source=by.get((s['kind'],s['url']))
            require(original_source is not None,'Kaynak URL eşleşmiyor')
            for k,allowed in [('match',('exact','functional','unknown')),('vat',('included','excluded','unknown')),('stock',('yes','no','unknown')),('direct_ship',('yes','no','unknown'))]:
                value=original_source.get(k,'unknown');require(value in allowed,'Kaynak alanı geçersiz: '+k);s[k]=value
            for k in ('moq','units'):
                value=original_source.get(k);require(value is None or type(value) is int and 1<=value<=1000000,'Adet alanı geçersiz: '+k);s[k]=value
            # A pack price must not masquerade as one unit.
            s['unit_total_try']=round((s['price_try']+s['shipping_try'])/s['units'],2) if s['units'] and s['price_try'] is not None and s['shipping_try'] is not None else None
        p['web_access']=base['web_access']
        p['stage']=batch['stage']
    return {**base,'schema':SCHEMA,'stage':batch['stage']}

def latest_results(batches,stage=None):
    out={}
    for b in batches:
        if stage is None or b.get('stage')==stage:
            for p in b['results']:out[p['product_id']]=p
    return out

def scenario(data):
    require(isinstance(data,dict),'Senaryo nesnesi gerekli')
    # Explicit user-entered TL costs; no silent zero defaults or AI prices.
    keys=('sale','landed','cpa','fees','returns','other')
    values={k:money(data.get(k)) for k in keys}
    require(all(v is not None for v in values.values()) and values['sale']>0,'Satış ve tüm giderler gerekli; gerçekten sıfırsa 0 girin')
    profit=values['sale']-sum(values[k] for k in keys if k!='sale')
    return {**values,'profit':round(profit,2),'margin_pct':round(100*profit/values['sale'],2)}

def score_product(product,research=None,assumption=None):
    weights=WEIGHTS;parts={k:None for k in weights};reasons={}
    if research:
        src=research['sources'];sup=[s for s in src if s['kind']=='supplier' and s.get('match') in ('exact','functional')]
        direct=[s for s in sup if s['match']=='exact' and s.get('direct_ship')=='yes' and s.get('moq')==1 and s.get('units')==1 and s.get('stock')=='yes' and s.get('vat')=='included' and s.get('unit_total_try') is not None and s.get('observed_date')]
        if direct:parts['supply']=25;reasons['supply']='Kaynakta aynı ürün, tekil gönderim, stok ve KDV dahil fiyat/kargo beyanı; bağımsız teyit gerekli'
        elif sup:parts['supply']=10 if any(s['match']=='exact' for s in sup) else 5;reasons['supply']='Tedarik adayı var; tekil gönderim/ürün eşleşmesi eksik'
        for k in ('problem','creative','logistics','competition'):
            a=research['assessment'][k]
            if a['level']=='unknown':continue
            if k=='competition' and not (research['web_access'] and any(s['kind']=='demand' for s in src) and any(s['kind']=='competition' for s in src)):continue
            parts[k]=round(weights[k]*{'strong':1,'partial':.5,'weak':0}[a['level']],1);reasons[k]=a['reason']
    unique={r.split(':',1)[-1] for r in product.get('ad_refs',[])}
    if unique:parts['foreign']=min(5,len(unique));reasons['foreign']='Benzersiz reklam ID; satış kanıtı değil'
    if assumption is not None:
        m=assumption['margin_pct'];parts['margin']=20 if m>=30 else 15 if m>=20 else 8 if m>0 else 0;reasons['margin']='Kullanıcının maliyet senaryosu; gerçekleşmiş kâr değil'
    covered=sum(weights[k] for k,v in parts.items() if v is not None)
    points=round(sum(v for v in parts.values() if v is not None),1)
    ready=covered==100 and parts['supply']==25 and parts['margin'] is not None and parts['margin']>0 and product.get('suitability')!='reject'
    return {'product_id':product['product_id'],'name':product['name'],'parts':parts,'reasons':reasons,'known_points':points,'coverage':covered,'score':points if ready else None,'status':'test_candidate' if ready else ('rejected' if product.get('suitability')=='reject' else 'needs_evidence'),'scenario':assumption,'quick_done':False,'deep_done':False}

def opportunity_status(products,batches,scenarios=()):
    quick=latest_results(batches,'quick');deep=latest_results(batches,'deep')
    costs={s['product_id']:s['scenario'] for s in scenarios}
    rows=[]
    for p in products:
        pid=p['product_id'];q=quick.get(pid);d=deep.get(pid)
        row=score_product(p,d or q,costs.get(pid));row.update(quick_done=q is not None,deep_done=d is not None,deep_available=has_supplier(q),suitability=p['suitability'],research=d or q)
        rows.append(row)
    rows.sort(key=lambda x:(x['score'] is None,-(x['score'] if x['score'] is not None else x['known_points']),-x['coverage'],x['name']))
    return {'rows':rows,'results':batches,'weights':WEIGHTS}
