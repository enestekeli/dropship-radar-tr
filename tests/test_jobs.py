import unittest, threading, tempfile
from pathlib import Path
from jobs import ScanManager, validate
import app

class JobTests(unittest.TestCase):
    def cfg(self,**kw):return {'authorized':True,'countries':['US','DE'],'queries':2,**kw}
    def test_permission(self):
        with self.assertRaises(ValueError):validate(self.cfg(authorized=False))
    def test_plan(self):
        self.assertEqual(len(validate(self.cfg())['plan']),4)
        self.assertEqual(len(validate(self.cfg(keyword='pet'))['plan']),2)
    def test_validation(self):
        for cfg in (self.cfg(countries=['XX']),self.cfg(scrolls=9),self.cfg(queries=True)):
            with self.assertRaises(ValueError):validate(cfg)
    def test_dedup_count(self):
        stored=[]
        def runner(cfg,stop,log,save,progress):
            row={'country':'US','ad_id':'123'};save([row]);save([{**row,'product':'test'}]);progress()
        m=ScanManager(stored.extend,runner);m.start(self.cfg());m.thread.join(2)
        self.assertEqual(m.snapshot()['status'],'completed');self.assertEqual(m.snapshot()['captured'],1);self.assertEqual(len(stored),2)
    def test_stop_and_single_worker(self):
        started=threading.Event()
        def runner(cfg,stop,log,save,progress):started.set();stop.wait(2)
        m=ScanManager(lambda rows:None,runner);m.start(self.cfg());self.assertTrue(started.wait(1))
        with self.assertRaises(ValueError):m.start(self.cfg())
        m.stop();m.thread.join(2);self.assertEqual(m.snapshot()['status'],'cancelled')
    def test_failure_retains_count(self):
        def runner(cfg,stop,log,save,progress):save([{'country':'US','ad_id':'1'}]);raise RuntimeError('blocked')
        m=ScanManager(lambda rows:None,runner);m.start(self.cfg());m.thread.join(2)
        self.assertEqual(m.snapshot()['status'],'failed');self.assertEqual(m.snapshot()['captured'],1)
    def test_preserves_manual_review(self):
        original=app.DB
        try:
            with tempfile.TemporaryDirectory() as tmp:
                app.DB=Path(tmp)/'test.sqlite3'
                row={'country':'US','ad_id':'1','product':'doğru ürün','review_required':False,'advertiser':'A'}
                app.store('ads',[row]);app.store_scan([{'country':'US','ad_id':'1','product':'','advertiser':'','review_required':True}])
                result=app.records('ads')[0]
                self.assertEqual(result['product'],'doğru ürün');self.assertFalse(result['review_required']);self.assertEqual(result['advertiser'],'A')
        finally:app.DB=original
if __name__=='__main__':unittest.main()
