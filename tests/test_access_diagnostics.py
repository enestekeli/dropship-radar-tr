import unittest
from rpa import access_reason

class AccessDiagnosticTests(unittest.TestCase):
    def test_http_error(self):
        self.assertEqual(access_reason(403,'https://www.facebook.com/ads/library/',''),'HTTP 403')
    def test_login(self):
        self.assertEqual(access_reason(200,'https://www.facebook.com/login/?next=abc',''),'Giriş ekranı')
    def test_checkpoint(self):
        self.assertEqual(access_reason(200,'https://www.facebook.com/checkpoint/',''),'Oturum güvenlik doğrulaması')
    def test_challenge(self):
        self.assertIn('captcha',access_reason(200,'https://www.facebook.com/ads/library/','captcha'))
    def test_normal_page(self):
        self.assertIsNone(access_reason(200,'https://www.facebook.com/ads/library/','Library ID: 123'))


from unittest.mock import MagicMock
from rpa import page_access_reason

class ContextAccessTests(unittest.TestCase):
    def page(self,context):
        p=MagicMock();p.url='https://www.facebook.com/ads/library/';p.evaluate.return_value=context
        return p
    def test_ad_copy_only(self):
        p=self.page({'total':1,'confirmed':1,'challenge':False})
        self.assertIsNone(page_access_reason(p,200,'Sponsored\nTravel airport security check'))
    def test_unconfirmed(self):
        p=self.page({'total':1,'confirmed':0,'challenge':False})
        self.assertIn('security check',page_access_reason(p,200,'Security check').casefold())
    def test_dialog_and_ad(self):
        p=self.page({'total':2,'confirmed':1,'challenge':False})
        self.assertIsNotNone(page_access_reason(p,200,'security check\nsecurity check'))
    def test_challenge_ui(self):
        p=self.page({'total':1,'confirmed':1,'challenge':True})
        self.assertIsNotNone(page_access_reason(p,200,'security check'))
    def test_http_not_waived(self):
        p=self.page({'total':1,'confirmed':1,'challenge':False})
        self.assertEqual(page_access_reason(p,403,'security check'),'HTTP 403')
        p.evaluate.assert_not_called()
    def test_other_signal(self):
        p=self.page({'total':1,'confirmed':1,'challenge':False})
        self.assertIsNotNone(page_access_reason(p,200,'security check captcha'))
        p.evaluate.assert_not_called()
    def test_unknown_dom(self):
        p=self.page(None);p.evaluate.side_effect=RuntimeError('DOM changed')
        self.assertIsNotNone(page_access_reason(p,200,'security check'))
    def test_count_mismatch(self):
        p=self.page({'total':1,'confirmed':1,'challenge':False})
        self.assertIsNotNone(page_access_reason(p,200,'security check security check'))
    def test_wrong_path(self):
        p=self.page({'total':1,'confirmed':1,'challenge':False});p.url='https://www.facebook.com/checkpoint/'
        self.assertEqual(page_access_reason(p,200,'security check'),'Oturum güvenlik doğrulaması')
