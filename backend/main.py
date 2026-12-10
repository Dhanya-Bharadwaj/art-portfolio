# import os
# import secrets
# import uuid

# from fastapi import FastAPI, Header, HTTPException
# from fastapi.middleware.cors import CORSMiddleware
# from pydantic import BaseModel, Field

# import db
# import payments

# SHIPPING_FEE = int(os.getenv("SHIPPING_FEE", "150"))
# FREE_SHIPPING_OVER = int(os.getenv("FREE_SHIPPING_OVER", "0"))  # 0 = never free
# ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")

# app = FastAPI(title="Art Shop API")
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=[os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")],
#     allow_methods=["*"],
#     allow_headers=["*"],
# )


# class Customer(BaseModel):
#     name: str = Field(min_length=2, max_length=80)
#     email: str = Field(pattern=r"^\S+@\S+\.\S+$", max_length=120)
#     phone: str = Field(min_length=7, max_length=15)
#     address: str = Field(min_length=5, max_length=300)
#     city: str = Field(min_length=2, max_length=80)
#     state: str = Field(min_length=2, max_length=80)
#     pincode: str = Field(min_length=4, max_length=10)


# class OrderItem(BaseModel):
#     id: str
#     qty: int = Field(ge=1, le=10)


# class OrderIn(BaseModel):
#     items: list[OrderItem] = Field(min_length=1, max_length=20)
#     customer: Customer


# class VerifyIn(BaseModel):
#     order_id: str
#     razorpay_payment_id: str = ""
#     razorpay_signature: str = ""


# class ContactIn(BaseModel):
#     name: str = Field(min_length=1, max_length=80)
#     email: str = Field(min_length=3, max_length=120)
#     message: str = Field(min_length=1, max_length=2000)


# @app.get("/api/health")
# def health():
#     return {"ok": True}


# @app.get("/api/config")
# def shop_config():
#     return {
#         "currency": payments.CURRENCY,
#         "shipping_fee": SHIPPING_FEE,
#         "free_shipping_over": FREE_SHIPPING_OVER,
#         "payment_mode": payments.MODE,
#         "razorpay_key_id": payments.KEY_ID if payments.MODE == "razorpay" else "",
#     }


# @app.get("/api/artworks")
# def list_artworks():
#     return db.get_artworks()


# @app.get("/api/artworks/{art_id}")
# def get_artwork(art_id: str):
#     art = db.get_artwork(art_id)
#     if not art:
#         raise HTTPException(404, "Artwork not found")
#     return art


# @app.post("/api/orders")
# def create_order(body: OrderIn):
#     """Prices and stock always come from the server, never from the browser."""
#     arts = {a["id"]: a for a in db.get_artworks(fresh=True)}
#     lines, seen = [], set()
#     for it in body.items:
#         if it.id in seen:
#             raise HTTPException(400, "Duplicate item in order")
#         seen.add(it.id)
#         art = arts.get(it.id)
#         if not art:
#             raise HTTPException(404, "An item in your cart no longer exists")
#         if not art.get("price"):
#             raise HTTPException(409, f'"{art["title"]}" is available on request. Please enquire about it.')
#         if art.get("stock", 0) < it.qty:
#             raise HTTPException(409, f'"{art["title"]}" is no longer available in that quantity.')
#         lines.append({"id": art["id"], "title": art["title"], "price": art["price"], "qty": it.qty})

#     subtotal = sum(l["price"] * l["qty"] for l in lines)
#     shipping = 0 if FREE_SHIPPING_OVER and subtotal >= FREE_SHIPPING_OVER else SHIPPING_FEE
#     total = subtotal + shipping
#     order_id = "ORD-" + uuid.uuid4().hex[:8].upper()

#     try:
#         gw = payments.create_gateway_order(total * 100, order_id)
#     except Exception:
#         raise HTTPException(502, "Payment service is unavailable. Please try again in a moment.")

#     db.save_order({
#         "order_id": order_id, "status": "created", "gateway_order_id": gw["id"],
#         "items": lines, "subtotal": subtotal, "shipping": shipping, "total": total,
#         "currency": payments.CURRENCY, "customer": body.customer.model_dump(),
#     })
#     return {
#         "order_id": order_id, "gateway_order_id": gw["id"], "amount": total * 100,
#         "currency": payments.CURRENCY, "mode": payments.MODE, "key_id": payments.KEY_ID,
#     }


# @app.post("/api/orders/verify")
# def verify_order(body: VerifyIn):
#     order = db.get_order(body.order_id)
#     if not order:
#         raise HTTPException(404, "Order not found")
#     if order["status"] == "paid":
#         return {"ok": True, "order_id": order["order_id"]}
#     if not payments.verify_signature(order["gateway_order_id"], body.razorpay_payment_id, body.razorpay_signature):
#         raise HTTPException(400, "Payment could not be verified.")
#     order, ok = db.mark_paid(body.order_id, body.razorpay_payment_id or "demo")
#     if not ok:
#         raise HTTPException(409, "Sorry, this piece was just bought by someone else. Your payment will be refunded.")
#     return {"ok": True, "order_id": order["order_id"]}


# @app.post("/api/contact")
# def contact(body: ContactIn):
#     # messages are stored as orders-like records in local mode via a simple file
#     import json
#     from datetime import datetime, timezone

#     record = {**body.model_dump(), "created_at": datetime.now(timezone.utc).isoformat()}
#     if db.USE_FIRESTORE:
#         db._firestore().collection("messages").add(record)
#     else:
#         with open(db.DATA_DIR / "messages.jsonl", "a", encoding="utf-8") as f:
#             f.write(json.dumps(record) + "\n")
#     return {"ok": True}


# @app.get("/api/admin/orders")
# def admin_orders(x_admin_token: str = Header(default="")):
#     if not ADMIN_TOKEN or not secrets.compare_digest(x_admin_token, ADMIN_TOKEN):
#         raise HTTPException(403, "Forbidden")
#     return db.list_orders()


import json
import os
import re
import secrets
import uuid
from typing import Literal

import httpx
from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import db
import fulfilment
import geo
import lookup
import notify
import payments

HOME_STATE = os.getenv("HOME_STATE", "Karnataka").strip()
SHIPPING_FEE = int(os.getenv("SHIPPING_FEE", "150"))                # parcels inside HOME_STATE
SHIPPING_FEE_OTHER = int(os.getenv("SHIPPING_FEE_OTHER", "350"))    # parcels to every other state
FREE_SHIPPING_OVER = int(os.getenv("FREE_SHIPPING_OVER", "0"))  # 0 = never free
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")


def shipping_for(state: str, subtotal: int) -> int:
    """The server works out shipping itself, so nobody can change it from their browser."""
    if FREE_SHIPPING_OVER and subtotal >= FREE_SHIPPING_OVER:
        return 0
    return SHIPPING_FEE if state.strip().casefold() == HOME_STATE.casefold() else SHIPPING_FEE_OTHER

app = FastAPI(title="Art Shop API")
app.add_middleware(
    CORSMiddleware,
    # FRONTEND_ORIGIN can hold several addresses separated by commas
    allow_origins=[o.strip().rstrip("/") for o in os.getenv("FRONTEND_ORIGIN", "http://localhost:5173").split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)


class Customer(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(pattern=r"^\S+@\S+\.\S+$", max_length=120)
    phone: str = Field(min_length=7, max_length=15)
    address: str = Field(min_length=5, max_length=300)
    city: str = Field(min_length=2, max_length=80)
    state: str = Field(min_length=2, max_length=80)
    pincode: str = Field(min_length=4, max_length=10)


class OrderItem(BaseModel):
    id: str
    qty: int = Field(ge=1, le=10)


class OrderIn(BaseModel):
    items: list[OrderItem] = Field(min_length=1, max_length=20)
    customer: Customer


class TrackOrderIn(BaseModel):
    order_id: str = Field(min_length=4, max_length=40)
    contact: str | None = Field(default=None, max_length=120)  # the email or phone used when ordering...
    key: str | None = Field(default=None, max_length=64)       # ...or the secret in the link from the confirmation email


class LookupStartIn(BaseModel):
    contact: str = Field(min_length=3, max_length=120)  # an email address or a phone number


class LookupVerifyIn(BaseModel):
    contact: str = Field(min_length=3, max_length=120)
    code: str = Field(min_length=4, max_length=12)


class ClaimIn(BaseModel):
    order_id: str = Field(min_length=4, max_length=40)
    contact: str | None = Field(default=None, max_length=120)
    key: str | None = Field(default=None, max_length=64)


class OrderUpdateIn(BaseModel):
    fulfilment: Literal["processing", "packed", "shipped", "delivered", "cancelled"] | None = None
    expected_delivery: str | None = Field(default=None, max_length=10)  # 2026-12-25
    courier: str | None = Field(default=None, max_length=80)
    tracking_number: str | None = Field(default=None, max_length=80)
    tracking_url: str | None = Field(default=None, max_length=300)
    note: str | None = Field(default=None, max_length=500)  # a message the customer will see
    notify_customer: bool = False


class VerifyIn(BaseModel):
    order_id: str = ""
    razorpay_payment_id: str = ""
    razorpay_order_id: str = ""
    razorpay_signature: str = ""


class TrackIn(BaseModel):
    id: str = Field(min_length=1, max_length=120)
    event: Literal["view", "cart"]


class ContactIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    message: str = Field(min_length=1, max_length=2000)
    id_token: str | None = Field(default=None, max_length=4000)  # from "Continue with Google": proves the email is real
    email: str | None = Field(default=None, max_length=120)      # only used while Google sign-in isn't switched on


def _finish_payment(order: dict, payment_id: str):
    """Marks an order paid, counts the sale and tells you. Returns the order, or None when the
    piece had already sold out (then you get a refund-needed alert instead)."""
    order, ok = db.mark_paid(order["order_id"], payment_id or "demo")
    if not ok:
        _safely(notify.order_needs_attention, order)
        return None
    fields = fulfilment.initial_fields(order)  # placed today, expected in DELIVERY_DAYS (15)
    _safely(db.update_order, order["order_id"], fields)
    order = {**order, **fields}
    _safely(db.record_sales, order)
    _safely(notify.order_placed, order)  # you and the customer, at the same moment
    return order


def _user_from_header(authorization: str):
    """The signed-in person behind an 'Authorization: Bearer <token>' header, or None."""
    if not authorization.lower().startswith("bearer "):
        return None
    try:
        return db.verify_user_token(authorization[7:].strip())
    except Exception as exc:  # noqa: BLE001
        print(f"[auth] token not accepted: {type(exc).__name__}: {exc}")
        return None


def _contact_matches(order: dict, contact: str) -> bool:
    """Does what the visitor typed match the email or phone number used for this order?"""
    c = contact.strip().lower()
    customer = order.get("customer", {})
    if "@" in c:
        return c == (customer.get("email") or "").strip().lower()
    typed, saved = re.sub(r"\D", "", c), re.sub(r"\D", "", customer.get("phone") or "")
    return len(typed) >= 7 and typed[-10:] == saved[-10:]


def _may_view(order: dict, contact: str | None, key: str | None) -> bool:
    """Is this person allowed to see this order? Yes with the secret from the email link, or with the
    email or phone number the order was placed with."""
    if not order or order.get("status") not in fulfilment.PAID_STATES:
        return False
    real = fulfilment.track_key(order["order_id"])
    if key and real and secrets.compare_digest(key, real):
        return True
    return bool(contact and _contact_matches(order, contact))


def _safely(fn, *args):
    """Alerts and counters are nice to have. If one breaks, the order or message itself must still go through."""
    try:
        fn(*args)
    except Exception as exc:  # noqa: BLE001
        print(f"[{getattr(fn, '__name__', 'task')}] skipped: {type(exc).__name__}: {exc}")


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/config")
def shop_config():
    return {
        "currency": payments.CURRENCY,
        "shipping_fee": SHIPPING_FEE,
        "home_state": HOME_STATE,
        "shipping_fee_other": SHIPPING_FEE_OTHER,
        "free_shipping_over": FREE_SHIPPING_OVER,
        "payment_mode": payments.MODE,
        "razorpay_key_id": payments.KEY_ID if payments.MODE == "razorpay" else "",
    }


@app.get("/api/artworks")
def list_artworks():
    return db.get_artworks()


@app.get("/api/artworks/{art_id}")
def get_artwork(art_id: str):
    art = db.get_artwork(art_id)
    if not art:
        raise HTTPException(404, "Artwork not found")
    return art


@app.post("/api/orders")
def create_order(body: OrderIn, authorization: str = Header(default="")):
    """Prices and stock always come from the server, never from the browser."""
    user = _user_from_header(authorization)  # None for guests, who can still order and track
    arts = {a["id"]: a for a in db.get_artworks(fresh=True)}
    lines, seen = [], set()
    for it in body.items:
        if it.id in seen:
            raise HTTPException(400, "Duplicate item in order")
        seen.add(it.id)
        art = arts.get(it.id)
        if not art:
            raise HTTPException(404, "An item in your cart no longer exists")
        if not art.get("price"):
            raise HTTPException(409, f'"{art["title"]}" is available on request. Please enquire about it.')
        if art.get("stock", 0) < it.qty:
            raise HTTPException(409, f'"{art["title"]}" is no longer available in that quantity.')
        lines.append({"id": art["id"], "title": art["title"], "price": art["price"], "qty": it.qty})

    subtotal = sum(l["price"] * l["qty"] for l in lines)
    shipping = shipping_for(body.customer.state, subtotal)
    total = subtotal + shipping
    amount_minor = total * 100
    if amount_minor < 100:
        raise HTTPException(400, "The minimum payment amount is 100 paise.")
    order_id = "ORD-" + uuid.uuid4().hex[:8].upper()

    try:
        gw = payments.create_gateway_order(amount_minor, order_id)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 401:
            raise HTTPException(401, "Razorpay authentication failed. Check the configured API keys.") from exc
        raise HTTPException(500, "Payment service is unavailable. Please try again in a moment.") from exc
    except httpx.RequestError as exc:
        raise HTTPException(500, "Payment service is unavailable. Please try again in a moment.") from exc

    db.save_order({
        "order_id": order_id, "status": "created", "gateway_order_id": gw["id"],
        "items": lines, "subtotal": subtotal, "shipping": shipping, "total": total,
        "currency": payments.CURRENCY, "customer": body.customer.model_dump(),
        "uid": user["uid"] if user else None, "email_lower": body.customer.email.strip().lower(),
        "phone_digits": re.sub(r"\D", "", body.customer.phone)[-10:],
    })
    return {
        "order_id": order_id, "gateway_order_id": gw["id"], "amount": total * 100,
        "currency": payments.CURRENCY, "mode": payments.MODE, "key_id": payments.KEY_ID,
    }


@app.post("/api/orders/verify")
def verify_order(body: VerifyIn):
    if not body.order_id.strip():
        raise HTTPException(400, "Missing order_id.")
    if payments.MODE == "razorpay" and not all((
        body.razorpay_payment_id,
        body.razorpay_order_id,
        body.razorpay_signature,
    )):
        raise HTTPException(400, "Missing Razorpay payment verification fields.")
    order = db.get_order(body.order_id)
    if not order:
        raise HTTPException(404, "Order not found")
    if payments.MODE == "razorpay" and body.razorpay_order_id != order["gateway_order_id"]:
        raise HTTPException(400, "Payment could not be verified.")
    if not payments.verify_signature(order["gateway_order_id"], body.razorpay_payment_id, body.razorpay_signature):
        raise HTTPException(400, "Payment could not be verified.")
    if order["status"] == "paid":
        return {"ok": True, "order_id": order["order_id"]}
    order = _finish_payment(order, body.razorpay_payment_id)
    if not order:
        raise HTTPException(409, "Sorry, this piece was just bought by someone else. Your payment will be refunded.")
    return {"ok": True, "order_id": order["order_id"]}


@app.post("/api/razorpay/webhook")
async def razorpay_webhook(request: Request, x_razorpay_signature: str = Header(default="")):
    """Razorpay calls this by itself when a payment completes, even if the customer closed the page
    right after paying. Without it, such an order would stay "unpaid" here while you were paid."""
    raw = await request.body()
    if not payments.verify_webhook(raw, x_razorpay_signature):
        raise HTTPException(400, "Bad signature")
    try:
        event = json.loads(raw)
    except ValueError:
        raise HTTPException(400, "Unreadable body")
    if event.get("event") != "order.paid":
        return {"ok": True, "ignored": "not an order.paid event"}

    try:
        gateway_order = event["payload"]["order"]["entity"]
        payment = event["payload"]["payment"]["entity"]
    except (KeyError, TypeError):
        return {"ok": True, "ignored": "unexpected shape"}
    order = db.get_order(gateway_order.get("receipt", ""))  # the receipt we gave Razorpay is our own order id
    if not order or order.get("gateway_order_id") != gateway_order.get("id"):
        return {"ok": True, "ignored": "not one of our orders"}
    if order["status"] in ("paid", "needs_attention"):  # the browser already told us, or it was already flagged
        return {"ok": True, "already": order["status"]}
    if gateway_order.get("amount_paid") != order["total"] * 100:
        print(f"[webhook] amount mismatch on {order['order_id']}: paid {gateway_order.get('amount_paid')}, expected {order['total'] * 100}")
        return {"ok": True, "ignored": "amount mismatch"}
    _finish_payment(order, payment.get("id", ""))
    return {"ok": True}


@app.post("/api/track")
def track(body: TrackIn):
    """The website reports that someone opened a piece or added it to the cart."""
    if db.get_artwork(body.id):
        _safely(db.track, body.id, body.event)
    return {"ok": True}


@app.post("/api/contact")
def contact(body: ContactIn):
    # messages are stored as orders-like records in local mode via a simple file
    import json
    from datetime import datetime, timezone

    # who is writing? A Google sign-in gives a verified email; otherwise we take the typed one.
    if body.id_token:
        try:
            who = db.verify_google_token(body.id_token)
        except Exception as exc:  # noqa: BLE001
            print(f"[contact] sign-in check failed: {type(exc).__name__}: {exc}")
            raise HTTPException(401, "Please sign in with Google again and resend.")
        email, verified = who["email"], True
    elif body.email and re.match(r"^\S+@\S+\.\S+$", body.email.strip()):
        email, verified = body.email.strip(), False
    else:
        raise HTTPException(400, "Please sign in with Google or give an email address, so I can reply.")

    record = {
        "name": body.name.strip(), "email": email, "email_verified": verified,
        "message": body.message.strip(), "created_at": datetime.now(timezone.utc).isoformat(),
    }
    if db.USE_FIRESTORE:
        db._firestore().collection("messages").add(record)
    else:
        with open(db.DATA_DIR / "messages.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
    _safely(notify.contact_message, record)  # lands in your inbox
    return {"ok": True}


@app.post("/api/orders/track")
def track_order(body: TrackOrderIn):
    """Anyone can follow an order with its number plus the email or phone used to place it. No account needed."""
    order = db.get_order(body.order_id.strip().upper())
    if not _may_view(order, body.contact, body.key):
        # the same answer for every failure, so nobody can use this to find out which order numbers exist
        raise HTTPException(404, "We couldn't find an order with those details. Please check the order number, and the email or phone you used.")
    return fulfilment.customer_view(order)


@app.post("/api/orders/lookup/start")
def lookup_start(body: LookupStartIn):
    """Step 1 of "find my orders" without the order number: a code is emailed to the address on the order."""
    try:
        return lookup.start(body.contact)
    except lookup.Throttled as exc:
        raise HTTPException(429, str(exc))
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.post("/api/orders/lookup/verify")
def lookup_verify(body: LookupVerifyIn):
    """Step 2: the right code shows every order placed with that email."""
    try:
        return {"orders": lookup.verify(body.contact, body.code)}
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@app.post("/api/my/claim")
def claim_order(body: ClaimIn, authorization: str = Header(default="")):
    """A logged-in customer adds an order they placed as a guest (with another email, say) to their account."""
    user = _user_from_header(authorization)
    if not user:
        raise HTTPException(401, "Please log in first.")
    order = db.get_order(body.order_id.strip().upper())
    if not _may_view(order, body.contact, body.key):
        raise HTTPException(404, "We couldn't find an order with those details.")
    if order.get("uid") and order["uid"] != user["uid"]:
        raise HTTPException(409, "That order already belongs to another account.")
    if order.get("uid") != user["uid"]:
        db.update_order(order["order_id"], {"uid": user["uid"]})
    return {"ok": True}


@app.get("/api/my/orders")
def my_orders(authorization: str = Header(default="")):
    """Every paid order of the signed-in person, newest first, including finished ones."""
    user = _user_from_header(authorization)
    if not user:
        raise HTTPException(401, "Please log in to see your orders.")
    orders = [o for o in db.orders_for_user(user["uid"], user["email"], user["email_verified"]) if o.get("status") in fulfilment.PAID_STATES]
    return {"orders": [fulfilment.customer_view(o) for o in orders], "email": user["email"], "email_verified": user["email_verified"]}


@app.get("/api/pincode/{pin}")
def pincode(pin: str):
    """PIN code -> city and state, so checkout can fill them in. Never an error for the shopper."""
    try:
        found = geo.lookup_pincode(pin)
    except Exception as exc:  # noqa: BLE001
        print(f"[pincode] lookup failed: {type(exc).__name__}: {exc}")
        found = None
    return {"found": bool(found), **(found or {})}


@app.get("/api/reverse-geocode")
def reverse_geocode(lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180)):
    """A spot on the map -> a street address, for the "Use my current location" button."""
    try:
        found = geo.reverse_geocode(lat, lon)
    except Exception as exc:  # noqa: BLE001
        print(f"[reverse-geocode] failed: {type(exc).__name__}: {exc}")
        found = None
    return {"found": bool(found), **(found or {})}


@app.get("/api/admin/orders")
def admin_orders(x_admin_token: str = Header(default="")):
    if not ADMIN_TOKEN or not secrets.compare_digest(x_admin_token, ADMIN_TOKEN):
        raise HTTPException(403, "Forbidden")
    return [fulfilment.admin_view(o) for o in db.list_orders()]


@app.post("/api/admin/orders/{order_id}/resend")
def admin_resend_confirmation(order_id: str, x_admin_token: str = Header(default="")):
    """Sends the customer their confirmation email again (it went to spam, or they lost it)."""
    if not ADMIN_TOKEN or not secrets.compare_digest(x_admin_token, ADMIN_TOKEN):
        raise HTTPException(403, "Forbidden")
    order = db.get_order(order_id)
    if not order:
        raise HTTPException(404, "No such order")
    if order.get("status") != "paid":
        raise HTTPException(409, "Only paid orders can be emailed.")
    sent = bool(notify.customer_order_confirmed(fulfilment.with_defaults(order)).get("email"))
    return {"ok": sent, "sent_to": order["customer"]["email"]}


@app.post("/api/admin/orders/{order_id}")
def admin_update_order(order_id: str, body: OrderUpdateIn, x_admin_token: str = Header(default="")):
    """You change an order's step, dates, courier or tracking. Tick 'notify_customer' to email them about it."""
    if not ADMIN_TOKEN or not secrets.compare_digest(x_admin_token, ADMIN_TOKEN):
        raise HTTPException(403, "Forbidden")
    order = db.get_order(order_id)
    if not order:
        raise HTTPException(404, "No such order")
    if order.get("status") != "paid":
        raise HTTPException(409, "Only paid orders can be updated.")
    try:
        changes = fulfilment.apply_update(order, body.model_dump(exclude={"notify_customer"}))
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    if changes:
        db.update_order(order_id, changes)
    updated = fulfilment.with_defaults({**order, **changes})
    emailed = bool(body.notify_customer and changes)
    if emailed:
        _safely(notify.customer_update, updated, changes)
    return {"ok": True, "order": updated, "emailed": emailed}


@app.get("/api/admin/stats")
def admin_stats(x_admin_token: str = Header(default="")):
    """Which pieces people look at, add to the cart and buy. Most popular first."""
    if not ADMIN_TOKEN or not secrets.compare_digest(x_admin_token, ADMIN_TOKEN):
        raise HTTPException(403, "Forbidden")
    stats = db.get_stats(fresh=True)
    rows = []
    for a in db.get_artworks():
        s = stats.get(a["id"], {})
        rows.append({
            "id": a["id"], "title": a["title"], "category": a.get("category", ""),
            "views": s.get("views", 0), "cart_adds": s.get("cart_adds", 0), "sold": s.get("sold", 0),
            "score": a.get("popularity", 0),
        })
    return sorted(rows, key=lambda r: r["score"], reverse=True)
