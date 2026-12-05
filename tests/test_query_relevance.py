import unittest
from query_relevance import relevance,relevance_summary,observations
from opportunity_v3 import enrich_radar
from access_control import AccessBlocked

class QueryRelevanceTests(unittest.TestCase):
    def test_sink(self):
        a={'ad_copy':'2-Tier Sliding Under Sink Organizer. Turn cluttered cabinets into organized storage in seconds!'}
        self.assertEqual(relevance(a,'under sink organizer')['state'],'relevant')
    def test_cholesterol(self):
        a={'ad_copy':'My husband started taking a statin in June of last year. Then he took fish oil pills every morning.'}
        self.assertEqual(relevance(a,'under sink organizer')['state'],'unmatched')
    def test_no_search_url_leak(self):
        a={'source_url':'https://www.facebook.com/ads/library/?q=under+sink+organizer','keyword':'under sink organizer','advertiser':'Under Sink Organizer'}
        self.assertEqual(relevance(a,'under sink organizer')['state'],'uncertain')
    def test_generic_word_not_enough(self):
        a={'ad_copy':'Our organizer is designed for travel and keeps your suitcase neat on your next vacation.'}
        self.assertEqual(relevance(a,'under sink organizer')['state'],'unmatched')
    def test_path(self):
        self.assertEqual(relevance({'landing_urls':['https://example.com/products/under-sink-organizer']},'under sink organizer')['state'],'relevant')
    def test_short(self):
        self.assertEqual(relevance({'ad_copy':'Shop now'},'under sink organizer')['state'],'uncertain')
    def test_alias(self):
        self.assertEqual(relevance({'ad_copy':'Keep everything under the sink tidy'},'under sink organizer')['state'],'relevant')
    def test_multiple(self):
        a={'ad_copy':'Cable management clips for desk','category_queries':['under sink organizer','cable management clips']}
        self.assertEqual(relevance_summary(a)['state'],'relevant')
    def test_untracked(self):
        self.assertEqual(relevance_summary({'ad_copy':'Organizer'})['state'],'untracked')
    def test_unmatched_cluster(self):
        a={'ad_copy':'Our laptop stand keeps your desk organized with storage and is available today for delivery','category_queries':['under sink organizer']}
        g={'id':'g','title':'organizer','score':80,'physical_candidate':True,'ads':[a]}
        row=enrich_radar({'clusters':[g]})['clusters'][0]
        self.assertEqual(row['v3']['state'],'deprioritized')
        self.assertEqual(row['v3']['query_relevance']['unmatched'],1)
    def test_uncertain_cluster(self):
        g={'id':'g','title':'organizer','score':80,'physical_candidate':True,'ads':[{'ad_copy':'Shop now','category_queries':['under sink organizer']}]}
        self.assertEqual(enrich_radar({'clusters':[g]})['clusters'][0]['v3']['state'],'review')
    def test_observations(self):
        self.assertEqual(observations({'category_queries':['a','a',None,'b']}),['a','b'])
    def test_access_exception(self):
        e=AccessBlocked('HTTP 403',403,'captures/diagnostics/a.json')
        self.assertEqual(e.status,403);self.assertIn('tarama durduruldu',str(e))
