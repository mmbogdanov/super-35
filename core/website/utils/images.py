from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from django.conf import settings
from PIL import Image, ImageOps


def variant_name(field, width):
    stat = Path(field.path).stat()
    key = f"{field.name}:{stat.st_mtime_ns}:{stat.st_size}:{width}"
    return f"webp/{sha256(key.encode()).hexdigest()}.webp"


def build_variant(field, width):
    target = Path(field.storage.path(variant_name(field, width)))
    if target.exists():
        return False
    target.parent.mkdir(exist_ok=True, parents=True)
    with Image.open(field.path) as source:
        image = ImageOps.exif_transpose(source)
        image.thumbnail((width, width * 2), Image.Resampling.LANCZOS)
        with NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
            path = Path(tmp.name)
        try:
            image.save(path, format="WEBP", quality=86)
            if settings.FILE_UPLOAD_PERMISSIONS is not None:
                path.chmod(settings.FILE_UPLOAD_PERMISSIONS)
            path.replace(target)
        finally:
            path.unlink(missing_ok=True)
    return True
