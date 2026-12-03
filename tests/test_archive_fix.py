import unittest
from unittest.mock import MagicMock,patch
from rpa import archive_candidate
from ad_quality import extract_fields
from jobs import ScanManager

class ArchiveFixTests(unittest.TestCase):
    def test_archive_visible(self):
        node=MagicMock()
        handle=node.evaluate_handle.return_value
        element=handle.as_element.return_value
        element.screenshot.return_value=b'png'
        node.page.evaluate.return_value=[0,40]
        with patch('rpa.save_png',return_value='saved.png'):
            self.assertEqual(archive_candidate(node,None),('saved.png','saved'))
        handle.dispose.assert_called_once()
        self.assertEqual(node.page.evaluate.call_count,2)
    def test_archive_no_element(self):
        node=MagicMock();node.evaluate_handle.return_value.as_element.return_value=None
        self.assertEqual(archive_candidate(node,None),('','not_visible'))
    def test_archive_error(self):
        node=MagicMock();node.evaluate_handle.side_effect=RuntimeError('example')
        self.assertEqual(archive_candidate(node,None),('','RuntimeError'))
    def test_service(self):
        for name in ['Uber Eats','National Express','Fachverband Haushaltsgeräte','Glowify App Selfie Enhancer & Filters']:
            a=extract_fields({'raw_text':name+'\nSponsored\nExample'})
            self.assertEqual(a['discovery_tag'],'service_candidate')
    def test_restricted(self):
        a=extract_fields({'raw_text':'Example\nSponsored\nTo see this content, you need to confirm your age by logging in.'})
        self.assertEqual(a['discovery_tag'],'restricted_candidate')
    def test_new_counts(self):
        def runner(cfg,stop,log,save,progress):
            save([{'country':'US','ad_id':'1'},{'country':'US','ad_id':'2'}])
            save([{'country':'US','ad_id':'2','media_files':['x']}])
            progress()
        m=ScanManager(lambda rows:None,runner,known_keys=lambda:[('US','1')])
        m.start({'authorized':True,'countries':['US'],'archive':True})
        m.thread.join(2);s=m.snapshot()
        self.assertEqual((s['captured'],s['new_records'],s['archived_records']),(2,1,1))
        self.assertTrue(s['archive_enabled'])
