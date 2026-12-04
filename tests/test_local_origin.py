import unittest
from app import allowed_origin

class LocalOriginTests(unittest.TestCase):
    def test_loopback_panel(self):
        for origin in (None,'http://127.0.0.1:8765','http://localhost:8765'):
            self.assertTrue(allowed_origin(origin))
    def test_reject_foreign_origins(self):
        for origin in ('null','https://localhost:8765','http://localhost:9999','http://localhost.evil.example:8765','https://example.com'):
            self.assertFalse(allowed_origin(origin))
