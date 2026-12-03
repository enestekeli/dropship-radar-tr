import unittest,tempfile,zipfile,io,json
from pathlib import Path
from intelligence import advertiser_index,seller_plan,group_ads,history_summary
from external_research import make_packet
from ad_quality import extract_fields
from jobs import ScanManager,validate
import media_archive as m

def ad(id='1',country='US',name='Example',copy='A lamp',day='2026-12-03'):
    return {'ad_id':id,'country':country,'observed_at':day+'T00:00:00Z','raw_text':'Active\nLibrary ID: '+id+'\n'+name+'\nSponsored\n'+copy}
class IntelTests(unittest.TestCase):
    def test_sellers(self):
        a=advertiser_index([ad(),ad(country='GB'),ad('2',copy='A chair')])[0]
        self.assertEqual((a['records'],a['unique_ids'],a['copy_groups']),(3,2,2))
        self.assertEqual(a['countries'],['GB','US'])
    def test_plan(self):
        self.assertEqual(seller_plan([ad()],['example'],['US','DE']),[('US','Example')])
    def test_invalid_plan(self):
        with self.assertRaises(ValueError):seller_plan([ad()],['unknown'],['US'])
    def test_groups(self):
        ads=[extract_fields(x) for x in [ad(),ad(country='GB'),ad('2'),ad('3',copy='Different')]]
        self.assertEqual(sorted(map(len,group_ads(ads))),[1,3])
    def test_history(self):
        rows=history_summary([ad(day='2026-12-02'),ad(),ad('2')])
        self.assertEqual((rows[0]['observed'],rows[0]['first_seen'],rows[0]['seen_before']),(2,1,1))
    def test_app_tag(self):
        a=extract_fields(ad(name='Glowify App',copy='https://play.google.com/store/apps/details?id=example'))
        self.assertEqual(a['discovery_tag'],'service_candidate')
    def test_filter_packet(self):
        p=make_packet([ad(),ad('2',name='PayPal')],scope='candidates')
        self.assertEqual(p['count'],1)
        self.assertEqual(p['evidence_groups'],[['US:1']])
    def test_archive_flag(self):
        self.assertTrue(validate({'authorized':True,'countries':['US'],'archive':True})['archive'])
    def test_run_history(self):
        result=[]
        manager=ScanManager(lambda rows:None,lambda cfg,stop,log,save,progress:progress(),on_finish=result.append)
        manager.start({'authorized':True,'countries':['US']});manager.thread.join(2)
        self.assertEqual(result[0]['status'],'completed')
        self.assertTrue(result[0]['run_id'])
    def test_archive_bundle(self):
        original=m.ROOT
        try:
            with tempfile.TemporaryDirectory() as tmp:
                m.ROOT=Path(tmp)
                data=b'\x89PNG\r\n\x1a\nsample'
                n=m.save_png(data)
                self.assertEqual(m.save_png(data),n)
                self.assertIsNone(m.path_for('../secret'))
                self.assertEqual(m.save_png(b'bad'),'')
                p=make_packet([{**ad(),'media_files':[n]}])
                with zipfile.ZipFile(io.BytesIO(m.bundle(p))) as z:
                    self.assertEqual(z.read('media/'+n),data)
                    self.assertEqual(json.loads(z.read('research.json'))['media_manifest']['included'],[n])
        finally:m.ROOT=original
