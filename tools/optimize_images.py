#!/usr/bin/env python3
"""Makes small, fast copies of your art photos for the website.

Phone photos are huge (3 to 4 MB each). Visitors only ever see them about 400 to 800 pixels
wide, so this script saves three smaller WebP copies of every picture:

    480 px wide   cards on phones, thumbnails, the cart
    960 px wide   cards on big screens, the front-page slider
    1600 px wide  the full-screen product view

Run it from the project folder, any time you add or change a photo:

    pip install pillow
    python tools/optimize_images.py

It reads   frontend/public/art_images/...   (your originals, which it never touches)
and writes frontend/public/art_opt/...      (the small copies, same folder layout).

Commit the art_opt folder along with everything else. The website picks the right size by
itself. A photo with no small copy yet still shows, just slowly, using the original.
"""
import sys
from pathlib import Path

try:
    from PIL import Image, ImageOps
except ImportError:
    sys.exit("This needs Pillow. Install it with:  pip install pillow")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "frontend" / "public" / "art_images"
OUT = ROOT / "frontend" / "public" / "art_opt"
WIDTHS = (480, 960, 1600)   # keep in step with WIDTHS in frontend/src/format.js
QUALITY = 80                # 80 looks the same as the original to the eye, at a fraction of the size
EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def kb(n):
    return f"{n / 1024:,.0f} KB"


def main():
    if not SRC.is_dir():
        sys.exit(f"Can't find {SRC}")

    wanted, made, skipped, before, after = set(), 0, 0, 0, 0
    for src in sorted(p for p in SRC.rglob("*") if p.suffix.lower() in EXTS):
        rel = src.relative_to(SRC).with_suffix("")
        before += src.stat().st_size
        image = None
        for width in WIDTHS:
            dest = OUT / rel.parent / f"{rel.name}-{width}.webp"
            wanted.add(dest)
            if dest.exists() and dest.stat().st_mtime >= src.stat().st_mtime:
                skipped += 1
                continue
            if image is None:
                image = ImageOps.exif_transpose(Image.open(src))  # phone photos are often stored sideways
                image = image.convert("RGBA" if image.mode in ("RGBA", "LA", "P") else "RGB")
            new_w = min(width, image.width)                         # never blow a small photo up
            new_h = round(image.height * new_w / image.width)
            dest.parent.mkdir(parents=True, exist_ok=True)
            image.resize((new_w, new_h), Image.LANCZOS).save(dest, "WEBP", quality=QUALITY, method=6)
            made += 1
        after += sum((OUT / rel.parent / f"{rel.name}-{w}.webp").stat().st_size for w in (WIDTHS[1],))

    # tidy up copies whose original photo has been deleted or renamed
    removed = 0
    if OUT.is_dir():
        for old in OUT.rglob("*.webp"):
            if old not in wanted:
                old.unlink()
                removed += 1

    print(f"Made {made} new copies, {skipped} were already up to date, {removed} old ones removed.")
    print(f"Originals: {kb(before)} in total.   The 960 px copies a phone or laptop usually loads: {kb(after)} in total.")


if __name__ == "__main__":
    main()
