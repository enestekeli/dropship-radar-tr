import unittest
from product_radar import build_radar,product_url,words,similarity,hamming,span

def ad(id='1',country='US',seller='Example',path='lamp',copy='A bright lamp',seen='2026-12-03'):
    url='https://example.com/products/'+path if path else ''
    return {'ad_id':id,'country':country,'observed_at':seen+'T00:00:00Z','raw_text':'Active\nLibrary ID: '+id+'\nStarted running on 1 November 2026\n'+seller+'\nSponsored\n'+copy+' '+url}

class RadarTests(unittest.TestCase):
    def test_url_tracking(self):
        self.assertEqual(product_url('https://example.com/products/lamp?utm_source=fb&variant=2&fbclid=x'),'example.com/products/lamp?variant=2')
        self.assertFalse(product_url('https://example.com/'))
    def test_same_product_path(self):
        r=build_radar([ad(),ad('2')]);self.assertEqual(len(r['clusters']),1)
        self.assertEqual(r['clusters'][0]['unique_ids'],2)
        self.assertEqual(r['clusters'][0]['reason'],'same_product_url')
    def test_id_across_countries(self):
        r=build_radar([ad(),ad(country='GB')]);g=r['clusters'][0]
        self.assertEqual((g['records'],g['unique_ids'],g['countries']),(2,1,['GB','US']))
    def test_distinct_paths(self):
        self.assertEqual(len(build_radar([ad(),ad('2',path='brush')])['clusters']),2)
    def test_different_seller(self):
        self.assertEqual(len(build_radar([ad(),ad('2',seller='Another')])['clusters']),2)
    def test_bridge_not_merged(self):
        middle=ad('2');middle['landing_urls']=['https://example.com/products/brush']
        self.assertEqual(len(build_radar([ad(),middle,ad('3',path='brush')])['clusters']),3)
    def test_variants_conservative(self):
        self.assertNotEqual(product_url('https://x.com/products/lamp?variant=1'),product_url('https://x.com/products/lamp?variant=2'))
    def test_excluded_retained_in_counts(self):
        r=build_radar([ad(),ad('2',seller='PayPal')]);self.assertEqual((r['eligible_records'],r['excluded_records']),(1,1))
    def test_observation_span(self):
        g=build_radar([ad()])['clusters'][0];self.assertEqual(g['longest_observed_days'],32)
        self.assertIsNone(span({'active':'yes','start_date':'2026-12-04','observed_at':'2026-12-03'}))
        self.assertIsNone(span({'active':'no'}))
    def test_score_bounds(self):
        g=build_radar([ad(str(i)) for i in range(30)])['clusters'][0]
        self.assertLessEqual(g['score'],100);self.assertEqual(g['score'],sum(g['score_parts'].values()))
    def test_similarity_not_merge(self):
        copy='Wonderful compact lamp bright adjustable rechargeable portable lightweight durable bedroom'
        r=build_radar([ad(copy=copy,path=''),ad('2',copy=copy,path='')])
        self.assertEqual(len(r['clusters']),2);self.assertEqual(len(r['suggestions']),1)
    def test_similarity_math(self):
        self.assertEqual(hamming(0,7),3);self.assertEqual(similarity(words('bright lamp'),words('bright lamp')),1)
