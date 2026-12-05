"""Single local scan worker, cooperative cancellation, incremental persistence."""
import threading,time
from uuid import uuid4
from collections import deque
from datetime import datetime, timezone
from discovery import COUNTRIES, KEYWORDS, FOCUSED_KEYWORDS, extract_product
from access_control import AccessBlocked
from query_relevance import relevance, observations

def validate(raw):
    if not isinstance(raw,dict) or raw.get('authorized') is not True:
        raise ValueError('Meta otomatik erişim izni onayı gerekli.')
    countries=raw.get('countries')
    if not isinstance(countries,list) or not countries or any(c not in COUNTRIES for c in countries):
        raise ValueError('Desteklenen en az bir yurt dışı ülkesi seçin.')
    countries=list(dict.fromkeys(countries))
    def integer(k,default,low,high):
        value=raw.get(k,default)
        if type(value) is not int or not low<=value<=high:
            raise ValueError(f'{k}: {low}–{high} arası tam sayı gerekli.')
        return value
    q=integer('queries',2,1,7); scrolls=integer('scrolls',2,0,5)
    keyword=raw.get('keyword','')
    if not isinstance(keyword,str) or len(keyword)>120:raise ValueError('Anahtar kelime en fazla 120 karakter.')
    mode=raw.get('mode','broad')
    if mode not in ('broad','focused','smart','category'):raise ValueError('Geçersiz keşif modu')
    pool=FOCUSED_KEYWORDS if mode in ('focused','smart','category') else KEYWORDS
    plan=[(c,k) for c in countries for k in ([keyword.strip()] if keyword.strip() else pool[COUNTRIES[c]][:q])]
    return {'plan':plan,'mode':mode,'scrolls':scrolls,'ollama':raw.get('ollama') is True,'archive':raw.get('archive') is True}

def browser_runner(config,stop,log,save,progress):
    # Import only in the worker: panel and tests can run without a browser.
    from playwright.sync_api import sync_playwright
    from rpa import capture
    seen=set(); archived=set(); candidates=[]
    log('Chromium başlatılıyor…')
    with sync_playwright() as pw:
        ctx=pw.chromium.launch_persistent_context('local-browser-profile',headless=False,locale='en-US')
        try:
            page=ctx.pages[0] if ctx.pages else ctx.new_page()
            log('Chromium hazır.')
            for country,term in config['plan']:
                if stop.is_set():break
                log(f'{country} · {term}')
                def receive(batch):
                    fresh=[]
                    for row in batch:
                        if config.get('mode')=='category':row={**row,'category_queries':[term]}
                        key=(row['country'],row['ad_id'])
                        if key not in seen:
                            seen.add(key);fresh.append(row)
                        elif config.get('mode')=='category' or (row.get('media_files') and key not in archived):fresh.append(row)
                        if row.get('media_files'):archived.add(key)
                    if fresh:
                        save(fresh);candidates.extend(fresh)
                begun=time.monotonic();query_rows={}
                def query_receive(batch):
                    for row in batch:query_rows[(row['country'],row['ad_id'])]=row
                    receive(batch)
                try:
                    capture(page,country,term,None,config['scrolls'],cancelled=stop.is_set,on_batch=query_receive,archive=config.get('archive',False),log=log)
                except Exception:
                    config['record_query'](country,term,list(query_rows.values()),'failed',time.monotonic()-begun)
                    raise
                config['record_query'](country,term,list(query_rows.values()),'cancelled' if stop.is_set() else 'completed',time.monotonic()-begun)
                if not stop.is_set():progress()
                log(f'{country} · {term}: toplam {len(seen)} benzersiz ülke/reklam kaydı')
                if stop.wait(3):break
        finally:ctx.close()
    if config['ollama'] and not stop.is_set():
        log(f'Ollama metin analizi: {len(candidates)} reklam')
        for row in candidates:
            if stop.is_set():break
            if row.get('product'):continue
            try:
                result=extract_product(row)
            except Exception as e:
                log('Ollama analizi durdu; reklamlar saklandı: '+type(e).__name__)
                raise RuntimeError('Ollama erişimi/yanıtı başarısız; ham reklamlar saklandı.') from e
            save([result]);log(f"{row['ad_id']}: {result.get('product') or 'ürün belirsiz'}")
    if not seen and not stop.is_set():
        log('Reklam bulunamadı. Sonuç yok, yükleme gecikmesi veya DOM değişikliği olabilir; canlı kontrol gerekli.')

