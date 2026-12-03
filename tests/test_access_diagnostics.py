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
