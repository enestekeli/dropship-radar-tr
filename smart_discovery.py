"""Local query planning from recorded results; no browser or network access."""
from collections import defaultdict
from discovery import COUNTRIES,KEYWORDS,FOCUSED_KEYWORDS
from intelligence import advertiser_index

EXTRA={
 'en':['space saving storage','reusable cleaning tool','travel organizer','pet grooming brush','adjustable phone holder','kitchen storage','car seat organizer','cordless cleaning','foldable storage','garden tool'],
 'de':['platzsparende aufbewahrung','wiederverwendbare reinigung','reise organizer','tierpflege bürste','handyhalterung','küchenaufbewahrung','auto organizer','kabellose reinigung','faltbare aufbewahrung','gartenwerkzeug'],
 'fr':['rangement gain de place','brosse animaux','organisateur voyage','support téléphone','rangement cuisine','outil jardin'],
 'nl':['ruimtebesparend opbergen','dierenborstel','reis organizer','telefoonhouder','keuken opbergen','tuingereedschap'],
 'es':['organizador de viaje','cepillo para mascotas','soporte de móvil','almacenamiento cocina','herramienta de jardín','organizador de coche']
}
def key(country,term):return country,' '.join(str(term).casefold().split())

def query_history(runs):
    out={}
    for run in runs:
        stamp=run.get('finished_at') or run.get('started_at') or ''
        measured={}
        for item in run.get('query_results',[]):
            if item.get('country') in COUNTRIES and item.get('term'):
                measured[key(item['country'],item['term'])]=item
        for i,pair in enumerate(run.get('plan',[])):
            if not isinstance(pair,(tuple,list)) or len(pair)!=2 or pair[0] not in COUNTRIES:continue
            c,t=pair;k=key(c,t);m=measured.get(k)
            # Old completed queries are known attempts, never invented yield.
            complete=bool(m and m.get('status')=='completed') or (not m and i<int(run.get('done',0) or 0))
            failed=bool(m and m.get('status')=='failed') or (not m and run.get('status')=='failed' and i==int(run.get('done',0) or 0))
            if not complete and not failed:continue
            row=out.setdefault(k,{'country':c,'term':t,'attempts':0,'measured':0,'captured':0,'new_records':0,'new_priority':0,'archived':0,'last_status':'','last_at':''})
            row['attempts']+=1
            row['last_status']='failed' if failed else 'completed';row['last_at']=stamp
            if m and complete:
                row['measured']+=1
                for field in ('captured','new_records','new_priority','archived'):row[field]+=int(m.get(field,0))
    for row in out.values():
        row['new_pct']=round(100*row['new_records']/row['captured'],1) if row['captured'] else None
    return out

def recommendations(ads,runs,countries,per_country=2):
    if not isinstance(countries,list) or not countries or any(c not in COUNTRIES for c in countries):raise ValueError('Geçerli ülke seçin')
    if type(per_country) is not int or not 1<=per_country<=7:raise ValueError('Ülke başına 1–7 sorgu')
    history=query_history(runs);sellers=advertiser_index(ads);plan=[]
    for country in dict.fromkeys(countries):
        lang=COUNTRIES[country];pool={}
        def add(term,source,base):
            k=key(country,term)
            if k not in pool and term and len(term)<=120:pool[k]=(term,source,base)
        for i,t in enumerate(FOCUSED_KEYWORDS[lang]):add(t,'focused',35-max(0,i//3))
        for t in EXTRA[lang]:add(t,'category',34)
        for t in KEYWORDS[lang]:add(t,'broad',25)
        for s in sellers:
            if country in s['countries'] and s['tag']=='review_candidate' and s['priority_ads']>=2:
                add(s['name'],'advertiser',31+min(10,s['priority_ads']))
        ranked=[]
        for k,(term,source,base) in pool.items():
            old=history.get(k)
            if old and old['last_status']=='failed':continue
            if not old:score=base+30;reason='Henüz tamamlanmış sorgu yok'
            elif not old['measured']:score=base-15;reason='Geçmişte tarandı; sorgu verimi ölçülmemiş'
            else:
                score=base-20+min(15,old['new_records']/old['measured'])+min(10,old['new_priority']/old['measured'])
                if old['new_pct'] is not None and old['new_pct']<10:score-=20
                reason='Ölçülen yeni kayıt oranı: '+str(old['new_pct'] if old['new_pct'] is not None else 'bilinmiyor')+'%'
            ranked.append({'country':country,'term':term,'source':source,'score':round(score,1),'reason':reason,'attempts':old['attempts'] if old else 0})
        ranked.sort(key=lambda r:(-r['score'],r['term'].casefold()))
        # At most one advertiser query per country; diversify category and promotion searches.
        chosen=[];used=set()
        for r in ranked:
            if r['source'] in used:continue
            chosen.append(r);used.add(r['source'])
            if len(chosen)>=per_country:break
        if len(chosen)<per_country:
            for r in ranked:
                if r in chosen or (r['source']=='advertiser' and any(x['source']=='advertiser' for x in chosen)):continue
                chosen.append(r)
                if len(chosen)>=per_country:break
        plan.extend(chosen)
    return plan[:21]

def smart_report(ads,runs,countries,per_country):
    hist=query_history(runs)
    return {'suggestions':recommendations(ads,runs,countries,per_country),'history':sorted(hist.values(),key=lambda x:(x['last_at'],x['country'],x['term']),reverse=True)[:150]}
