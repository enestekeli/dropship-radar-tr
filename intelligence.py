"""Local discovery index, evidence grouping, and bounded user-selected search plans."""
from collections import defaultdict,Counter
from radar import normalize
from discovery import COUNTRIES
from ad_quality import extract_fields

def advertiser_index(ads):
    groups=defaultdict(list)
    for raw in ads:
        a=extract_fields(raw);name=normalize(a.get('advertiser',''))
        if name:groups[name].append(a)
    result=[]
    for key,rows in groups.items():
        ids={str(a['ad_id']) for a in rows if a.get('ad_id')}
        copies={a['copy_hash'] for a in rows if a.get('copy_hash')}
        countries=sorted({a['country'] for a in rows if a.get('country') in COUNTRIES})
        tags=Counter(a['discovery_tag'] for a in rows)
        tag=tags.most_common(1)[0][0]
        result.append({'key':key,'name':rows[0]['advertiser'],'countries':countries,'records':len(rows),'unique_ids':len(ids),'copy_groups':len(copies),'tag':tag,'priority_ads':len({str(a['ad_id']) for a in rows if a.get('ad_id') and a['candidate_kind']=='physical_candidate' and a['candidate_score']>=50}),'with_links':sum(bool(a.get('landing_urls')) for a in rows),'with_images':sum(bool(a.get('image_urls')) for a in rows),'latest_seen':max((str(a.get('observed_at') or '') for a in rows),default='')})
    return sorted(result,key=lambda a:(a['tag']!='review_candidate',-a['priority_ads'],-a['copy_groups'],-a['unique_ids'],a['key']))

def seller_plan(ads,keys,countries):
    if not isinstance(keys,list) or not 1<=len(keys)<=5 or any(not isinstance(k,str) for k in keys):raise ValueError('1–5 reklamveren seçin')
    if not isinstance(countries,list) or not countries or any(c not in COUNTRIES for c in countries):raise ValueError('Ülke seçimi geçersiz')
    sellers={a['key']:a for a in advertiser_index(ads)}
    plan=[]
    for key in dict.fromkeys(keys):
        if key not in sellers:raise ValueError('Reklamveren artık mevcut değil')
        a=sellers[key];name=a['name'].strip()
        if not name or len(name)>120:raise ValueError('Reklamveren adı geçersiz')
        for c in dict.fromkeys(countries):
            if c in a['countries']:plan.append((c,name))
    if not plan or len(plan)>21:raise ValueError('Plan 1–21 sorgu olmalı; reklamverenin görüldüğü ülkeleri seçin')
    return plan

def group_ads(ads):
    # Union exact ad IDs across countries and exact normalized advertiser/copy.
    parent=list(range(len(ads))); seen={}
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    for i,a in enumerate(ads):
        keys=[]
        if a.get('ad_id'):keys.append(('id',str(a['ad_id'])))
        if a.get('copy_hash') and a.get('advertiser'):keys.append(('copy',a['copy_hash']))
        for key in keys:
            if key in seen:parent[root(i)]=root(seen[key])
            else:seen[key]=i
    groups=defaultdict(list)
    for i,a in enumerate(ads):groups[root(i)].append(a)
    return sorted(groups.values(),key=lambda rows:(-len(rows),str(rows[0].get('ad_id',''))))

def history_summary(rows):
    days=defaultdict(set); first={};last={}
    for a in rows:
        key=(str(a.get('country','')),str(a.get('ad_id','')))
        stamp=str(a.get('observed_at') or '')
        if not key[1] or len(stamp)<10:continue
        day=stamp[:10];days[day].add(key)
        first[key]=min(first.get(key,day),day);last[key]=max(last.get(key,day),day)
    return [{'day':d,'observed':len(days[d]),'first_seen':sum(first[k]==d for k in days[d]),'seen_before':sum(first[k]<d for k in days[d])} for d in sorted(days,reverse=True)]
