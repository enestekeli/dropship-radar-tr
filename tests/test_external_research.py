import unittest
from external_research import make_packet,validate_result,VERSION
class ExternalResearchTests(unittest.TestCase):
    def setUp(self):
        self.batch=make_packet([{'country':'US','ad_id':'1','raw_text':'ad'},{'country':'DE','ad_id':'2','raw_text':'ad'}])
        self.data={'schema':VERSION,'batch_id':self.batch['batch_id'],'web_access':True,'products':[{'name':'Kedi fırçası','ad_refs':['US:1'],'sources':[]}],'skipped_refs':[{'ref':'DE:2','reason':'hizmet'}]}
    def test_packet(self):
        self.assertEqual(self.batch['count'],2);self.assertEqual(self.batch['ads'][0]['ref'],'DE:2')
    def test_valid_result(self):
        self.assertEqual(validate_result(self.data,self.batch)['products'][0]['name'],'Kedi fırçası')
    def test_missing_refs(self):
        self.data['skipped_refs']=[]
        with self.assertRaises(ValueError):validate_result(self.data,self.batch)
    def test_unknown_ref(self):
        self.data['products'][0]['ad_refs']=['US:99']
        with self.assertRaises(ValueError):validate_result(self.data,self.batch)
    def test_wrong_batch(self):
        self.data['batch_id']='wrong'
        with self.assertRaises(ValueError):validate_result(self.data,self.batch)
    def test_source_order_and_null(self):
        self.data['products'][0]['sources']=[{'kind':'supplier','url':'https://example.com/a','price_try':None},{'kind':'supplier','url':'https://example.com/b','price_try':100,'observed_date':'2026-12-03'},{'kind':'supplier','url':'https://example.com/c','price_try':20,'observed_date':'2026-12-03'}]
        self.assertEqual([s['price_try'] for s in validate_result(self.data,self.batch)['products'][0]['sources']],[20,100,None])
    def test_price_needs_date(self):
        self.data['products'][0]['sources']=[{'kind':'supplier','url':'https://example.com/a','price_try':20}]
        with self.assertRaises(ValueError):validate_result(self.data,self.batch)
    def test_no_web_no_sources(self):
        self.data['web_access']=False;self.data['products'][0]['sources']=[{'kind':'supplier','url':'https://example.com/a'}]
        with self.assertRaises(ValueError):validate_result(self.data,self.batch)
