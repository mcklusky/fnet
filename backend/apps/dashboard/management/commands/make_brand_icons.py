"""Build every app icon from the official FNET logo, keeping its proportions.

    python manage.py make_brand_icons                    # from tools/brand/fnet-logo-1280.png
    python manage.py make_brand_icons --source big.png

The master is the vector redraw (tools/brand/fnet-logo.svg) rendered at 1160x1280 on transparent.
The logo is placed, never redrawn here: it is only scaled (Lanczos) and centred on a plain background.
"""
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from PIL import Image, ImageFilter

BG = (255, 255, 255)  # the logo itself sits on white, so a white tile has no visible seam


class Command(BaseCommand):
    help = "Generate PWA, Apple and favicon icons from the official logo"

    def add_arguments(self, parser):
        parser.add_argument("--source", default=str(Path(settings.BASE_DIR) / "tools/brand/fnet-logo-1280.png"))

    def handle(self, *args, source, **opts):
        out = Path(settings.BASE_DIR) / "static/img"
        logo = Image.open(source).convert("RGBA")
        if max(logo.size) < 512:
            self.stdout.write(self.style.WARNING(
                f"The logo is only {logo.size[0]}x{logo.size[1]}px; large icons will look soft. "
                "Rerun with --source pointing at a 1024px or larger original."))

        def tile(size: int, share: float) -> Image.Image:
            """Logo fitted into `share` of a square tile, proportions kept."""
            box = int(size * share)
            scale = box / max(logo.size)
            mark = logo.resize((max(1, round(logo.width * scale)), max(1, round(logo.height * scale))), Image.LANCZOS)
            if scale > 1.5:  # light unsharp after a big upscale so edges do not look smeared
                mark = mark.filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))
            canvas = Image.new("RGBA", (size, size), BG + (255,))
            canvas.alpha_composite(mark, ((size - mark.width) // 2, (size - mark.height) // 2))
            return canvas.convert("RGB")

        made = {
            "icon-192.png": tile(192, .78), "icon-512.png": tile(512, .78),
            # maskable: launchers crop to a circle or squircle, so the mark stays inside the 80% safe zone
            "icon-maskable-192.png": tile(192, .58), "icon-maskable-512.png": tile(512, .58),
            "apple-touch-icon.png": tile(180, .74), "favicon-32.png": tile(32, .94),
            "logo-256.png": None,
        }
        big = logo.resize((round(256 * logo.width / max(logo.size)), round(256 * logo.height / max(logo.size))), Image.LANCZOS)
        made["logo-256.png"] = big.filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))
        for name, im in made.items():
            im.save(out / name, optimize=True)
        tile(48, .94).save(out / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
        self.stdout.write(self.style.SUCCESS(f"Wrote {len(made) + 1} icons to {out}"))
