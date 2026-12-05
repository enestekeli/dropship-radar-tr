import json, sqlite3, os
from contextlib import contextmanager
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from radar import report, csv_rows, xml_rows, now, normalize
from discovery import supplier_leads
from jobs import ScanManager, validate
from smart_discovery import smart_report
from product_radar import build_radar
from query_relevance import observations
from opportunity_v3 import CATEGORIES,category_plan,enrich_radar,opportunity_packet,validate_opportunity,opportunity_status,scenario
from research_v2 import identity_packet,validate_identity,catalog,market_packet,validate_market
from external_research import make_packet, validate_result
from ad_quality import extract_fields, quality_report
from intelligence import advertiser_index, seller_plan, history_summary, group_ads
from media_archive import bundle, path_for, mime_for
import threading
WRITE_LOCK=threading.RLock()
ROOT=Path(__file__).parent
DB=ROOT/'radar.sqlite3'

LOCAL_ORIGINS=frozenset(('http://127.0.0.1:8765','http://localhost:8765'))

def allowed_origin(origin):
    return origin is None or origin in LOCAL_ORIGINS

@contextmanager
def db():
    c=sqlite3.connect(DB)
    try:
        with c:
            c.execute('CREATE TABLE IF NOT EXISTS records (kind TEXT, payload TEXT, created TEXT)')
            yield c
    finally:
        c.close()

def raw_records(kind):
    with db() as c:return [json.loads(r[0]) for r in c.execute('SELECT payload FROM records WHERE kind=? ORDER BY rowid',(kind,))]

def records(kind):
    rows=raw_records(kind)
    if kind in ('research_batch','research_result','identity_batch','identity_result','market_batch','market_result','opportunity_batch','opportunity_result'):
        return list({r['batch_id']:r for r in rows}.values())
    if kind=='ads':
        return [extract_fields(r) for r in {(r.get('country',''),r.get('ad_id') or r.get('url') or str(i)):r for i,r in enumerate(rows)}.values()]
    return rows

def store(kind,rows):
    with WRITE_LOCK, db() as c:c.executemany('INSERT INTO records VALUES (?,?,?)',[(kind,json.dumps({**r,'observed_at':r.get('observed_at') or now()},ensure_ascii=False),now()) for r in rows])
def store_scan(rows):
    # Never overwrite human review or a known product with a blank recapture.
    with WRITE_LOCK:
        old={(x.get('country'),x.get('ad_id')):x for x in records('ads')}
        merged=[]
        for row in rows:
            previous=old.get((row.get('country'),row.get('ad_id')), {})
            item={**previous,**row}
            item['category_queries']=list(dict.fromkeys(observations(previous)+observations(row)))[:50]
            for key in ('landing_urls','image_urls','media_files'):
                item[key]=list(dict.fromkeys((row.get(key) or [])+(previous.get(key) or [])))[:20]
            if previous:
                for k in ('product','advertiser','start_date','active','original_name','category','problem','confidence','barcode'):
                    if previous.get(k) not in (None,'') and (not row.get(k) or str(previous.get('review_required')).lower()=='false'):
                        item[k]=previous[k]
                if str(previous.get('review_required')).lower()=='false':item['review_required']=False
            merged.append(extract_fields(item))
        store('ads',merged)
