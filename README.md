# Art Shop: React + FastAPI + Firestore

```
art-portfolio/
├── backend/
│   ├── data/artworks.json        <-- THE ONE FILE: names, prices, descriptions, photos
│   ├── main.py  db.py  payments.py  notify.py ...
│   ├── seed_firestore.py         <-- artworks.json  -> Firestore
│   └── sync_from_firestore.py    <-- Firestore      -> artworks.json
├── frontend/
│   ├── public/art_images/
│   │   ├── desktop/              <-- photos for laptops / tablets / big screens
│   │   └── mobile/               <-- the SAME photos, lighter, for phones
│   └── src/                      (the website; you rarely touch this)
└── tools/scan_art.py             <-- reads the photo folders, fills in artworks.json
```

## 1. Run it

```bash
# terminal 1: backend
cd backend
python -m venv venv
venv\Scripts\activate            # Windows   (macOS/Linux: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env           # macOS/Linux: cp .env.example .env
uvicorn main:app --reload --port 8000

# terminal 2: frontend
cd frontend
npm install
npm run dev                      # http://localhost:5173



python seed_firestore.py
```

Check the backend directly: http://localhost:8000/api/artworks

## 2. Photos: one folder for desktop, one for mobile

Put every photo in BOTH folders, with the SAME folder structure and the SAME file name:

```
art_images/desktop/miniatures/food/dosa.webp
art_images/mobile/miniatures/food/dosa.webp
```

Phones (screens up to 700 px wide) load the `mobile` file. Everything bigger loads the `desktop` file.
If one of the two files is missing, the site quietly uses the other one.

| What you create (inside `desktop/` and `mobile/`) | What appears on the site |
|---|---|
| `<category>/` | a main section (Miniatures, Mandala Art, Resin ...) |
| `<category>/photo.webp` | one card for that single piece |
| `<category>/<folder>/*.webp` | ONE card; every photo in the folder is its slideshow |
| `<category>/<group>/<folder>/*.webp` | same, and `<group>` becomes a filter chip (e.g. Table Stands) |

Then, from the project folder:

```bash
python tools/scan_art.py
```

It adds the new cards to `backend/data/artworks.json` and keeps everything you already edited.
(To remove a photo: delete the file from both folders and run the scanner again.)

## 3. THE ONE FILE: `backend/data/artworks.json`

Every card is one block. Each photo is written out in full, so it is easy to read and edit:

```json
{
  "id": "resin-chess",
  "title": "Chess",
  "price": 2500,
  "stock": 1,
  "type": "Original",
  "hidden": false,
  "category": "Resin",
  "group": "Chess",
  "medium": "Resin art",
  "short": "A glossy resin chess set with clear and black pieces.",
  "highlights": ["First bullet under \"About this item\"", "Second bullet", "Third bullet"],
  "description": "One short paragraph (used when there are no highlights).",
  "details": {
    "Made with": "Cast resin, finished by hand",
    "Size": ""
  },
  "images": [
    { "desktop": "/art_images/desktop/resin/chess/chess1.webp",
      "mobile":  "/art_images/mobile/resin/chess/chess1.webp" }
  ]
}
```

| Field | Meaning |
|---|---|
| `title` | name shown on the card |
| `price` | whole rupees, e.g. `2500`. `null` = "Price on request" with an Enquire button |
| `stock` | how many you have. `0` shows "Sold". Customers never see the number; they only see "Handmade" |
| `type` | `"Original"`, `"Print"` or `"Made to order"` |
| `hidden` | `true` hides the card without deleting it |
| `short` | the one-line text on the card |
| `highlights` | the bullet points under "About this item" when a piece is opened (3 to 5 short lines work best) |
| `description` | a short paragraph, shown only if a card has no `highlights` |
| `details` | extra facts ("Made with", "Size" ...). Not shown on the website at the moment; put anything customers should know in `highlights` |
| `images` | the photos. The first is the cover. Reorder the blocks to reorder the slideshow |

