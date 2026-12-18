#!/usr/bin/env python3
"""Scan frontend/public/art_images and (re)build backend/data/artworks.json for the shop.

Run from the project folder, any time you add or change photos:

    python tools/scan_art.py

TWO PHOTO FOLDERS, SAME STRUCTURE
  frontend/public/art_images/desktop/...   big screens (laptops, tablets, TVs)
  frontend/public/art_images/mobile/...    phones (screens up to 700px wide)

Put the SAME file name in both. Inside each:

  <category>/                       -> a main section (Miniatures, Mandala Art, Resin, Sketches ...)
  <category>/some_image.webp        -> a single piece on its own card
  <category>/<folder>/*.webp        -> ONE card; every photo in the folder becomes its slideshow
  <category>/<group>/<folder>/*.webp -> same, and <group> becomes a filter chip (e.g. "Table Stands")

In artworks.json every photo is written out in full, so you can edit it by hand:

  "images": [
    { "desktop": "/art_images/desktop/resin/chess/chess1.webp",
      "mobile":  "/art_images/mobile/resin/chess/chess1.webp" }
  ]

The first photo is the cover. Reorder the blocks to reorder the slideshow.

What the scanner does to cards that already exist:
  * keeps EVERYTHING you edited (title, price, stock, description, details, photo order ...)
  * adds photos you newly dropped into the folders (at the end of that card's list)
  * drops photos whose file no longer exists
  To remove a photo from a card, delete the file from both folders and run the scanner again.
New cards start with price = null ("Price on request" + Enquire button) until you set a price.
"""
import json
import re
import struct
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
IMG_ROOT = ROOT / "frontend" / "public" / "art_images"
DESKTOP = IMG_ROOT / "desktop"
MOBILE = IMG_ROOT / "mobile"
URL_BASE = "/art_images"
OUTPUTS = [ROOT / "backend" / "data" / "artworks.json"]  # the ONE catalog file
EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif"}

# folder name -> how it is shown on the site
CATEGORY_NAMES = {
    "miniatures": "Miniatures",
    "dot_mandala_art": "Mandala Art",
    "mandala_art": "Mandala Art",
    "resin": "Resin",
    "sketches": "Sketches",
}
CATEGORY_ORDER = ["Miniatures", "Mandala Art", "Resin", "Sketches"]
MEDIUM = {"Miniatures": "Miniature", "Mandala Art": "Dot mandala", "Resin": "Resin art", "Sketches": "Sketch"}
SHORT = {
    "Miniatures": "A tiny handmade piece, full of small details.",
    "Mandala Art": "A hand-painted dot mandala, made one dot at a time.",
    "Resin": "Handcrafted resin art, poured and finished by hand.",
    "Sketches": "An original hand-drawn sketch.",
}
DESCRIPTION = {
    "Miniatures": "A handmade miniature, crafted with tiny details and lots of patience.",
    "Mandala Art": "A hand-painted dot mandala, made one dot at a time.",
    "Resin": "Handcrafted resin art, poured and finished by hand.",
    "Sketches": "An original hand-drawn sketch.",
}
ACCENTS = ["#F8C8DC", "#BFE8DA", "#CDBEF5", "#BFDDF7", "#FFE6A8", "#FFD3C2"]
# The blank details every new card starts with. Fill in what applies, leave the rest "" (empty ones are hidden on the site).
DETAILS = {"Made with": "", "Size": "", "Includes": ""}