SCAN=ScanManager(store_scan,on_finish=lambda result:store('scan_history',[result]),known_keys=lambda:((a.get('country'),a.get('ad_id')) for a in records('ads')))
class Handler(BaseHTTPRequestHandler):
    def send(self,data,status=200,typ='application/json'):
        b=data.encode('utf-8') if isinstance(data,str) else json.dumps(data,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type',typ+'; charset=utf-8');self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(b)
    def send_bytes(self,data,typ,filename=None):
        self.send_response(200);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store')
        if filename:self.send_header('Content-Disposition','attachment; filename="'+filename+'"')
        self.end_headers();self.wfile.write(data)
    def do_GET(self):
        if self.path=='/':return self.send((ROOT/'index.html').read_text(encoding='utf-8'),typ='text/html')
        if self.path=='/stats':return self.send({k:len(records(k)) for k in ('ads','offers','market','products')})
        if self.path=='/research/v2/status':
            identities=records('identity_result');markets=records('market_result')
            return self.send({'catalog':catalog(identities,markets),'identity_results':identities,'market_results':markets})
        if self.path.startswith('/research/v2/bundle/'):
            key=self.path.split('/')[-1]
            batch=next((r for r in records('identity_batch') if r['batch_id']==key),None)
            if not batch:return self.send({'error':'Kimlik partisi bulunamadı'},404)
            return self.send_bytes(bundle(batch),'application/zip','identity-'+key+'.zip')
        if self.path=='/ads/product-radar':return self.send(enrich_radar(build_radar(records('ads'))))
        if self.path=='/research/v3/status':return self.send(opportunity_status(catalog(records('identity_result'),records('market_result')),records('opportunity_result'),records('opportunity_scenario')))
        if self.path=='/scan/categories':return self.send([{'id':k,'name':v[0]} for k,v in CATEGORIES.items()])
        if self.path=='/ads/advertisers':return self.send(advertiser_index(records('ads')))
        if self.path=='/ads/history':return self.send({'days':history_summary(raw_records('ads')),'runs':records('scan_history')[-30:][::-1]})
        if self.path=='/ads/groups':
            groups=group_ads(records('ads'))
            return self.send([{'count':len(g),'ids':len({str(a.get('ad_id')) for a in g}),'advertiser':g[0].get('advertiser',''),'sample':g[0].get('ad_copy','')[:300],'refs':[str(a.get('country',''))+':'+str(a.get('ad_id','')) for a in g]} for g in groups if len(g)>1][:100])
        if self.path.startswith('/media/'):
            p=path_for(self.path.split('/')[-1])
            if p:return self.send_bytes(p.read_bytes(),mime_for(p.name))
            return self.send({'error':'Görsel yok'},404)
        if self.path.startswith('/research/bundle/'):
            key=self.path.split('/')[-1]
            batch=next((r for r in records('research_batch') if r['batch_id']==key),None)
            if not batch:return self.send({'error':'Parti bulunamadı'},404)
            return self.send_bytes(bundle(batch),'application/zip','dropship-research-'+key+'.zip')
        if self.path=='/ads/quality':return self.send(quality_report(records('ads')))
        if self.path=='/research/results':return self.send(records('research_result'))
        if self.path=='/scan/status':return self.send(SCAN.snapshot())
        if self.path=='/favicon.ico':return self.send('',204,'image/x-icon')
        if self.path=='/ads':return self.send(records('ads'))
        if self.path=='/products':
            products={}
            for a in records('ads'):
                name=a.get('product','').strip()
                if name:products[normalize(name)]={'name':name,'barcode':a.get('barcode','')}
            for p in records('products'):products[normalize(p['name'])]=p
            return self.send(list(products.values()))
        self.send({'error':'Not found'},404)
    def do_POST(self):
        try:
            if not allowed_origin(self.headers.get('Origin')):return self.send({'error':'Origin rejected: paneli http://127.0.0.1:8765 veya http://localhost:8765 adresinden açın.'},403)
            n=int(self.headers.get('Content-Length','0'))
            if n>15_000_000:return self.send({'error':'File too large'},413)
            x=json.loads(self.rfile.read(n))
            if self.path=='/research/v2/identity/export':
                packet=identity_packet(enrich_radar(build_radar(records('ads'))),records('identity_result'),x.get('limit',20),x.get('scope','physical'))
                if not packet['ads']:raise ValueError('Bu kapsamda incelenmemiş reklam kalmadı')
                store('identity_batch',[packet]);return self.send(packet)
            if self.path=='/research/v2/identity/import':
                batch=next((r for r in records('identity_batch') if r['batch_id']==x.get('batch_id')),None)
                if batch is None:raise ValueError('Kimlik partisi bulunamadı')
                result=validate_identity(x,batch)
                with WRITE_LOCK:
                    prior=[r for r in records('identity_result') if r['batch_id']!=batch['batch_id']]
                    covered={ref for b in prior for p in b['products'] for ref in p['ad_refs']}|{s['ref'] for b in prior for s in b['skipped_refs']}
                    incoming={a['ref'] for a in batch['ads']}
                    if covered & incoming:raise ValueError('Bu partinin bazı reklamları başka bir sonuçta kayıtlı; yeni parti oluşturun')
                    old=next((r for r in records('identity_result') if r['batch_id']==batch['batch_id']),None)
                    if old and old['products']!=result['products'] or old and old['skipped_refs']!=result['skipped_refs']:raise ValueError('İçe aktarılmış kimlik partisi değiştirilemez; eski ürün bağlantıları korunuyor')
                    if not old:store('identity_result',[result])
                return self.send({'products':len(result['products']),'skipped':len(result['skipped_refs'])})
            if self.path=='/research/v3/export':
                packet=opportunity_packet(catalog(records('identity_result'),records('market_result')),x.get('product_ids'),x.get('stage','quick'),records('opportunity_result'))
                store('opportunity_batch',[packet]);return self.send(packet)
            if self.path=='/research/v3/import':
                batch=next((r for r in records('opportunity_batch') if r['batch_id']==x.get('batch_id')),None)
                if batch is None:raise ValueError('V3 araştırma partisi bulunamadı')
                result=validate_opportunity(x,batch);store('opportunity_result',[result]);return self.send({'products':len(result['results']),'stage':result['stage']})
            if self.path=='/research/v3/scenario':
                pid=x.get('product_id')
                if not any(p['product_id']==pid for p in catalog(records('identity_result'))):raise ValueError('Bilinmeyen ürün')
                cost=scenario(x.get('scenario'));store('opportunity_scenario',[{'product_id':pid,'scenario':cost}]);return self.send(cost)
            if self.path=='/scan/category-preview':
                return self.send({'suggestions':category_plan(x.get('countries'),x.get('queries',2),x.get('categories'),records('scan_history'))})
            if self.path=='/research/v2/market/export':
                packet=market_packet(catalog(records('identity_result'),records('market_result')),x.get('product_ids'))
                store('market_batch',[packet]);return self.send(packet)
            if self.path=='/research/v2/market/import':
                batch=next((r for r in records('market_batch') if r['batch_id']==x.get('batch_id')),None)
                if batch is None:raise ValueError('Pazar partisi bulunamadı')
                result=validate_market(x,batch);store('market_result',[result])
                return self.send({'products':len(result['results'])})
            if self.path=='/research/export':
                offset=x.get('offset',0);limit=x.get('limit',40)
                if type(offset) is not int or offset<0 or type(limit) is not int or not 1<=limit<=500:raise ValueError('Parti aralığı geçersiz (1–500)')
                scope=x.get('scope','all');advertiser=x.get('advertiser','')
                if scope not in ('all','candidates','priority') or not isinstance(advertiser,str) or len(advertiser)>120:raise ValueError('Araştırma filtresi geçersiz')
                packet=make_packet(records('ads'),offset,limit,scope,advertiser)
                if not packet['ads']:raise ValueError('Bu aralıkta reklam yok')
                store('research_batch',[packet]);return self.send(packet)
            if self.path=='/research/import':
                if not isinstance(x,dict):raise ValueError('JSON nesnesi gerekli')
                batch=next((r for r in records('research_batch') if r['batch_id']==x.get('batch_id')),None)
                if batch is None:raise ValueError('Bilinmeyen parti. Aynı panelden dışa aktarılan dosyayı kullanın.')
                result=validate_result(x,batch)
                store('research_result',[result])
                return self.send({'products':len(result['products']),'skipped':len(result['skipped_refs'])})
            if self.path=='/scan/sellers':
                if x.get('authorized') is not True:raise ValueError('Meta otomatik erişim izni onayı gerekli.')
                plan=seller_plan(records('ads'),x.get('sellers'),x.get('countries'))
                return self.send(SCAN.start(x,plan=plan))
            if self.path=='/scan/smart-preview':
                return self.send(smart_report(records('ads'),records('scan_history'),x.get('countries'),x.get('queries',2)))
            if self.path=='/scan/start':
                if x.get('mode')=='category':
                    validate(x)
                    if x.get('keyword','').strip():raise ValueError('Kategori modunda özel anahtar kelime boş olmalı')
                    plan=category_plan(x.get('countries'),x.get('queries',2),x.get('categories'),records('scan_history'))
                    if not plan:raise ValueError('Uygun kategori sorgusu yok')
                    return self.send(SCAN.start(x,plan=[(p['country'],p['term']) for p in plan]))
                if x.get('mode')=='smart':
                    validate(x)
                    if x.get('keyword','').strip():raise ValueError('Akıllı modda özel anahtar kelime boş olmalı')
                    report=smart_report(records('ads'),records('scan_history'),x['countries'],x.get('queries',2))
                    plan=[(p['country'],p['term']) for p in report['suggestions']]
                    if not plan:raise ValueError('Uygun akıllı sorgu yok; manuel planı inceleyin')
                    return self.send(SCAN.start(x,plan=plan))
                return self.send(SCAN.start(x))
            if self.path=='/scan/stop':return self.send(SCAN.stop())
            if self.path=='/import':
                kind=x['kind']; assert kind in ('ads','offers','market','products'),'Invalid kind'
                rows=xml_rows(x['raw'],x['mapping']) if x.get('format')=='xml' and kind=='offers' else csv_rows(x['raw'])
                field='ad_id' if kind=='ads' else 'name'
                if not rows or any(not str(r.get(field,'')).strip() for r in rows):raise ValueError('Boş veri veya zorunlu alan eksik: '+field)
                if kind=='ads':
                    for row in rows:
                        for k in ('landing_urls','image_urls','display_domains','media_files'):
                            try:row[k]=json.loads(row[k]) if row.get(k) else []
                            except (ValueError,TypeError):row[k]=[]
                    store_scan([extract_fields(row) for row in rows])
                else:store(kind,rows)
                return self.send({'imported':len(rows)})
            if self.path=='/review':
                ad=next((r for r in records('ads') if r.get('ad_id')==x.get('ad_id') and r.get('country')==x.get('country')),None)
                if not ad:raise ValueError('Reklam bulunamadı')
                for k in ('product','advertiser','start_date','active'):
                    if k in x:ad[k]=str(x[k]).strip()
                ad['review_required']=False;store('ads',[ad]);return self.send({'ok':True})
            if self.path=='/leads':return self.send(supplier_leads(x['name']))
            if self.path=='/report':
                p=x['product']; assert p['name'].strip(),'Ürün adı gerekli'
                return self.send(report(p,records('ads'),records('offers'),records('market'),x.get('config',{})))
            if self.path=='/rank':
                a,o,m=map(records,('ads','offers','market'));ps={}
                for r in a:
                    if r.get('product'):ps[normalize(r['product'])]={'name':r['product'],'barcode':r.get('barcode','')}
                for r in records('products'):ps[normalize(r['name'])]=r
                result=[report(p,a,o,m,x.get('config',{})) for p in ps.values()];return self.send(sorted(result,key=lambda r:r['evidence_score'],reverse=True))
            self.send({'error':'Not found'},404)
        except (ValueError,KeyError,AssertionError,TypeError) as e:self.send({'error':str(e)},400)
        except Exception as e:self.send({'error':type(e).__name__+': '+str(e)},500)
if __name__=='__main__':
    print('Dropship Radar TR: http://127.0.0.1:8765');ThreadingHTTPServer(('127.0.0.1',8765),Handler).serve_forever()
