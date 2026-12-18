"""Bring your Firebase edits  ->  artworks.json.     Run (from the backend folder):  python sync_from_firestore.py

Use it after you changed price, stock, title, type or hidden in the Firebase console, so that
backend/data/artworks.json says the same as the live website.

  python sync_from_firestore.py            update those 5 fields of the cards already in the file
  python sync_from_firestore.py --all      also copy description, short, details, photos ... from Firestore
  python sync_from_firestore.py --dry-run  only show what would change
  python sync_from_firestore.py --add-new  also add cards that exist only in Firestore

A copy of the old file is saved first as artworks.json.bak.
Note: "stock" in Firestore is the LIVE stock (it already went down for every paid order).
"""
import json
import shutil
import sys
from pathlib import Path

import db

SHOP_FIELDS = ("price", "stock", "title", "type", "hidden")
ALL_FIELDS = SHOP_FIELDS + ("category", "group", "medium", "short", "highlights", "description", "details", "accent", "ratio", "images", "order")

path = Path(__file__).parent / "data" / "artworks.json"
items = json.loads(path.read_text(encoding="utf-8"))
live = {d.id: d.to_dict() for d in db._firestore().collection("artworks").stream()}
fields = ALL_FIELDS if "--all" in sys.argv else SHOP_FIELDS
dry = "--dry-run" in sys.argv

changed = 0
for item in items:
    doc = live.get(item["id"])
    if doc is None:
        print(f"not in Firestore: {item['id']} (run seed_firestore.py to upload it)")
        continue
    for field in fields:
        if field in doc and item.get(field) != doc[field]:
            print(f"{item['id']}: {field}: {item.get(field)!r} -> {doc[field]!r}")
            item[field] = doc[field]
            changed += 1

new_only = [i for i in live if i not in {a["id"] for a in items}]
if new_only and "--add-new" in sys.argv:
    for art_id in new_only:
        items.append({"id": art_id, **live[art_id]})
        print(f"added from Firestore: {art_id}")
        changed += 1
elif new_only:
    print("Only in Firestore (use --add-new to copy them):", ", ".join(sorted(new_only)))

if dry:
    print(f"\n{changed} change(s). Dry run: nothing was written.")
elif changed:
    shutil.copy(path, path.with_suffix(".json.bak"))
    path.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nUpdated {changed} value(s) in artworks.json (old copy: artworks.json.bak).")
else:
    print("artworks.json already matches Firestore.")
