"""Reuse completed image responses from the existing permitted browser navigation.

Never issues a request, follows a URL, or opens a new page.
"""
from collections import OrderedDict
from media_archive import save_image, MAX_IMAGE

class LoadedImages:
    def __init__(self,page,max_entries=512):
        self.page=page;self.max_entries=max_entries
        self.responses=OrderedDict();self.saved=OrderedDict()
        self.errors=0
        self.listener=self._finished
    def __enter__(self):
        self.page.on('requestfinished',self.listener)
        return self
    def __exit__(self,*args):
        self.page.remove_listener('requestfinished',self.listener)
        self.responses.clear();self.saved.clear()
    def _remember(self,cache,key,value):
        cache[key]=value;cache.move_to_end(key)
        while len(cache)>self.max_entries:cache.popitem(last=False)
    def _finished(self,request):
        try:
            if request.resource_type!='image':return
            response=request.response()
            if response is None or response.status!=200:return
            headers=response.headers
            if not headers.get('content-type','').lower().startswith(('image/png','image/jpeg','image/webp','image/gif')):return
            size=headers.get('content-length')
            if size and int(size)>MAX_IMAGE:return
            self._remember(self.responses,response.url,response)
        except Exception:self.errors+=1
    def archive(self,urls):
        for url in urls:
            if url in self.saved:return self.saved[url],'cache_reused'
            response=self.responses.get(url)
            if response is None:continue
            try:
                data=response.body()
                name=save_image(data)
                if name:
                    self._remember(self.saved,url,name)
                    return name,'response_saved'
            except Exception:self.errors+=1
        return '', 'response_missing_or_invalid'
