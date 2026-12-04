import unittest
from research_v2 import *

def radar():
    return {'clusters':[{'id':'g1','title':'lamp','score':90,'reason':'single_ad','physical_candidate':True,'ads':[{'ref':'US:1','ad_copy':'lamp'},{'ref':'US:2','ad_copy':'lamp'}]}],'suggestions':[]}

class ResearchV2Tests(unittest.TestCase):
    def setUp(self):
        self.b=identity_packet(radar(),[])
        self.d={'schema':IDENTITY,'batch_id':self.b['batch_id'],'products':[{'name':'Lamba','identity':'Şarjlı lamba','ad_refs':['US:1','US:2'],'reason':'Metin','confidence':'medium','suitability':'candidate'}],'skipped_refs':[]}
    def test_identity(self):
        self.assertEqual(len(validate_identity(self.d,self.b)['products']),1)
    def test_missing(self):
        self.d['products'][0]['ad_refs']=['US:1']
        with self.assertRaises(ValueError):validate_identity(self.d,self.b)
    def test_duplicate(self):
        self.d['products'][0]['ad_refs']=['US:1','US:1']
        with self.assertRaises(ValueError):validate_identity(self.d,self.b)
    def test_scope(self):
        self.assertFalse(identity_packet(radar(),[],scope='unclear')['ads'])
    def test_covered(self):
        self.assertFalse(identity_packet(radar(),[validate_identity(self.d,self.b)])['ads'])
    def test_unknown_existing(self):
        self.d['products'][0]['existing_product_id']='unknown'
        with self.assertRaises(ValueError):validate_identity(self.d,self.b)
    def test_reject_market(self):
        self.d['products'][0]['suitability']='reject'
        c=catalog([validate_identity(self.d,self.b)])
        with self.assertRaises(ValueError):market_packet(c,[c[0]['product_id']])
    def market(self):
        c=catalog([validate_identity(self.d,self.b)]);pid=c[0]['product_id'];b=market_packet(c,[pid])
        return b,{'schema':MARKET,'batch_id':b['batch_id'],'web_access':True,'results':[{'product_id':pid,'sources':[{'kind':'supplier','url':'https://example.com/p','price_try':100,'shipping_try':20,'observed_date':'2026-12-05'}]}]}
    def test_total(self):
        b,d=self.market();r=validate_market(d,b)
        self.assertEqual(r['results'][0]['sources'][0]['known_price_plus_shipping_try'],120)
    def test_unknown_shipping(self):
        b,d=self.market();d['results'][0]['sources'][0]['shipping_try']=None
        self.assertIsNone(validate_market(d,b)['results'][0]['sources'][0]['known_price_plus_shipping_try'])
    def test_no_web(self):
        b,d=self.market();d['web_access']=False
        with self.assertRaises(ValueError):validate_market(d,b)
    def test_missing_market_product(self):
        b,d=self.market();d['results']=[]
        with self.assertRaises(ValueError):validate_market(d,b)
    def test_unknown_market_product(self):
        b,d=self.market();d['results'][0]['product_id']='unknown'
        with self.assertRaises(ValueError):validate_market(d,b)