# ---------- small helpers ----------
def natural_key(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def titleize(name):
    words = re.sub(r"[_\-\s]+", " ", name).strip().split()
    return " ".join("&" if w.lower() == "n" else w.capitalize() for w in words)


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def norm(text):
    t = re.sub(r"[^a-z0-9]", "", text.lower())
    return t[:-1] if t.endswith("s") else t


def images_in(d):
    return sorted((p for p in d.iterdir() if p.is_file() and p.suffix.lower() in EXTS), key=lambda p: natural_key(p.name))


def subdirs(d):
    return sorted((p for p in d.iterdir() if p.is_dir() and not p.name.startswith(".")), key=lambda p: natural_key(p.name))


def url_of(path):
    parts = path.relative_to(IMG_ROOT).parts
    return URL_BASE + "/" + "/".join(quote(p) for p in parts)


def mobile_twin(desktop_file):
    """The phone copy of a desktop photo: same folder, same name (any capital letters / extension)."""
    rel = desktop_file.relative_to(DESKTOP)
    folder = MOBILE / rel.parent
    if not folder.is_dir():
        return None
    for p in folder.iterdir():
        if p.is_file() and p.stem.casefold() == desktop_file.stem.casefold() and p.suffix.lower() in EXTS:
            return p
    return None


def put_cover_first(files, *names):
    """A photo named like its folder (food/foods.webp, table_stands.webp ...) becomes the cover."""
    targets = {norm(n) for n in names if n}
    for i, f in enumerate(files):
        if norm(f.stem) in targets:
            return [f] + files[:i] + files[i + 1:]
    return files


def stem_of(entry):
    """Works for the new {desktop, mobile} blocks and for old plain strings."""
    path = entry.get("desktop") or entry.get("mobile") or "" if isinstance(entry, dict) else str(entry)
    return Path(path.split("?")[0]).stem.casefold()


# ---------- image size (no extra libraries needed) ----------
def _exif_orientation(tiff):
    if len(tiff) < 8:
        return 1
    e = "<" if tiff[:2] == b"II" else ">"
    ifd = struct.unpack(e + "I", tiff[4:8])[0]
    if ifd + 2 > len(tiff):
        return 1
    for k in range(struct.unpack(e + "H", tiff[ifd:ifd + 2])[0]):
        at = ifd + 2 + k * 12
        if at + 12 > len(tiff):
            break
        if struct.unpack(e + "H", tiff[at:at + 2])[0] == 0x0112:
            return struct.unpack(e + "H", tiff[at + 8:at + 10])[0]
    return 1


def image_ratio(path):
    """width / height as the browser will show it, or 1.0 if it can't be read."""
    try:
        with open(path, "rb") as f:
            data = f.read(1 << 20)
        w = h = None
        orient = 1
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            w, h = struct.unpack(">II", data[16:24])
        elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            kind = data[12:16]
            if kind == b"VP8X":
                w = 1 + int.from_bytes(data[24:27], "little")
                h = 1 + int.from_bytes(data[27:30], "little")
            elif kind == b"VP8 ":
                w, h = struct.unpack("<HH", data[26:30])
                w, h = w & 0x3FFF, h & 0x3FFF
            elif kind == b"VP8L":
                bits = int.from_bytes(data[21:25], "little")
                w, h = (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
        elif data[:2] == b"\xff\xd8":
            i = 2
            while i + 4 <= len(data):
                if data[i] != 0xFF:
                    i += 1
                    continue
                m = data[i + 1]
                if m == 0xFF or m == 0x01 or 0xD0 <= m <= 0xD8:
                    i += 1 if m == 0xFF else 2
                    continue
                if m == 0xD9:
                    break
                n = struct.unpack(">H", data[i + 2:i + 4])[0]
                seg = data[i + 4:i + 2 + n]
                if m == 0xE1 and seg[:6] == b"Exif\x00\x00":
                    orient = _exif_orientation(seg[6:])
                if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    h, w = struct.unpack(">HH", seg[1:5])
                    break
                i += 2 + n
        if not w or not h:
            return 1.0
        if orient in (5, 6, 7, 8):
            w, h = h, w
        return round(min(max(w / h, 0.72), 1.4), 3)  # keep the grid tidy
    except Exception:
        return 1.0


# ---------- build the list of cards ----------
def cards_for_category(cat_dir):
    cards = []
    for img in images_in(cat_dir):  # loose images: one card each
        cards.append({"key": img.relative_to(DESKTOP).with_suffix("").as_posix(), "title": titleize(img.stem), "group": "", "files": [img]})

    def walk(d, group):
        files = images_in(d)
        if files:
            cards.append({
                "key": d.relative_to(DESKTOP).as_posix(),
                "title": titleize(d.name),
                "group": group,
                "files": put_cover_first(files, d.name, group),
            })
        for sub in subdirs(d):
            walk(sub, group)

    for sub in subdirs(cat_dir):
        walk(sub, titleize(sub.name))
    return cards


def image_block(f, warnings):
    twin = mobile_twin(f)
    if twin is None:
        warnings.append(f"no phone copy for {f.relative_to(DESKTOP).as_posix()} (the desktop photo is used on phones too)")
        twin = f
    return {"desktop": url_of(f), "mobile": url_of(twin)}


def build_images(card, base, warnings):
    """Her list stays as she left it; new files are added at the end; missing files are dropped."""
    by_stem = {f.stem.casefold(): f for f in card["files"]}
    chosen, used = [], set()
    for entry in base.get("images", []):
        f = by_stem.get(stem_of(entry))
        if f and f.stem.casefold() not in used:
            used.add(f.stem.casefold())
            # keep her own block if it is already in the new format, so hand-edits survive
            chosen.append(entry if isinstance(entry, dict) and entry.get("desktop") and entry.get("mobile") else image_block(f, warnings))
    for f in card["files"]:
        if f.stem.casefold() not in used:
            used.add(f.stem.casefold())
            chosen.append(image_block(f, warnings))
    return chosen


def cover_file(card, images):
    """The desktop file of the first photo in the (possibly re-ordered) list."""
    first = stem_of(images[0]) if images else ""
    return next((f for f in card["files"] if f.stem.casefold() == first), card["files"][0])


def main():
    if not DESKTOP.exists():
        sys.exit(f"Folder not found: {DESKTOP}\nPut your big-screen photos in art_images/desktop and phone photos in art_images/mobile.")
    if not MOBILE.exists():
        print(f"Note: {MOBILE} does not exist yet, so phones will use the desktop photos.\n")

    existing = {}
    for p in OUTPUTS:
        if p.exists():
            try:
                existing = {a["id"]: a for a in json.loads(p.read_text(encoding="utf-8"))}
                break
            except Exception as exc:
                sys.exit(f"{p} could not be read ({exc}).\nFix the JSON first (a missing comma is the usual cause: paste it into jsonlint.com).")

    folders = subdirs(DESKTOP)

    def cat_rank(d):
        name = CATEGORY_NAMES.get(d.name.lower(), titleize(d.name))
        return (CATEGORY_ORDER.index(name) if name in CATEGORY_ORDER else 99, name)

    folders.sort(key=cat_rank)

    result, seen_ids, n, warnings, fresh = [], set(), 0, [], []
    for cat_dir in folders:
        cat = CATEGORY_NAMES.get(cat_dir.name.lower(), titleize(cat_dir.name))
        for card in cards_for_category(cat_dir):
            cid = slug(card["key"])
            seen_ids.add(cid)
            base = existing.get(cid, {})
            if not base:
                fresh.append(card["title"])
            newest = max(f.stat().st_mtime for f in card["files"])
            images = build_images(card, base, warnings)
            item = {  # the things you edit most come first
                "id": cid,
                "title": base.get("title", card["title"]),
                "price": base.get("price"),
                "stock": base.get("stock", 1),
                "type": base.get("type", "Original"),
                "hidden": base.get("hidden", False),
                "category": cat,
                "group": card["group"],
                "medium": base.get("medium", MEDIUM.get(cat, "Handmade")),
                "short": base.get("short", SHORT.get(cat, "Handmade with care.")),
                "highlights": base.get("highlights", []),
                "description": base.get("description", DESCRIPTION.get(cat, "Handmade with care.")),
                "details": base.get("details", dict(DETAILS)),
                "accent": base.get("accent", ACCENTS[n % len(ACCENTS)]),
                "ratio": image_ratio(cover_file(card, images)),  # worked out from the cover photo
                "images": images,
                "added": base.get("added", datetime.fromtimestamp(newest, timezone.utc).isoformat()),
                "order": n,
            }
            for k, v in base.items():  # keep any extra fields you added yourself ("image" is old and not needed any more)
                if k != "image":
                    item.setdefault(k, v)
            result.append(item)
            n += 1

    gone = [i for i in existing if i not in seen_ids]
    text = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    for out in OUTPUTS:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")

    print(f"Found {len(result)} cards:")
    for cat in dict.fromkeys(a["category"] for a in result):
        mine = [a for a in result if a["category"] == cat]
        print(f"  {cat}: {len(mine)} cards, {sum(len(a['images']) for a in mine)} photos")
    if fresh:
        print("\nNew cards:", ", ".join(fresh))
    missing = [a["title"] for a in result if not a["price"]]
    if missing:
        print(f"\n{len(missing)} cards have no price yet (shown as 'Price on request'). Set \"price\" in backend/data/artworks.json.")
    if warnings:
        print("\nHeads up:")
        for w in warnings:
            print("  -", w)
    if gone:
        print("\nNo longer found (removed from the list):", ", ".join(gone))


if __name__ == "__main__":
    main()