class ScanManager:
    def __init__(self,save,runner=browser_runner,on_finish=None,known_keys=None):
        self.save=save;self.runner=runner;self.on_finish=on_finish;self.known_keys=known_keys;self.baseline=set();self.media_keys=set();self.lock=threading.RLock();self.stop_event=threading.Event();self.thread=None
        self.logs=deque(maxlen=200);self.state={'status':'idle','done':0,'total':0,'captured':0,'error':None};self.keys=set()
    def snapshot(self):
        with self.lock:return {**self.state,'query_results':list(self.state.get('query_results',[])),'logs':list(self.logs)}
    def log(self,message):
        with self.lock:self.logs.append(datetime.now(timezone.utc).strftime('%H:%M:%S UTC')+' '+str(message))
    def start(self,raw,plan=None):
        config=validate(raw)
        if plan is not None:
            if not 1<=len(plan)<=21:raise ValueError('Plan 1–21 sorgu olmalı')
            config['plan']=plan
        with self.lock:
            if self.thread is not None and self.thread.is_alive():raise ValueError('Bir tarama zaten çalışıyor.')
            self.stop_event=threading.Event();self.logs.clear();self.keys.clear();self.media_keys.clear()
            self.baseline=set(self.known_keys()) if self.known_keys else set()
            self.state={'status':'running','done':0,'total':len(config['plan']),'captured':0,'error':None,'new_records':0,'archived_records':0,'archive_enabled':config['archive'],'query_results':[],'run_id':uuid4().hex,'started_at':datetime.now(timezone.utc).isoformat()}
            self.thread=threading.Thread(target=self.run,args=(config,self.stop_event),daemon=True)
            self.thread.start();return self.snapshot()
    def stop(self):
        with self.lock:
            if self.state['status']=='running':
                self.state['status']='stopping';self.stop_event.set();self.log('Durdurma istendi; devam eden tarayıcı/model çağrısı tamamlanınca kapanacak.')
            return self.snapshot()
    def run(self,config,stop):
        def save(rows):
            self.save(rows)
            with self.lock:
                self.keys.update((r.get('country'),r.get('ad_id')) for r in rows);self.state['captured']=len(self.keys)
                self.media_keys.update((r.get('country'),r.get('ad_id')) for r in rows if r.get('media_files'))
                self.state['new_records']=len(self.keys-self.baseline);self.state['archived_records']=len(self.media_keys)
        attributed=set()
        def record_query(country,term,rows,status,elapsed):
            keys={(r['country'],r['ad_id']) for r in rows};new=keys-self.baseline-attributed;attributed.update(keys)
            priority={(r['country'],r['ad_id']) for r in rows if r.get('candidate_kind')=='physical_candidate' and r.get('candidate_score',0)>=50}
            from opportunity_v3 import screen
            relevance_rows=[relevance(r,term) for r in rows] if config.get('mode')=='category' else []
            relevant_keys={(r['country'],r['ad_id']) for r,rel in zip(rows,relevance_rows) if rel['state']=='relevant'}
            opportunity={(r['country'],r['ad_id']) for r in rows if screen(r.get('ad_copy') or r.get('raw_text',''),r.get('candidate_kind')=='physical_candidate')['state']=='priority' and (config.get('mode')!='category' or (r['country'],r['ad_id']) in relevant_keys)}
            item={'relevant':sum(x['state']=='relevant' for x in relevance_rows) if relevance_rows else None,'unmatched':sum(x['state']=='unmatched' for x in relevance_rows) if relevance_rows else None,'uncertain':sum(x['state']=='uncertain' for x in relevance_rows) if relevance_rows else None,'relevance_pct':round(100*len(relevant_keys)/len(keys),1) if relevance_rows and keys else None,'new_opportunity':len(new & opportunity),'country':country,'term':term,'status':status,'seconds':round(elapsed,2),'captured':len(keys),'new_records':len(new),'new_priority':len(new & priority),'archived':sum(bool(r.get('media_files')) for r in rows)}
            with self.lock:self.state['query_results'].append(item)
            if relevance_rows:self.log(f"Sorgu alakası: {item['relevant']} eşleşen · {item['unmatched']} eşleşmeyen · {item['uncertain']} belirsiz · %{item['relevance_pct']}")
            self.log(f"Sorgu verimi: {item['captured']} kayıt · {item['new_records']} yeni · {item['new_priority']} yeni öncelikli · {item['new_opportunity']} V3 adayı")
        config['record_query']=record_query
        def progress():
            with self.lock:self.state['done']+=1
        try:
            self.log('Tarama başladı.')
            self.runner(config,stop,self.log,save,progress)
            with self.lock:self.state['status']='cancelled' if stop.is_set() else 'completed'
        except AccessBlocked as e:
            with self.lock:self.state.update(status='failed',error=str(e)[:400],error_code='access_blocked',http_status=e.status,diagnostic=e.diagnostic)
            self.log('Erişim reddedildi; otomatik tekrar yok. Meta izin/erişim durumunu doğrulayın.')
        except Exception as e:
            with self.lock:self.state.update(status='failed',error=str(e)[:400])
            self.log('Tarama durdu: '+str(e)[:400])
        finally:
            self.log('Görev sona erdi.')
            if self.on_finish:
                try:self.on_finish({**self.snapshot(),'finished_at':datetime.now(timezone.utc).isoformat(),'plan':config['plan']})
                except Exception as e:self.log('Geçmiş kaydı başarısız: '+type(e).__name__)
