"""Visible, permission-gated Meta Ad Library RPA. No stealth or challenge bypass."""
import argparse,csv,json,re,time
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from uuid import uuid4
from playwright.sync_api import sync_playwright
from discovery import COUNTRIES,KEYWORDS,extract_product
from radar import now
from ad_quality import extract_fields
from media_archive import save_png
from loaded_images import LoadedImages
from access_control import AccessBlocked

FIELDS=['ad_id','country','keyword','advertiser','start_date','active','product','original_name','category','problem','confidence','review_required','url','source_url','raw_text','observed_at','ad_copy','creative_ad_count','copy_hash','discovery_tag','landing_urls','display_domains','image_urls','media_files']
ID_RE=re.compile(r'(?:Library ID|Library identifier|Bibliothek-ID|Bibliotheks-ID|ID de la bibliothèque|ID de biblioteca|Bibliotheek-ID|Kütüphane Kodu|Kütüphane Kimliği)\s*[:#]?\s*(\d+)',re.I)
BLOCK_RE=re.compile(r'captcha|verify (?:that )?you are human|temporarily blocked|unusual activity|security check|you.re temporarily blocked|access denied|bestätige, dass du|confirmez que vous|güvenlik kontrolü',re.I)

def access_reason(status,url,body):
    path=urlsplit(url).path.lower()
    if '/checkpoint' in path:return 'Oturum güvenlik doğrulaması'
    if '/login' in path:return 'Giriş ekranı'
    if status is not None and status>=400:return f'HTTP {status}'
    match=BLOCK_RE.search(body)
    if match:return 'Sayfa metninde engel/doğrulama sinyali: '+match.group(0)
    return None

# Only disambiguate the generic phrase "security check" when every visible
# occurrence is positively located in sponsored ad copy. All other access
# signals, HTTP errors and uncertain DOM evidence remain fail-closed.
SECURITY_COPY_CONTEXT = r'''(opts)=>{
    const phrase=/security check/gi;
    const count=t=>(String(t||"").match(phrase)||[]).length;
    const body=document.body;
    const total=count(body.innerText);
    const walker=document.createTreeWalker(body,NodeFilter.SHOW_TEXT);
    const ids=new RegExp(opts.idPattern,"gi");
    let confirmed=0,node;
    while((node=walker.nextNode())){
        const n=count(node.nodeValue);
        if(!n)continue;
        const el=node.parentElement;
        if(!el||!el.getClientRects().length)continue;
        const css=getComputedStyle(el);
        if(css.visibility!=="visible"||css.display==="none")continue;
        // A dialog, alert, form or heading is never an advertising-copy exemption.
        if(el.closest('dialog,[role="dialog"],[aria-modal="true"],[role="alert"],form,h1,h2,h3,[role="heading"],button,[role="button"]'))continue;
        for(let p=el,i=0;p&&p!==body&&i<12;p=p.parentElement,i++){
            if(p.closest('dialog,[role="dialog"],[aria-modal="true"],[role="alert"],form'))break;
            const text=p.innerText||"";
            if(text.length>10000)break;
            const matches=text.match(ids)||[];
            if(matches.length>1)break;
            // Require actual ad-card chrome and a sponsored label before the copy.
            const sponsored=/^(?:Sponsored|Gesponsert|Sponsorisé|Gesponsord|Publicidad|Patrocinado|Sponsorlu)\s*$/im.exec(text);
            const details=/see ad details|werbeanzeige ansehen|voir les détails de la publicité|advertentiegegevens|ver detalles del anuncio|reklam detay/i.test(text);
            if(matches.length!==1||!sponsored||!details)continue;
            // All text occurrences in this confirmed card must follow Sponsored.
            // Exact text-node accounting must also match the full body total.
            const before=text.slice(0,sponsored.index+sponsored[0].length);
            if(count(before)!==0)break;
            confirmed+=n;break;
        }
    }
    // Challenge UI wins even when ordinary ads are also visible.
    const challenge=[...document.querySelectorAll('iframe[src*="captcha" i],iframe[src*="checkpoint" i],form[action*="checkpoint" i],form[action*="captcha" i],input[name*="captcha" i]')].some(el=>el.getClientRects().length&&getComputedStyle(el).visibility==="visible");
    return {total,confirmed,challenge};
}'''

def page_access_reason(page,status,body):
    reason=access_reason(status,page.url,body)
    if not reason:return None
    if status!=200 or urlsplit(page.url).hostname!='www.facebook.com' or urlsplit(page.url).path.rstrip('/')!='/ads/library':
        return reason
    matches=list(BLOCK_RE.finditer(body))
    if not matches or any(m.group(0).casefold()!='security check' for m in matches):
        return reason
    try:
        context=page.evaluate(SECURITY_COPY_CONTEXT,{'idPattern':ID_RE.pattern})
        if (isinstance(context,dict) and context.get('challenge') is False
                and context.get('total')==len(matches)==context.get('confirmed')):
            return None
    except Exception:pass
    return reason

