import unittest
from opportunity_v3 import *
from research_v2 import identity_packet

def product():
    return {'product_id':'p1','name':'Kablo tutucu','identity':'Kablo klipsi','aliases':[],'ad_refs':['US:1','GB:1'],'suitability':'candidate'}
def source(**kw):
    return {'kind':'supplier','seller':'X','url':'https://example.com/p','price_try':100,'shipping_try':20,'observed_date':'2026-12-05','note':'Test', 'match':'exact','vat':'included','stock':'yes','direct_ship':'yes','moq':1,'units':1,**kw}
def result(batch,src=None):
    return {'schema':SCHEMA,'batch_id':batch['batch_id'],'web_access':True,'results':[{'product_id':'p1','summary':'Test','turkey_market':'Test','sources':[source()] if src is None else src,'assessment':{k:{'level':'strong','reason':'Test'} for k in ('problem','creative','logistics','competition')}}]}
class OpportunityTests(unittest.TestCase):
    def test_categories(self):
        p=category_plan(['US','DE','GB'],3,['home','pets','cleaning'])
        self.assertEqual(len(p),9);self.assertEqual(len({x['category'] for x in p if x['country']=='US'}),3)
        self.assertFalse(any('free shipping'==x['term'] for x in p))
    def test_country_cap_fair(self):
        p=category_plan(list(COUNTRIES),7)
        self.assertEqual(len(p),21);self.assertEqual(len({x['country'] for x in p}),8)
    def test_invalid_category(self):
        with self.assertRaises(ValueError):category_plan(['US'],2,['bad'])
    def test_failed_query(self):
        first=category_plan(['US'],1,['home'])[0]
        history=[{'plan':[['US',first['term']]],'status':'failed','done':0}]
        self.assertNotEqual(category_plan(['US'],1,['home'],history)[0]['term'],first['term'])
    def test_problem(self):self.assertEqual(screen('reusable pet hair remover')['state'],'priority')
    def test_ordinary(self):self.assertEqual(screen('bamboo boxer')['state'],'deprioritized')
    def test_uncertain(self):self.assertEqual(screen('buy now')['state'],'review')
    def test_no_delete(self):
        r=enrich_radar({'clusters':[{'id':'g','title':'quartz watch','physical_candidate':True,'score':99,'ads':[]}],'suggestions':[]})
        self.assertEqual(len(r['clusters']),1);self.assertEqual(identity_packet(r,[],scope='opportunity')['count'],0)
    def test_no_deep_before_quick(self):
        with self.assertRaises(ValueError):opportunity_packet([product()],['p1'],'deep')
    def test_validate(self):
        b=opportunity_packet([product()],['p1']);r=validate_opportunity(result(b),b)
        self.assertEqual(r['results'][0]['sources'][0]['unit_total_try'],120)
        self.assertEqual(opportunity_packet([product()],['p1'],'deep',[r])['stage'],'deep')
    def test_duplicate_source(self):
        b=opportunity_packet([product()],['p1'])
        with self.assertRaises(ValueError):validate_opportunity(result(b,[source(),source()]),b)
    def test_unknown(self):
        p=score_product(product());self.assertIsNone(p['score']);self.assertEqual(p['parts']['foreign'],1)
    def test_no_margin(self):
        b=opportunity_packet([product()],['p1']);r=validate_opportunity(result(b),b)['results'][0]
        p=score_product(product(),r);self.assertIsNone(p['parts']['margin']);self.assertIsNone(p['parts']['competition']);self.assertIsNone(p['score'])
    def test_scenario(self):
        s=scenario({'sale':500,'landed':150,'cpa':80,'fees':30,'returns':20,'other':20})
        self.assertEqual(s['profit'],200);self.assertEqual(s['margin_pct'],40)
        with self.assertRaises(ValueError):scenario({'sale':500})
    def test_ready(self):
        b=opportunity_packet([product()],['p1']);r=validate_opportunity(result(b,[source(),source(kind='demand',url='https://example.org/d',price_try=None,shipping_try=None),source(kind='competition',url='https://example.net/c',price_try=None,shipping_try=None)]),b)['results'][0]
        p=score_product(product(),r,scenario({'sale':500,'landed':150,'cpa':80,'fees':30,'returns':20,'other':20}))
        self.assertEqual(p['coverage'],100);self.assertEqual(p['score'],96)
    def test_supplier_not_dropship(self):
        b=opportunity_packet([product()],['p1']);r=validate_opportunity(result(b,[source(direct_ship='unknown')]),b)['results'][0]
        self.assertEqual(score_product(product(),r)['parts']['supply'],10)
