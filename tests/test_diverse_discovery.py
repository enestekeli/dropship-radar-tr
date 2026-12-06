import unittest
from diverse_discovery import *
from research_v2 import identity_packet

def cluster(i,term,copy,media=()):
    return {'id':str(i),'title':copy,'score':100-i,'reason':'single_ad','physical_candidate':True,'v3':{'state':'priority','priority_score':50},'ads':[{'ref':'US:'+str(i),'ad_copy':copy,'category_queries':[term],'media_files':list(media)}]}

class DiversityTests(unittest.TestCase):
    def test_global_diversity(self):
        p=category_plan(['US','GB','DE'],7)
        self.assertEqual(len(p),21)
        self.assertEqual(len({x['family'] for x in p}),21)
        self.assertEqual(len({x['category'] for x in p}),16)
    def test_history_cross_country(self):
        r=[{'plan':[['US','reusable pet hair remover']],'done':1,'status':'completed'}]
        p=category_plan(['GB'],1,['cleaning'],r)
        self.assertNotEqual(p[0]['family'],'pet_fur')
    def test_old_family(self):
        self.assertEqual(family_for('desk cable organizer'),'cable_order')
        self.assertEqual(family_for('tierpflege bürste'),'grooming')
    def test_one_category(self):
        p=category_plan(['US','GB'],7,['home'])
        self.assertTrue(all(x['category']=='home' for x in p))
        self.assertEqual(len({(x['country'],x['family']) for x in p}),len(p))
    def test_creative_diversity(self):
        gs=[cluster(1,'plant support clips','plant support clips',['same.png']),cluster(2,'plant support clips','plant support clips',['same.png']),cluster(3,'desk cable organizer','desk cable organizer',['different.png'])]
        p=identity_packet({'clusters':gs,'suggestions':[]},[],2,'opportunity')
        self.assertEqual({g['cluster_id'] for g in p['clusters']},{'1','3'})
        self.assertEqual(p['available_clusters'],3)
    def test_deferral_not_deletion(self):
        gs=[cluster(1,'plant support clips','plant support clips',['same.png']),cluster(2,'plant support clips','plant support clips',['same.png'])]
        prior=[{'products':[{'product_id':'p','name':'bitki','identity':'bitki','ad_refs':['US:1']}],'skipped_refs':[]}]
        p=identity_packet({'clusters':gs,'suggestions':[]},prior,1,'opportunity')
        self.assertEqual(p['ads'][0]['ref'],'US:2')
    def test_no_false_family(self):
        g=cluster(1,'plant support clips','cholesterol supplements today')
        self.assertIsNone(cluster_family(g,g['ads']))
    def test_family_round_robin(self):
        gs=[cluster(1,'plant support clips','plant support clips'),cluster(2,'plant support clips','plant support clips'),cluster(3,'desk cable organizer','desk cable organizer')]
        p=identity_packet({'clusters':gs,'suggestions':[]},[],2,'opportunity')
        self.assertEqual(len(p['diversity']['families']),2)