def save_diagnostic(page,status,reason,response=None):
    # Local only. Never log URL query parameters or entire page text.
    folder=Path(__file__).resolve().parent/'captures'/'diagnostics'
    folder.mkdir(parents=True,exist_ok=True)
    stem='meta-'+uuid4().hex[:12]
    screenshot=folder/(stem+'.png')
    metadata=folder/(stem+'.json')
    parsed=urlsplit(page.url)
    info={'http_status':status,'reason':reason,'path':parsed.path,'observed_at':now(),'screenshot':None}
    if response is not None:
        try:
            target=urlsplit(response.url)
            info['response_host']=target.hostname
            info['response_path']=target.path
            info['status_text']=str(response.status_text)[:120]
            headers=response.headers
            info['content_type']=str(headers.get('content-type',''))[:120]
            info['retry_after']=str(headers.get('retry-after',''))[:120] or None
        except Exception as e:
            info['response_metadata_error']=type(e).__name__
    info['access_policy']='stop_no_retry'
    try:
        page.screenshot(path=str(screenshot),timeout=10000)
        info['screenshot']=screenshot.name
    except Exception as e:
        info['screenshot_error']=type(e).__name__
    metadata.write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
    return str(metadata.relative_to(Path(__file__).resolve().parent))

def parse_card(text,country,keyword,source_url):
    m=ID_RE.search(text)
    if not m:return None
    id=m.group(1)
    # Parse only explicit labels in the captured text.
    return extract_fields({'ad_id':id,'country':country,'keyword':keyword,'advertiser':'','start_date':'','active':'','product':'','url':'https://www.facebook.com/ads/library/?id='+id,'source_url':source_url,'raw_text':text,'observed_at':now(),'review_required':True})

def archive_candidate(node,selector):
    """Only a rendered image already intersecting the viewport. No media URL fetch."""
    handle=None
    try:
        handle=node.evaluate_handle('''(el,opts)=>{
            let best=el;const rx=new RegExp(opts.pattern,'gi');
            if(!opts.explicit)for(let p=el.parentElement,i=0;p&&i<9;p=p.parentElement,i++){
                const s=p.innerText||"",ids=s.match(rx)||[];
                if(ids.length>1||s.length>10000)break;
                if(ids.length===1&&s.length>(best.innerText||"").length)best=p;
            }
            return [...best.querySelectorAll("img")].find(x=>{
                const b=x.getBoundingClientRect(),style=getComputedStyle(x);
                const w=Math.min(b.right,innerWidth)-Math.max(b.left,0);
                const h=Math.min(b.bottom,innerHeight)-Math.max(b.top,0);
                return x.complete&&x.naturalWidth>=160&&x.naturalHeight>=120&&b.width>=80&&b.height>=80&&w>=60&&h>=60&&style.visibility==="visible"&&style.display!=="none";
            })||null;
        }''',{'pattern':ID_RE.pattern,'explicit':bool(selector)},timeout=2000)
        element=handle.as_element()
        if not element:return '', 'not_visible'
        # Element screenshots can scroll. Restore the top-level scroll position.
        page=node.page
        pos=page.evaluate('() => [scrollX,scrollY]')
        try:
            name=save_png(element.screenshot(timeout=3500,animations='disabled'))
            return (name,'saved') if name else ('','invalid_png')
        finally:
            page.evaluate('p=>window.scrollTo(p[0],p[1])',pos)
    except Exception as exc:
        return '',type(exc).__name__
    finally:
        if handle:
            try:handle.dispose()
            except Exception:pass

def capture(page,country,keyword,selector,scrolls,cancelled=lambda:False,on_batch=None,archive=False,log=None):
    if not archive:return _capture(page,country,keyword,selector,scrolls,cancelled,on_batch,False,log,None)
    with LoadedImages(page) as loaded:
        try:return _capture(page,country,keyword,selector,scrolls,cancelled,on_batch,True,log,loaded)
        finally:
            if log:log(f'Yüklenen görsel yanıtları: {len(loaded.responses)} · okuma hatası: {loaded.errors}')