Tip: if the site stops loading after an edit, paste the file into https://jsonlint.com. A missing comma is the usual cause.

## 4. Firestore (live site): how JSON and Firebase work together

On the live site the backend reads Firestore, not the JSON file. So there are two directions:

**JSON -> Firestore** (`cd backend`, then `python seed_firestore.py`)
- New cards are added.
- Existing cards get their *content* refreshed: photos, short, description, details, category, group, medium, order.
- Price, stock, title, type and hidden are NOT touched (the Firebase console is the boss of those).
- `--shop` also pushes price / stock / title / type / hidden from the file. `--force` replaces every card completely. `--dry-run` only shows what would change.

**Firestore -> JSON** (`python sync_from_firestore.py`)
- After you change a price or stock in the Firebase console, run this so `artworks.json` says the same as the live shop.
- Changes price, stock, title, type and hidden. `--all` copies descriptions and photos too. `--dry-run` only shows. An `artworks.json.bak` copy is saved first.

**Seeing a Firebase edit instantly.** The site shows console edits within about a minute (the list is cached for `CACHE_SECONDS`). To see it right away:
`POST /api/admin/refresh` with header `X-Admin-Token` (easiest at http://localhost:8000/docs, or your live API address + `/docs`).

Photos are not stored in Firestore. They live in `frontend/public/art_images` and upload with the website.

Other first-time steps (project, default database, service-account key, rules, `USE_FIRESTORE=true`) are unchanged: see the older notes below or your Firebase console.
- Key file: `backend/serviceAccountKey.json` (never share or upload it). On Vercel use `FIREBASE_CREDENTIALS_JSON`.
- Rules: paste `backend/firestore.rules` (blocks all direct browser access).

## 5. Reviews

The "Kind words" section shows approved reviews with an average rating, and visitors can write one (stars, name, which piece, text).

- By default (`REVIEWS_AUTO_APPROVE=false` in `backend/.env`) a new review waits for you. You get an email, then in the Firebase console open **reviews** > the new one > set `approved` to `true`. It appears within a minute.
- Set `REVIEWS_AUTO_APPROVE=true` to publish instantly.
- To hide or delete a review later: set `approved` to `false`, or delete the document. (The API also has `GET /api/admin/reviews` and `POST /api/admin/reviews/{id}` with `{"action": "approve" | "hide" | "delete"}`.)
- Basic spam protection is built in: a hidden trap field, no web links, and 3 reviews per hour per visitor.
- Only real reviews appear. There are no sample reviews, so the section starts empty with a "Write a review" button.

## 6. Best sellers

The "Best sellers" row is the second thing on the page, right under the top banner. Pieces are ranked by what people do: a sale counts 10 points, add-to-cart 3, a view 1 (sold-out pieces go last). The top ones show a "Most loved" / "Popular" tag. Until visitors have looked at anything, the newest pieces come first. See the numbers at `GET /api/admin/stats` or `/admin.html`.

## 7. Payments (Razorpay)

Starts in demo mode (no real money). For real payments put your keys in `backend/.env`:
```
PAYMENT_MODE=razorpay
RAZORPAY_KEY_ID=rzp_test_xxxxx
RAZORPAY_KEY_SECRET=xxxxx
```
Test with test keys first, then switch to live keys after Razorpay KYC. Orders appear at `GET /api/admin/orders` (header `X-Admin-Token`). Status `needs_attention` = someone paid for a piece that sold a moment earlier: refund it from the Razorpay dashboard.

## 8. Before you go live
- HTTPS everywhere, live Razorpay keys, `PAYMENT_MODE=razorpay`, a long random `ADMIN_TOKEN`.
- **File names are case-sensitive on most web hosts.** `Scooties.webp` and `scooties.webp` are different files online. The scanner copies the exact names, so keep them as they are.
- Set a real `price` on each card you want to sell (`null` = enquire only).
- Check the `details` of every card ("Made with", "Size" ...) so customers get correct information.
- Replace the shipping/returns text in `frontend/src/config.js`.
