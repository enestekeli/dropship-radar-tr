import unittest
from radar import normalize, number, offers, economics, report, csv_rows, xml_rows, ad_signals
from rpa import parse_card
from discovery import COUNTRIES, KEYWORDS
P={'name':'kedi tüy toplayıcı'}
O={'name':P['name'],'price':'65','shipping':'30','drop_fee':'0','annual_fee':'0','moq':'1','stock':'1','vat_included':'yes','dropship':'yes','confirmed_match':'yes','url':'https://example.com/p'}
class RadarTests(unittest.TestCase):
 def test_normalize(self):self.assertEqual(normalize('TÜY TOPLAYICI'),'tuy toplayici')
 def test_number(self):self.assertEqual(number('1.234,56 TL'),1234.56);self.assertIsNone(number('NaN'));self.assertIsNone(number(''))
 def test_rank_cost(self):self.assertEqual([r['unit_cost'] for r in offers(P,[{**O,'price':'20','shipping':'100'},O,{**O,'shipping':''}])],[95,120,None])
 def test_missing_fee(self):self.assertFalse(offers(P,[{**O,'annual_fee':''}])[0]['eligible'])
 def test_no_stock(self):self.assertFalse(offers(P,[{**O,'stock':'0'}])[0]['eligible'])
 def test_no_confirm(self):self.assertFalse(offers(P,[{**O,'confirmed_match':''}])[0]['eligible'])
 def test_moq(self):self.assertFalse(offers(P,[{**O,'moq':'2'}])[0]['eligible'])
 def test_barcode_mismatch(self):self.assertEqual(offers({**P,'barcode':'123'},[{**O,'barcode':'456'}]),[])
 def test_fee_amortization(self):self.assertEqual(offers(P,[{**O,'annual_fee':'1000'}],100)[0]['unit_cost'],105)
 def test_econ(self):self.assertEqual(economics(349,95,80,10,2,15,10)['profit'],107.12)
 def test_econ_missing(self):self.assertIsNone(economics(349,None,80,10,2,15,10))
 def test_econ_invalid(self):self.assertIsNone(economics(349,95,80,100,2,15,10))
 def test_parse(self):self.assertEqual(parse_card('Library ID: 1234\nAd','US','pet','https://example.com')['ad_id'],'1234');self.assertIsNone(parse_card('no id','US','pet',''))
 def test_dedup(self):
  a={'ad_id':'1','product':P['name'],'country':'US','active':'yes','advertiser':'test'}
  self.assertEqual(ad_signals(P,[a,a,{**a,'ad_id':'2','country':'TR'}])['ads'],1)
 def test_unreviewed(self):self.assertEqual(ad_signals(P,[{'ad_id':'1','product':P['name'],'active':'yes','review_required':True}])['active'],0)
 def test_xml(self):self.assertEqual(xml_rows('<root><product><title>Test</title></product></root>',{'item':'product','name':'title'}),[{'name':'Test'}])
 def test_csv(self):self.assertEqual(csv_rows('name,price\nabc,1\n'),[{'name':'abc','price':'1'}])
 def test_report_unknown(self):self.assertIsNone(report(P,[],[],[],{})['economics'])
 def test_keywords(self):self.assertTrue(all(v in KEYWORDS for v in COUNTRIES.values()))
if __name__=='__main__':unittest.main()