def _capture(page,country,keyword,selector,scrolls,cancelled,on_batch,archive,log,loaded):
    url='https://www.facebook.com/ads/library/?'+urlencode({'active_status':'active','ad_type':'all','country':country,'q':keyword,'search_type':'keyword_unordered'})
    if cancelled():return []
    response=page.goto(url,wait_until='domcontentloaded',timeout=60000)
    status=response.status if response else None
    # Refuse before processing cards, even if the error response renders content.
    reason=access_reason(status,page.url,'')
    if reason:
        try:diagnostic=save_diagnostic(page,status,reason,response)
        except Exception as e:diagnostic='Teşhis kaydedilemedi: '+type(e).__name__
        raise AccessBlocked(reason,status,diagnostic)
    page.wait_for_timeout(3000)
    seen={};media_counts={}
    if log:log('Görsel arşivi: '+('AÇIK' if archive else 'KAPALI'))
    for i in range(scrolls+1):
        if cancelled():break
        body=page.locator('body').inner_text(timeout=10000)
        status=response.status if response else None
        reason=page_access_reason(page,status,body)
        if reason:
            try:
                diagnostic=save_diagnostic(page,status,reason,response)
            except Exception as e:
                diagnostic='Teşhis kaydedilemedi: '+type(e).__name__
            raise AccessBlocked(reason,status,diagnostic)
        if selector:
            cards=page.locator(selector)
        else:
            # Locate the smallest ID label and climb to a single-ad card with enough text.
            cards=page.get_by_text(ID_RE)
        fresh=[]
        for j in range(min(cards.count(),150)):
            if cancelled():break
            node=cards.nth(j)
            try:
                payload=node.evaluate('''(el,opts) => {
                    let best=el; const idRe=new RegExp(opts.pattern,'gi');
                    if(!opts.explicit){for(let p=el.parentElement,i=0;p&&i<9;p=p.parentElement,i++){
                        let s=p.innerText||"";let ids=s.match(idRe)||[];
                        if(ids.length>1||s.length>10000)break;
                        if(ids.length===1&&s.length>(best.innerText||"").length)best=p;
                    }}
                    const links=[...best.querySelectorAll("a[href]")].map(a=>a.href).slice(0,60);
                    const images=[...best.querySelectorAll("img")].filter(x=>x.naturalWidth>=160&&x.naturalHeight>=120&&x.getBoundingClientRect().width>=80).map(x=>x.currentSrc||x.src).slice(0,12);
                    const posters=[...best.querySelectorAll("video[poster]")].map(x=>x.poster).slice(0,6);
                    return {text:best.innerText||"",links,images:[...images,...posters]};
                }''',{'pattern':ID_RE.pattern,'explicit':bool(selector)},timeout=3000)
                row=parse_card(payload['text'],country,keyword,page.url)
                if row:
                    row=extract_fields({**row,'landing_urls':payload['links'],'image_urls':payload['images']})
                if row:
                    key=row['ad_id'];previous=seen.get(key)
                    if previous and previous.get('media_files'):continue
                    if archive and not cancelled() and row.get('discovery_tag')!='restricted_candidate':
                        name,outcome=loaded.archive(row.get('image_urls',[])) if loaded else ('','response_missing_or_invalid')
                        media_counts[outcome]=media_counts.get(outcome,0)+1
                        if not name:
                            name,outcome=archive_candidate(node,selector)
                            media_counts[outcome]=media_counts.get(outcome,0)+1
                        if name:row['media_files']=[name]
                    # Save upgrades when a previously off-screen card becomes visible.
                    if previous is None or row.get('media_files'):
                        seen[key]=row;fresh.append(row)
            except Exception:continue
        if fresh and on_batch:on_batch(fresh)
        if cancelled():break
        if i<scrolls:page.mouse.wheel(0,1200);page.wait_for_timeout(3500)
    if archive and log:log('Görsel arşivi sonucu: '+(', '.join(f'{k}={v}' for k,v in sorted(media_counts.items())) or 'uygun kart yok'))
    return list(seen.values())

def save(path,rows):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS,extrasaction='ignore');writer.writeheader();writer.writerows({**row,**{k:json.dumps(row.get(k,[]),ensure_ascii=False) for k in ('landing_urls','display_domains','image_urls','media_files')}} for row in rows)

def main():
    p=argparse.ArgumentParser();p.add_argument('--countries',default='US,GB,DE');p.add_argument('--keyword');p.add_argument('--queries-per-country',type=int,default=2);p.add_argument('--scrolls',type=int,default=2);p.add_argument('--output',default='captures/ads.csv');p.add_argument('--authorized',action='store_true');p.add_argument('--card-selector');p.add_argument('--ollama',action='store_true');args=p.parse_args()
    if not args.authorized:p.error('RPA için Meta tarafından izin verilmiş otomatik erişim gerekir. --authorized yalnızca bu izne sahipseniz kullanılır.')
    countries=[c.strip().upper() for c in args.countries.split(',')];rows={}
    if any(c not in COUNTRIES and c!='TR' for c in countries):p.error('Desteklenmeyen ülke')
    with sync_playwright() as pw:
        ctx=pw.chromium.launch_persistent_context('local-browser-profile',headless=False,locale='en-US');page=ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            for country in countries:
                terms=[args.keyword] if args.keyword else KEYWORDS.get(COUNTRIES.get(country,'en'),KEYWORDS['en'])[:max(1,min(7,args.queries_per_country))]
                for term in terms:
                    batch=capture(page,country,term,args.card_selector,max(0,min(5,args.scrolls)))
                    print(country,term,len(batch),'reklam',flush=True)
                    for ad in batch:rows[(ad['country'],ad['ad_id'])]=ad
                    save(args.output,rows.values());time.sleep(3)
        finally:ctx.close();save(args.output,rows.values())
    if args.ollama:
        for k,ad in list(rows.items()):
            try:rows[k]=extract_product(ad)
            except Exception as e:print('Ollama:',e);break
            save(args.output,rows.values())
    print('Kaydedildi:',args.output,'— ürün/aktiflik/tarih alanlarını kontrol edin; boş ürünleri doldurun.')
if __name__=='__main__':main()
