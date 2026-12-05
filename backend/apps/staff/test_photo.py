import io

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from .models import StaffPhoto, User
from .services import set_photo


def image_file(fmt="PNG", size=(800, 600), name="me.png"):
    buf = io.BytesIO()
    Image.new("RGB", size, (38, 57, 181)).save(buf, fmt)
    return SimpleUploadedFile(name, buf.getvalue(), content_type=f"image/{fmt.lower()}")


class ProfilePhotoTests(TestCase):
    def setUp(self):
        self.ama = User.objects.create_user("ama", password="pw-12345678", first_name="Ama", last_name="Owusu")
        self.kofi = User.objects.create_user("kofi", password="pw-12345678")

    def test_photo_is_square_jpeg_and_versioned(self):
        set_photo(self.ama, image_file())
        self.ama.refresh_from_db()
        img = Image.open(io.BytesIO(bytes(StaffPhoto.objects.get(user=self.ama).image)))
        self.assertEqual((img.format, img.size), ("JPEG", (320, 320)))
        self.assertIn("?v=", self.ama.photo_url)

    def test_rejects_non_images_and_huge_files(self):
        with self.assertRaises(ValidationError):
            set_photo(self.ama, SimpleUploadedFile("x.png", b"<script>alert(1)</script>"))
        big = SimpleUploadedFile("big.jpg", b"0" * (5 * 1024 * 1024 + 1))
        with self.assertRaises(ValidationError):
            set_photo(self.ama, big)
        self.assertFalse(StaffPhoto.objects.exists())

    def test_upload_changes_only_own_photo_and_remove(self):
        self.client.force_login(self.kofi)
        self.client.post(reverse("profile_photo"), {"photo": image_file()})
        self.assertTrue(StaffPhoto.objects.filter(user=self.kofi).exists())
        self.assertFalse(StaffPhoto.objects.filter(user=self.ama).exists())
        self.client.post(reverse("profile_photo"), {"action": "remove"})
        self.kofi.refresh_from_db()
        self.assertIsNone(self.kofi.photo_updated)
        self.assertFalse(StaffPhoto.objects.exists())

    def test_photo_needs_sign_in(self):
        set_photo(self.ama, image_file())
        url = reverse("staff_photo", args=[self.ama.pk])
        self.assertEqual(self.client.get(url).status_code, 302)
        self.client.force_login(self.kofi)
        r = self.client.get(url)
        self.assertEqual((r.status_code, r["Content-Type"]), (200, "image/jpeg"))
        self.assertEqual(self.client.get(reverse("staff_photo", args=[self.kofi.pk])).status_code, 404)

    def test_initials_fallback(self):
        self.assertEqual((self.ama.initials, self.kofi.initials, self.ama.photo_url), ("AO", "KO", ""))
