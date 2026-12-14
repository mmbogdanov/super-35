from django.core.management.base import BaseCommand, CommandError
from PIL import Image

from website.models import Highlights, Videos, Works, ShowReels
from website.utils.images import build_variant


class Command(BaseCommand):
    help = "Создать недостающие WebP-копии без изменения оригиналов"

    def handle(self, **options):
        created = failed = 0
        for model, fields, widths in (
            (Works, ("background", "foreground"), (800, 1920)),
            (Highlights, ("photo",), (640,)),
            (Videos, ("preview",), (800,)),
            (ShowReels, ("preview",), (1920,)),
        ):
            for obj in model.objects.iterator():
                for attr in fields:
                    field = getattr(obj, attr)
                    if not field:
                        continue
                    try:
                        for width in widths:
                            created += build_variant(field, width)
                    except (OSError, ValueError, Image.DecompressionBombError) as error:
                        self.stderr.write(f"{field.name}: {error}")
                        failed += 1
        self.stdout.write(f"Создано файлов: {created}")
        if failed:
            raise CommandError(f"Ошибок: {failed}")
