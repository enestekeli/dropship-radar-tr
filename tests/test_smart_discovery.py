import unittest
from smart_discovery import query_history,recommendations,smart_report
from jobs import ScanManager

def run(term='buy 1 get 1 free',status='completed',measured=True):
    x={'plan':[('US',term)],'done':int(status=='completed'),'status':status}
    if measured:x['query_results']=[{'country':'US','term':term,'status':status,'captured':49,'new_records':0,'new_priority':0,'archived':45}]
    return x

class SmartTests(unittest.TestCase):
    def test_old_history_unknown(self):
        h=query_history([run(measured=False)])[('US','buy 1 get 1 free')]
        self.assertEqual((h['attempts'],h['measured'],h['new_pct']),(1,0,None))
    def test_low_yield_deprioritized(self):
        p=recommendations([], [run()], ['US'],3)
        self.assertNotIn('buy 1 get 1 free',[x['term'] for x in p])
        self.assertGreaterEqual(len({x['source'] for x in p}),2)
    def test_failed_not_suggested(self):
        p=recommendations([], [run(status='failed')], ['US'],7)
        self.assertNotIn('buy 1 get 1 free',[x['term'] for x in p])
    def test_bounds(self):
        self.assertEqual(len(recommendations([],[],['US','DE','GB'],2)),6)
        self.assertLessEqual(len(recommendations([],[],['US','DE','GB','FR','NL'],7)),21)
        with self.assertRaises(ValueError):recommendations([],[],['TR'],1)
    def test_cancelled_not_completed(self):
        self.assertEqual(query_history([run(status='cancelled')]),{})
    def test_query_attribution(self):
        def runner(cfg,stop,log,save,progress):
            a={'country':'US','ad_id':'1'}
            b={'country':'US','ad_id':'2','candidate_kind':'physical_candidate','candidate_score':75}
            save([a,b]);cfg['record_query']('US','a',[a,b],'completed',1);progress()
            cfg['record_query']('US','b',[b],'completed',2);progress()
        m=ScanManager(lambda rows:None,runner,known_keys=lambda:[('US','1')])
        m.start({'authorized':True,'countries':['US'],'mode':'smart'})
        m.thread.join(2);q=m.snapshot()['query_results']
        self.assertEqual([x['new_records'] for x in q],[1,0])
        self.assertEqual([x['new_priority'] for x in q],[1,0])
    def test_report(self):
        self.assertEqual(len(smart_report([],[],['DE'],1)['suggestions']),1)
