"""What happens to an order after it has been paid.

A paid order moves through simple steps that the customer can follow:

    processing  ->  packed  ->  shipped  ->  delivered        (or "cancelled")

Every new order gets an expected delivery date, DELIVERY_DAYS after the day it was placed
(15 by default). You can change that date, and everything else here, for any single order
from the private dashboard page (admin.html).

Payment is a separate thing and is not touched here: an order's "status" still says whether it
was paid, while "fulfilment" says where the parcel is.
"""
<<<<<<< HEAD
import hashlib
import hmac
=======
>>>>>>> f7866ef8217d960fb3f89bd5607f38363afa3416
import os
import re
from datetime import date, datetime, timedelta, timezone

DELIVERY_DAYS = int(os.getenv("DELIVERY_DAYS", "15"))  # how long a new order is expected to take
IST = timezone(timedelta(hours=5, minutes=30))          # dates are worked out in Indian time

STEPS = ["processing", "packed", "shipped", "delivered"]
LABELS = {
    "processing": "Order placed",
    "packed": "Packed",
    "shipped": "Shipped",
    "delivered": "Delivered",
    "cancelled": "Cancelled",
}
PAID_STATES = ("paid", "needs_attention")  # orders the customer is allowed to see
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def now_iso() -> str:
    return datetime.now(IST).isoformat(timespec="seconds")


def today() -> str:
    return datetime.now(IST).date().isoformat()


def add_days(day: str, days: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=days)).isoformat()


def pretty(day: str) -> str:
    """2026-12-21 -> Mon, 21 Dec 2026"""
    try:
        return date.fromisoformat(day).strftime("%a, %d %b %Y")
    except (TypeError, ValueError):
        return day or ""


def _is_date(text) -> bool:
    if not isinstance(text, str) or not DATE_RE.match(text):
        return False
    try:
        date.fromisoformat(text)
        return True
    except ValueError:
        return False


# ---------- a freshly paid order ----------
def initial_fields(order: dict) -> dict:
    """What a new order starts with: placed today, expected DELIVERY_DAYS from now."""
    placed = today()
    return {
        "fulfilment": "processing",
        "placed_on": placed,
        "expected_delivery": add_days(placed, DELIVERY_DAYS),
        "events": [{"at": now_iso(), "label": LABELS["processing"], "note": ""}],
    }


def with_defaults(order: dict) -> dict:
    """Fills in the delivery details for orders that were paid before this feature existed,
    so old orders look right too. Nothing is saved by doing this."""
    o = dict(order)
    if not o.get("placed_on"):
        try:
            o["placed_on"] = datetime.fromisoformat(o["created_at"]).astimezone(IST).date().isoformat()
        except (KeyError, TypeError, ValueError):
            o["placed_on"] = today()
    o.setdefault("fulfilment", "processing")
    if not o.get("expected_delivery"):
        o["expected_delivery"] = add_days(o["placed_on"], DELIVERY_DAYS)
    if not o.get("events"):
        o["events"] = [{"at": o.get("created_at", ""), "label": LABELS["processing"], "note": ""}]
    for key in ("courier", "tracking_number", "tracking_url", "note"):
        o.setdefault(key, "")
    return o


# ---------- what the customer sees ----------
def customer_view(order: dict) -> dict:
    """Only what the customer needs. No phone, email or street address."""
    o = with_defaults(order)
    c = o.get("customer", {})
    return {
        "order_id": o["order_id"],
        "name": (c.get("name") or "").split(" ")[0],
        "placed_on": o["placed_on"],
        "expected_delivery": o["expected_delivery"],
        "fulfilment": o["fulfilment"],
        "on_hold": o.get("status") == "needs_attention",  # paid, but the piece had sold out: you will be in touch
        "steps": STEPS,
        "events": [{"at": e.get("at", ""), "label": e.get("label", ""), "note": e.get("note", "")} for e in o["events"]],
        "items": [{"id": i.get("id"), "title": i.get("title"), "qty": i.get("qty"), "price": i.get("price")} for i in o.get("items", [])],
        "subtotal": o.get("subtotal"),
        "shipping": o.get("shipping"),
        "total": o.get("total"),
        "courier": o["courier"],
        "tracking_number": o["tracking_number"],
        "tracking_url": o["tracking_url"],
        "note": o["note"],
        "ship_to": ", ".join(x for x in (c.get("city"), c.get("state")) if x),
    }


def admin_view(order: dict) -> dict:
    """The whole order for you, with the delivery details filled in for paid orders."""
    return with_defaults(order) if order.get("status") in PAID_STATES else order


# ---------- changing an order ----------
def apply_update(order: dict, changes: dict) -> dict:
    """Works out what to save when you change an order. Returns only the fields that really changed
    (empty if nothing did). Raises ValueError with a plain message when something is not allowed."""
    o = with_defaults(order)
    new: dict = {}
    events = list(o["events"])
    now = now_iso()
    note = (changes.get("note") or "").strip()

    expected = (changes.get("expected_delivery") or "").strip()
    if expected:
        if not _is_date(expected):
            raise ValueError("Dates must look like 2026-12-25.")
        if expected != o["expected_delivery"]:
            new["expected_delivery"] = expected

    for key in ("courier", "tracking_number", "tracking_url"):
        value = changes.get(key)
        if value is not None and value.strip() != o.get(key, ""):
            new[key] = value.strip()
    if new.get("tracking_url") and not new["tracking_url"].lower().startswith(("http://", "https://")):
        raise ValueError("The tracking link must start with http:// or https://")

    status = changes.get("fulfilment")
    if status and status != o["fulfilment"]:
        if status not in LABELS:
            raise ValueError("Unknown step.")
        new["fulfilment"] = status
        if status == "shipped":
            new["shipped_at"] = now
        if status == "delivered":
            new["delivered_at"] = now
        events.append({"at": now, "label": LABELS[status], "note": note})
    elif "expected_delivery" in new:
        events.append({"at": now, "label": "Delivery date updated", "note": note or f"Now expected by {pretty(new['expected_delivery'])}."})
    elif any(k in new for k in ("courier", "tracking_number", "tracking_url")):
        events.append({"at": now, "label": "Tracking details added", "note": note})
    elif note and note != o.get("note"):
        events.append({"at": now, "label": "Message from the shop", "note": note})

    if note and note != o.get("note"):
        new["note"] = note
    if new:
        new["events"] = events
    return new
<<<<<<< HEAD


def track_key(order_id: str) -> str:
    """The secret part of the tracking link in the customer's email. Anyone holding that link can open
    that one order without typing anything, so it is only ever sent to the email address on the order.
    Empty when no secret is set (then the links simply ask for the email or phone instead)."""
    secret = os.getenv("TRACK_SECRET") or os.getenv("ADMIN_TOKEN") or ""
    if not secret:
        return ""
    return hmac.new(secret.encode(), order_id.encode(), hashlib.sha256).hexdigest()[:24]
=======
>>>>>>> f7866ef8217d960fb3f89bd5607f38363afa3416
