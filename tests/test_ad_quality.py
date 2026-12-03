import unittest
from ad_quality import extract_fields, quality_report, external_url
from external_research import make_packet
from jobs import validate

SAMPLE={'ad_id':'123','country':'US','raw_text':'\u200b\nActive\nLibrary ID: 123\nStarted running on 26 May 2023\nPlatforms\n3 ads use this creative and text\nSee summary details\nExample Brand\nSponsored\nA handy lamp https://example.com/products/lamp\n0:00 / 0:26\nEXAMPLE.COM\nShop Now'}
class QualityTests(unittest.TestCase):
    def test_parse_explicit_fields(self):
        a=extract_fields(SAMPLE)
        self.assertEqual((a['advertiser'],a['start_date'],a['active'],a['creative_ad_count']),('Example Brand','2023-05-26','yes',3))
        self.assertEqual(a['landing_urls'],['https://example.com/products/lamp'])
    def test_manual_data(self):
        a=extract_fields({**SAMPLE,'advertiser':'Manual','active':'no'})
        self.assertEqual((a['advertiser'],a['active']),('Manual','no'))
    def test_unknown(self):
        a=extract_fields({'raw_text':'Started running on 99 Xxx 2026'})
        self.assertFalse(a.get('start_date'))
        self.assertEqual(a['discovery_tag'],'unclear')
    def test_meta_url(self):
        self.assertEqual(external_url('https://www.facebook.com/ads/library/'),'')
        self.assertEqual(external_url('https://l.facebook.com/l.php?u=https%3A%2F%2Fexample.com%2Fp'),'https://example.com/p')
    def test_image_candidates(self):
        self.assertEqual(extract_fields({**SAMPLE,'image_urls':['https://cdn.example.com/a.jpg','data:abc','https://cdn.example.com/a.jpg']})['image_urls'],['https://cdn.example.com/a.jpg'])
    def test_multi_country(self):
        q=quality_report([SAMPLE,{**SAMPLE,'country':'GB'}])
        self.assertEqual((q['total'],q['unique_ad_ids'],q['multi_country_ids'],q['copy_groups']),(2,1,1,1))
    def test_candidate_not_deleted(self):
        a=extract_fields({**SAMPLE,'advertiser':'PayPal'})
        self.assertEqual(a['discovery_tag'],'service_candidate')
        self.assertEqual(make_packet([a])['count'],1)
    def test_export_enriched(self):
        a=make_packet([SAMPLE])['ads'][0]
        self.assertEqual(a['start_date'],'2023-05-26')
        self.assertTrue(a['copy_hash'])
    def test_focused(self):
        cfg=validate({'authorized':True,'countries':['US'],'mode':'focused','queries':2})
        self.assertEqual(cfg['plan'][0],('US','buy 1 get 1 free'))
    def test_manual_review_not_assumed(self):
        self.assertTrue(extract_fields({**SAMPLE,'review_required':True})['review_required'])
