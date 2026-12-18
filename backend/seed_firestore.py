"""Send artworks.json  ->  Firestore.        Run (from the backend folder):  python seed_firestore.py

Every card has two kinds of fields:

  SHOP fields     price, stock, title, type, hidden
                  After the first upload, the FIREBASE CONSOLE is the boss of these
                  (stock goes down by itself when someone pays).
  CONTENT fields  photos, short, description, details, category, group, medium, accent, ratio, order
                  The JSON FILE is the boss of these. Edit them in artworks.json, run this script, done.

What it does (safe to run again and again):
  * NEW cards are added in full.
  * EXISTING cards get their CONTENT fields refreshed. Shop fields are left alone.

Options:
  --shop     ALSO push price, stock, title, type and hidden from the file (use after you edited them in the file).
             Careful: "stock" in the file overwrites the live stock.
  --force    replace every card completely from the file (everything resets to what the file says).
  --dry-run  only show what would change.

To go the other way (Firebase console edits -> artworks.json) run:  python sync_from_firestore.py
"""
import json
import sys
from pathlib import Path

import db

SHOP_FIELDS = ("price", "stock", "title", "type", "hidden")
CONTENT_FIELDS = ("category", "group", "medium", "short", "highlights", "description", "details", "accent", "ratio", "images", "added", "order")

items = json.loads((Path(__file__).parent / "data" / "artworks.json").read_text(encoding="utf-8"))
coll = db._firestore().collection("artworks")
existing = {d.id: d.to_dict() for d in coll.stream()}
force, with_shop, dry = "--force" in sys.argv, "--shop" in sys.argv, "--dry-run" in sys.argv

from firebase_admin import firestore  # noqa: E402  (available once db has started Firebase)

added = refreshed = unchanged = 0
for item in items:
    data = {k: v for k, v in item.items() if k != "id"}
    ref = coll.document(item["id"])
    if item["id"] not in existing or force:
        print(("[dry] " if dry else "") + f"add      {item['id']}")
        if not dry:
            ref.set(data)
        added += 1
        continue
    fields = CONTENT_FIELDS + (SHOP_FIELDS if with_shop else ())
    update = {k: data[k] for k in fields if k in data and existing[item["id"]].get(k) != data[k]}
    if "image" in existing[item["id"]]:          # the old single-photo field is not used any more
        update["image"] = firestore.DELETE_FIELD
    if update:
        print(("[dry] " if dry else "") + f"update   {item['id']}: {', '.join(update)}")
        if not dry:
            ref.update(update)
        refreshed += 1
    else:
        unchanged += 1

gone = set(existing) - {i["id"] for i in items}
print(f"\nAdded {added}, updated {refreshed}, already up to date {unchanged}." + (" (dry run: nothing was written)" if dry else ""))
if gone:
    print("In Firestore but no longer in the file (left alone; set hidden=true to remove from the shop):", ", ".join(sorted(gone)))
if not dry:
    print("The website shows the change within about a minute (or right away after POST /api/admin/refresh).")
