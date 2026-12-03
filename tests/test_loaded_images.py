import unittest,tempfile
from unittest.mock import MagicMock,patch
from pathlib import Path
import media_archive as media
from loaded_images import LoadedImages

PNG=b'\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR'+b'\x00'*8
JPG=b'\xff\xd8\xff\xe0example\xff\xd9'
WEBP=b'RIFF'+b'\x0c\x00\x00\x00'+b'WEBPVP8L'+b'\x00'*4
class LoadedImageTests(unittest.TestCase):
    def test_formats(self):
        self.assertEqual([media.image_extension(x) for x in (PNG,JPG,WEBP,b'<svg/>')],['png','jpg','webp',''])
    def test_store_original(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(media,'ROOT',Path(tmp)):
            name=media.save_image(JPG)
            self.assertTrue(name.endswith('.jpg'))
            self.assertEqual(media.path_for(name).read_bytes(),JPG)
            self.assertEqual(media.save_image(JPG),name)
            self.assertEqual(media.mime_for(name),'image/jpeg')
    def fixture(self):
        req=MagicMock();req.resource_type='image'
        res=req.response.return_value;res.status=200;res.headers={'content-type':'image/jpeg','content-length':str(len(JPG))};res.url='https://cdn.example/a.jpg';res.body.return_value=JPG
        return req,res
    def test_completed_response_and_reuse(self):
        page=MagicMock();req,res=self.fixture()
        with LoadedImages(page) as cache,patch('loaded_images.save_image',return_value='hash.jpg'):
            cache._finished(req)
            self.assertEqual(cache.archive([res.url]),('hash.jpg','response_saved'))
            self.assertEqual(cache.archive([res.url]),('hash.jpg','cache_reused'))
            res.body.assert_called_once()
        page.remove_listener.assert_called_once()
    def test_no_match_no_body(self):
        req,res=self.fixture()
        with LoadedImages(MagicMock()) as cache:
            cache._finished(req)
            self.assertEqual(cache.archive(['https://cdn.example/other.jpg']),('','response_missing_or_invalid'))
            res.body.assert_not_called()
    def test_non_image_or_error(self):
        req,res=self.fixture()
        with LoadedImages(MagicMock()) as cache:
            req.resource_type='document';cache._finished(req)
            req.resource_type='image';res.status=403;cache._finished(req)
            res.status=200;res.headers={'content-type':'text/html'};cache._finished(req)
            self.assertFalse(cache.responses)
    def test_size_limit(self):
        req,res=self.fixture();res.headers['content-length']=str(media.MAX_IMAGE+1)
        with LoadedImages(MagicMock()) as cache:
            cache._finished(req);self.assertFalse(cache.responses)
    def test_body_error(self):
        req,res=self.fixture();res.body.side_effect=RuntimeError('gone')
        with LoadedImages(MagicMock()) as cache:
            cache._finished(req)
            self.assertEqual(cache.archive([res.url]),('','response_missing_or_invalid'))
            self.assertEqual(cache.errors,1)
    def test_bounded(self):
        req,res=self.fixture()
        with LoadedImages(MagicMock(),max_entries=1) as cache:
            cache._finished(req)
            req2,res2=self.fixture();res2.url='https://cdn.example/b.jpg';cache._finished(req2)
            self.assertEqual(list(cache.responses),[res2.url])
