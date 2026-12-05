import io

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageOps, UnidentifiedImageError

from .models import StaffPhoto, User

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 40_000_000  # refuse decompression bombs before decoding
PHOTO_SIZE = 320
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "GIF", "MPO"}  # MPO: some phone cameras


def set_photo(user: User, upload) -> None:
    """Check an uploaded image, square-crop it to 320px, strip metadata and store it as JPEG."""
    if upload.size > MAX_UPLOAD_BYTES:
        raise ValidationError("That photo is too large. Use one under 5 MB.")
    try:
        img = Image.open(upload)
        if img.format not in ALLOWED_FORMATS:
            raise ValidationError("Use a JPG, PNG or WEBP photo.")
        if img.width * img.height > MAX_PIXELS:
            raise ValidationError("That photo is too large. Use a smaller one.")
        img.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValidationError("That file is not a photo we can read. Use a JPG, PNG or WEBP photo.")
    img = ImageOps.exif_transpose(img).convert("RGB")  # phone photos stand upright; EXIF (incl. GPS) is dropped
    img = ImageOps.fit(img, (PHOTO_SIZE, PHOTO_SIZE), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, "JPEG", quality=85, optimize=True)
    with transaction.atomic():
        StaffPhoto.objects.update_or_create(user=user, defaults={"image": out.getvalue()})
        user.photo_updated = timezone.now()
        user.save(update_fields=["photo_updated"])


def remove_photo(user: User) -> None:
    with transaction.atomic():
        StaffPhoto.objects.filter(user=user).delete()
        user.photo_updated = None
        user.save(update_fields=["photo_updated"])
