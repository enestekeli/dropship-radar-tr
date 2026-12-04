import unittest
from ad_quality import extract_fields,quality_report
from external_research import make_packet
from intelligence import advertiser_index

def ad(id,raw):
    return {'ad_id':id,'country':'DE','raw_text':raw}

class MetadataUpgradeTests(unittest.TestCase):
    def test_german(self):
        a=extract_fields(ad('1','Aktiv\nBibliothek-ID: 1\nGeschaltet seit 2. März 2026\nMuster\nGesponsert\nLampe'))
        self.assertEqual((a['active'],a['start_date'],a['advertiser']),('yes','2026-03-02','Muster'))
    def test_french_spanish_dutch(self):
        for prefix,day,sponsor in [('Diffusée depuis le','2 février 2026','Sponsorisé'),('En circulación desde el','2 de febrero de 2026','Patrocinado'),('Gestart op','2 februari 2026','Gesponsord')]:
            a=extract_fields(ad('2',prefix+' '+day+'\nExample\n'+sponsor+'\nA lamp'))
            self.assertEqual((a['start_date'],a['advertiser']),('2026-02-02','Example'))
    def test_us_date(self):
        a=extract_fields(ad('1','Active\nStarted running on November 2, 2026\nExample\nSponsored\nLamp'))
        self.assertEqual(a['start_date'],'2026-11-02')
    def test_copy_not_header(self):
        a=extract_fields(ad('1','Example\nSponsored\nActive\nStarted running on 2 May 2026'))
        self.assertFalse(a.get('active'));self.assertFalse(a.get('start_date'))
    def test_invalid_header(self):
        a=extract_fields(ad('1','Active\nInactive\nLibrary ID: 1\nSponsored\nLamp'))
        self.assertFalse(a.get('active'));self.assertFalse(a.get('advertiser'))
    def test_existing_fields(self):
        a=extract_fields({**ad('1','Aktiv\nExample\nGesponsert\nLampe'),'active':'no','advertiser':'Manual'})
        self.assertEqual((a['active'],a['advertiser']),('no','Manual'))
    def test_priority_scope(self):
        ads=[ad('1','Active\nExample\nSponsored\nLamp https://example.com/products/lamp\nShop now'),ad('2','Example\nSponsored\nHello'),ad('3','PayPal\nSponsored\nLamp https://example.com/products/lamp')]
        self.assertEqual(make_packet(ads,scope='priority')['ads'][0]['ref'],'DE:1')
        self.assertEqual(make_packet(ads,scope='priority')['count'],1)
        self.assertEqual(make_packet(ads)['count'],3)
        self.assertEqual(quality_report(ads)['priority_count'],1)
    def test_digital_and_service(self):
        for copy,kind in [('Online course','digital'),('Book your appointment','service')]:
            a=extract_fields(ad('1','Example\nSponsored\n'+copy))
            self.assertEqual((a['candidate_kind'],a['candidate_score']),(kind,0))
    def test_seller_priority_unique(self):
        a=ad('1','Active\nExample\nSponsored\nLamp https://example.com/products/lamp')
        self.assertEqual(advertiser_index([a,{**a,'country':'GB'}])[0]['priority_ads'],1)
