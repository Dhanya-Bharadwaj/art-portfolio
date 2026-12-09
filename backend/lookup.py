"""Finding your orders without an account, safely.

A customer who never made an account (or has lost their order number) can type the email or the
phone number they ordered with. We do NOT show anything yet. Instead we email a 6-digit code to the
address used on the order. Only someone who can read that inbox can type the code, and then all the
orders placed with that email appear at once.

  start(contact)         sends the code (always answers the same, so nobody can use this to find out
                         whose email or phone has orders with us)
  verify(contact, code)  checks the code and returns the orders

Safety limits: a code works for 10 minutes, allows 5 tries, and a new one can only be asked for
every 45 seconds and 6 times an hour.
"""
import hashlib
import hmac
import re
import secrets
import time

import db
import fulfilment
import notify

CODE_MINUTES = 10
MAX_TRIES = 5
PAUSE_SECONDS = 45
MAX_PER_HOUR = 6
COLLECTION = "login_codes"
BAD_CODE = "That code isn't right, or it has expired. Please ask for a new one."


class Throttled(Exception):
    """Too many codes asked for in a short time."""


def _key(contact: str) -> str | None:
    """What the customer typed, in one standard form: e:their@email or p:last10digits."""
    c = (contact or "").strip().lower()
    if "@" in c:
        return "e:" + c if re.match(r"^\S+@\S+\.\S+$", c) else None
    digits = re.sub(r"\D", "", c)
    return "p:" + digits[-10:] if len(digits) >= 7 else None


def _doc_id(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()[:40]


def _hash(code: str, key: str, salt: str) -> str:
    return hashlib.sha256(f"{code}:{key}:{salt}".encode()).hexdigest()


def _mask(email: str) -> str:
    name, _, domain = email.partition("@")
    return f"{name[:1]}***@{domain}"


def _target_email(key: str) -> str | None:
    """The address the code goes to: the email typed, or the one used on the newest order with that phone."""
    paid = lambda orders: [o for o in orders if o.get("status") in fulfilment.PAID_STATES]  # noqa: E731
    if key.startswith("e:"):
        return key[2:] if paid(db.orders_for_email(key[2:])) else None
    found = paid(db.orders_for_phone(key[2:]))
    return found[0]["customer"]["email"].strip().lower() if found else None


def start(contact: str) -> dict:
    key = _key(contact)
    if not key:
        raise ValueError("Please enter the email address or the phone number you ordered with.")
    doc_id, now = _doc_id(key), time.time()
    sent = [t for t in (db.kv_get(COLLECTION, doc_id) or {}).get("sent", []) if now - t < 3600]
    if sent and now - sent[-1] < PAUSE_SECONDS:
        raise Throttled("Please wait a moment before asking for another code.")
    if len(sent) >= MAX_PER_HOUR:
        raise Throttled("That's a lot of codes. Please try again in an hour.")

    record = {"sent": sent + [now]}
    email, code = _target_email(key), ""
    if email:
        code, salt = f"{secrets.randbelow(10**6):06d}", secrets.token_hex(8)
        record.update(code_hash=_hash(code, key, salt), salt=salt, email=email, expires=now + CODE_MINUTES * 60, tries=0)
    db.kv_set(COLLECTION, doc_id, record)  # also kept when there are no orders, so the limits above apply the same way
    if email:
        notify.login_code(email, code)
    return {"ok": True, "sent_to": _mask(key[2:]) if key.startswith("e:") else ""}


def verify(contact: str, code: str) -> list[dict]:
    key = _key(contact)
    doc_id, now = _doc_id(key or ""), time.time()
    record = db.kv_get(COLLECTION, doc_id) if key else None
    if not record or not record.get("code_hash") or now > record.get("expires", 0) or record.get("tries", 0) >= MAX_TRIES:
        raise ValueError(BAD_CODE)
    record["tries"] = record.get("tries", 0) + 1  # a try is counted before it is checked
    db.kv_set(COLLECTION, doc_id, record)
    if not hmac.compare_digest(_hash(re.sub(r"\D", "", code), key, record["salt"]), record["code_hash"]):
        raise ValueError(BAD_CODE)

    db.kv_set(COLLECTION, doc_id, {"sent": record.get("sent", [])})  # the code works once
    orders = [o for o in db.orders_for_email(record["email"]) if o.get("status") in fulfilment.PAID_STATES]
    return [fulfilment.customer_view(o) for o in orders]
