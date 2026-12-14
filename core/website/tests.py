from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from PIL import Image

from .models import Config, Highlights, ShowReels, Videos, Works
from .templatetags.portfolio import optimized
from .utils.images import build_variant
from .utils.video import get_embed_url


class PortfolioTests(TestCase):
    def make_work(self, name="film", **kwargs):
        return Works.objects.create(name=name, background="b.jpg", foreground="f.png", **kwargs)

    def test_empty_site(self):
        response = self.client.get("/")
        self.assertNotContains(response, "<video")
        self.assertNotContains(response, "<iframe")

    def test_home_order_links_and_query_count(self):
        self.make_work("first", order=1)
        pinned = self.make_work("Клип #1", order=3, is_pinned=True)
        self.make_work("second", order=2)
        Config.objects.create(acvite_showreel=ShowReels.objects.create(video="a b.mp4"))
        with self.assertNumQueries(2):
            response = self.client.get("/")
        self.assertContains(response, '/media/a%20b.mp4')
        self.assertNotContains(response, 'poster=')
        self.assertEqual([w.name for w in response.context["works"]], [pinned.name, "first", "second"])
        url = reverse("work", args=[pinned.pk])
        self.assertContains(response, url)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_missing_work(self):
        self.assertEqual(self.client.get("/missing/").status_code, 404)

    def test_render_errors_are_visible(self):
        self.make_work()
        with patch("website.views.render", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            self.client.get("/film/")

    def test_single_video(self):
        self.make_work(url="https://youtu.be/abc-123")
        with self.assertNumQueries(2):
            response = self.client.get("/film/")
        self.assertContains(response, "https://www.youtube.com/embed/abc-123")
        self.assertNotContains(response, "swiper")

    def test_gallery_and_multiple_videos(self):
        work = self.make_work(more_videos=True)
        Highlights.objects.create(work=work, photo="still 1.jpg")
        for i in range(5):
            Videos.objects.create(work=work, url=f"https://vimeo.com/{i}", preview="cover.png")
        with self.assertNumQueries(3):
            response = self.client.get("/film/")
        self.assertContains(response, 'data-src="https://player.vimeo.com/video/', count=5)
        self.assertContains(response, 'href="/media/still%201.jpg"')
        self.assertContains(response, 'swiper-wrapper')

    def test_admin(self):
        user = get_user_model().objects.create_superuser("testadmin")
        self.client.force_login(user)
        self.make_work()
        self.assertContains(self.client.get("/admin/website/works/"), "film")
        self.assertNotContains(self.client.get("/admin/website/works/film/change/"), 'name="name"')
        Config.objects.create(acvite_showreel=ShowReels.objects.create(video="a.mp4"))
        self.assertEqual(self.client.get("/admin/website/config/add/").status_code, 403)

    def test_validation(self):
        for obj in [Works(name="admin"), Works(name="a/b"), ShowReels(), Videos(url="invalid")]:
            with self.assertRaises(ValidationError):
                obj.clean()

    def test_images(self):
        with TemporaryDirectory() as folder, self.settings(MEDIA_ROOT=folder):
            field = self.make_work().background
            self.assertEqual(optimized(field, 64), field.url)
            Image.new("RGB", (200, 100)).save(field.path)
            original = Path(field.path).read_bytes()
            self.assertTrue(build_variant(field, 64))
            self.assertFalse(build_variant(field, 64))
            with Image.open(Path(folder) / optimized(field, 64)[len("/media/"):]) as image:
                self.assertEqual(image.size, (64, 32))
            self.assertEqual(Path(field.path).read_bytes(), original)


class VideoTests(SimpleTestCase):
    def test_embed_urls(self):
        for url in ["https://youtube.com/watch?v=abc", "https://youtube.com/shorts/abc"]:
            self.assertEqual(get_embed_url(url), "https://www.youtube.com/embed/abc")
        vk = "https://vkvideo.ru/video_ext.php?oid=-1&id=2&hash=test"
        self.assertEqual(get_embed_url(vk), vk)
        self.assertEqual(get_embed_url("https://vimeo.com/42/private", showreel=True),
                         "https://player.vimeo.com/video/42?h=private&autoplay=1&muted=1&loop=1")
        for value in ["javascript:void(0)", "/relative", None, "https://["]:
            self.assertEqual(get_embed_url(value), "")
