from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import connection
from django.test import Client
from django.urls import reverse
from PIL import Image

from website.models import Works


class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = set()

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ("src", "href", "poster") and value:
                self.urls.add(value)
            if key == "srcset" and value:
                self.urls.update(item.strip().split()[0] for item in value.split(","))


class Command(BaseCommand):
    help = "Проверить базу, страницы и локальные файлы перед выпуском"

    def handle(self, **options):
        with connection.cursor() as cursor:
            cursor.execute("PRAGMA quick_check")
            if cursor.fetchall() != [("ok",)]:
                raise CommandError("SQLite quick_check failed")
            cursor.execute("PRAGMA foreign_key_check")
            if cursor.fetchone():
                raise CommandError("Broken foreign key")
        client = Client(HTTP_HOST="super-35.ru", HTTP_X_FORWARDED_PROTO="https")
        parser = Assets()
        pages = [reverse("index"), reverse("admin:login")]
        pages.extend(reverse("work", args=[pk]) for pk in Works.objects.values_list("pk", flat=True))
        for url in pages:
            response = client.get(url)
            if response.status_code != 200:
                raise CommandError(f"{url}: HTTP {response.status_code}")
            parser.feed(response.content.decode())
        # Assets only referenced by the authenticated editor are absent from public HTML.
        parser.urls.update(settings.STATIC_URL + name for name in (
            "styles/video-grid.css", "styles/grid-editor.css", "js/grid-editor.js",
        ))
        checked = 0
        for url in parser.urls:
            path = unquote(urlsplit(url).path)
            for prefix, root in ((settings.MEDIA_URL, settings.MEDIA_ROOT),
                                 (settings.STATIC_URL, settings.STATIC_ROOT)):
                if not path.startswith(prefix):
                    continue
                file = (Path(root) / path[len(prefix):]).resolve()
                if not file.is_relative_to(Path(root).resolve()) or not file.is_file():
                    raise CommandError(f"Missing asset: {path}")
                if file.suffix == ".webp":
                    with Image.open(file) as image:
                        image.verify()
                checked += 1
        self.stdout.write(f"OK: {len(pages)} pages, {checked} assets")
