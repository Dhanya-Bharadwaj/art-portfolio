"""Address helpers for checkout, so customers type less.

  lookup_pincode   a 6-digit PIN code  ->  district and state     (India Post's free public lookup)
  reverse_geocode  a position on a map ->  street, city, state, PIN (OpenStreetMap's free Nominatim service)

The website calls these through our own server. That keeps them working in every browser,
and lets us follow the usage rules of the free services (Nominatim wants a named app and
at most one request per second). If a service is down, the shopper just fills the address
in by hand, so nothing here can stop an order.
"""
import os
import re
import time

import httpx

PIN_RE = re.compile(r"^\d{6}$")
AGENT = f"dcolorheist-art-shop/1.0 ({os.getenv('NOTIFY_EMAIL') or 'dcolorheist@gmail.com'})"
DAY = 24 * 60 * 60

_pins: dict[str, tuple[float, dict | None]] = {}
_last_map_call = 0.0


def lookup_pincode(pin: str) -> dict | None:
    """Returns {"pincode", "city", "state", "areas"} or None when the PIN doesn't exist."""
    if not PIN_RE.match(pin):
        return None
    hit = _pins.get(pin)
    if hit and time.time() - hit[0] < DAY:
        return hit[1]

    r = httpx.get(f"https://api.postalpincode.in/pincode/{pin}", headers={"User-Agent": AGENT}, timeout=6)
    r.raise_for_status()
    data = r.json()
    offices = data[0].get("PostOffice") if data and data[0].get("Status") == "Success" else None

    result = None
    if offices:
        first = offices[0]
        result = {
            "pincode": pin,
            "city": first.get("District") or first.get("Name") or "",
            "state": first.get("State") or "",
            "areas": sorted({o["Name"] for o in offices if o.get("Name")})[:8],
        }
    _pins[pin] = (time.time(), result)  # "not found" is remembered too; failures (exceptions) are not
    return result


def reverse_geocode(lat: float, lon: float) -> dict | None:
    """Returns {"address", "city", "state", "pincode"} for a spot in India, or None."""
    global _last_map_call
    if not (6.0 <= lat <= 38.0 and 68.0 <= lon <= 98.0):  # this shop ships within India
        return None
    wait = 1.1 - (time.time() - _last_map_call)  # Nominatim's rule: one request per second
    if wait > 0:
        time.sleep(wait)
    _last_map_call = time.time()

    r = httpx.get(
        "https://nominatim.openstreetmap.org/reverse",
        params={"format": "jsonv2", "lat": lat, "lon": lon, "zoom": 18, "addressdetails": 1, "accept-language": "en"},
        headers={"User-Agent": AGENT},
        timeout=8,
    )
    r.raise_for_status()
    a = r.json().get("address") or {}
    if not a:
        return None

    parts = []
    for key in ("house_number", "road", "neighbourhood", "suburb"):
        value = a.get(key)
        if value and value not in parts:
            parts.append(value)
    pin = re.sub(r"\D", "", a.get("postcode", ""))
    return {
        "address": ", ".join(parts),
        "city": a.get("city") or a.get("town") or a.get("village") or a.get("state_district") or a.get("county") or "",
        "state": a.get("state", ""),
        "pincode": pin if len(pin) == 6 else "",
    }
