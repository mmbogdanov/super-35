from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from PIL import Image

from django.forms import inlineformset_factory

from .admin import GridFormSet, optimize_uploads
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


class GridTests(TestCase):
    def setUp(self):
        self.work = Works.objects.create(name="mix", more_videos=True, url="https://vimeo.com/23")

    def formset(self, *items):
        factory = inlineformset_factory(Works, Videos, formset=GridFormSet, fields="__all__")
        data = {"videos-TOTAL_FORMS": len(items), "videos-INITIAL_FORMS": 0}
        for i, overrides in enumerate(items):
            fields = dict(url=f"https://vimeo.com/{i}", orientation="landscape", order=i,
                          visible=True, grid_width=1, grid_height=0)
            fields.update(overrides)
            data.update({f"videos-{i}-{key}": val for key, val in fields.items()})
        return factory(data, instance=self.work)

    def test_overlap(self):
        fs = self.formset(dict(grid_row=1, grid_column=1, orientation="portrait"),
                          dict(grid_row=3, grid_column=1))
        self.assertFalse(fs.is_valid())
        self.assertIn("пересекаются", str(fs.non_form_errors()))

    def test_invalid_bounds(self):
        for item in [dict(grid_row=2), dict(grid_column=2),
                     dict(grid_column=3, grid_row=1, grid_width=2), dict(grid_width=4)]:
            self.assertFalse(self.formset(item).is_valid())

    def test_visibility_and_layout(self):
        fs = self.formset(dict(grid_column=1, grid_row=2, grid_width=2, grid_height=3),
                          dict(grid_column=1, grid_row=2, visible=False), dict(order=-1))
        self.assertTrue(fs.is_valid(), fs.errors)
        fs.save()
        with self.assertNumQueries(3):
            response = self.client.get("/mix/")
        self.assertNotContains(response, "/video/1")
        self.assertContains(response, "--w:2;--h:3;--x:1;--y:2")
        self.assertEqual([v.order for v, url in response.context["videos"]], [-1, 0])
        self.work.videos.update(visible=False)
        self.assertNotContains(self.client.get("/mix/"), "<iframe")

    def test_single_mode(self):
        self.work.more_videos = False
        self.work.save()
        Videos.objects.create(work=self.work, url="https://vimeo.com/34")
        response = self.client.get("/mix/")
        self.assertContains(response, "/video/23")
        self.assertNotContains(response, "/video/34")

    def test_preview_after_commit(self):
        from types import SimpleNamespace
        with TemporaryDirectory() as folder, self.settings(MEDIA_ROOT=folder):
            video = Videos(work=self.work, preview="test.png")
            Image.new("RGB", (20, 10)).save(video.preview.path)
            with self.captureOnCommitCallbacks(execute=True):
                optimize_uploads(SimpleNamespace(instance=video, changed_data=["preview"]))
                self.assertEqual(optimized(video.preview, 800), video.preview.url)
            self.assertTrue(optimized(video.preview, 800).endswith(".webp"))


class VideoTests(SimpleTestCase):
    def test_embed_urls(self):
        for url in ["https://youtube.com/watch?v=abc", "https://youtube.com/shorts/abc"]:
            self.assertEqual(get_embed_url(url), "https://www.youtube.com/embed/abc")
        vk = "https://vkvideo.ru/video_ext.php?oid=-1&id=2&hash=test"
        self.assertEqual(get_embed_url(vk), vk)
        self.assertEqual(get_embed_url("https://vimeo.com/42/private", showreel=True),
                         "https://player.vimeo.com/video/42?h=private&autoplay=1&muted=1&loop=1")
        for value in ["javascript:void(0)", "/relative", None, "https://[", "https://a:bad/video", "https://user@domain.test/"]:
            self.assertEqual(get_embed_url(value), "")
