"""Tells the shop owner when something happens: a new order, or a message from the contact form.

Three ways to get told. Each one switches on by itself when you fill in its settings,
and stays quiet when you don't, so you can start with just one.

  Email     Gmail:     SMTP_USER, SMTP_PASSWORD (a Google "app password"), NOTIFY_EMAIL
  WhatsApp  CallMeBot: WHATSAPP_PHONE, CALLMEBOT_APIKEY
  Telegram  your own bot: TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

An alert that fails never breaks an order or a message. The customer's payment has already
gone through by then, so we just write a line in the server log and carry on.

About "who the email is from": Gmail only lets us send from your own address, and pretending
to be someone else's address would land the mail in spam. So a message from the "Say hello"
form shows the VISITOR'S NAME as the sender in your inbox, and pressing Reply writes
straight to the visitor's own email (that is what the Reply-To header does).
"""
import html
import os
import re
import smtplib
import ssl
from concurrent.futures import ThreadPoolExecutor, wait
from email.headerregistry import Address
from email.message import EmailMessage
from urllib.parse import quote

import httpx

import fulfilment

TIMEOUT = 7  # seconds each channel gets, so a slow service can't hold the customer up
EMAIL_OK = re.compile(r"^[^\s@<>\"',;]+@[^\s@<>\"',;]+\.[^\s@<>\"',;]+$")
SHOP = "Dhanya Bharadwaj"


def _env(name: str) -> str:
    return os.getenv(name, "").strip()


def _one_line(text: str, limit: int = 150) -> str:
    """Email headers must be a single line."""
    return " ".join(str(text).split())[:limit]


def _rupees(n) -> str:
    try:
        return f"Rs {int(n):,}"
    except (TypeError, ValueError):
        return str(n)


# ---------- the three channels ----------
def _clean_password(raw: str) -> str:
    """Google shows the app password in four groups with spaces. Copying it can bring along
    odd invisible characters, so every kind of space is removed. What is left must be plain
    letters, otherwise Google would refuse it anyway, and we say so clearly."""
    password = "".join(raw.split())
    for hidden in ("\u200b", "\u200c", "\u200d", "\ufeff"):
        password = password.replace(hidden, "")
    if not password.isascii():
        raise ValueError(
            "SMTP_PASSWORD contains characters that are not plain letters or numbers. "
            "Create a new app password at myaccount.google.com/apppasswords and paste its 16 letters again."
        )
    return password


def _send_email(subject: str, text: str, html_body: str | None = None,
                from_name: str = f"{SHOP}'s art shop", reply_to: tuple[str, str] | None = None,
                to: str | None = None) -> bool:
    """reply_to is (name, email). Pressing Reply in your inbox writes to that person.
    "to" is you by default; the emails to customers pass the customer's address here."""
    user = _env("SMTP_USER")
    password = _clean_password(_env("SMTP_PASSWORD"))
    to = to or _env("NOTIFY_EMAIL") or user
    if not (user and password and to and EMAIL_OK.match(to)):
        return False

    msg = EmailMessage()
    msg["Subject"] = _one_line(subject)
    msg["From"] = Address(display_name=_one_line(from_name, 80), addr_spec=user)
    msg["To"] = to
    if reply_to and EMAIL_OK.match(reply_to[1] or ""):
        msg["Reply-To"] = Address(display_name=_one_line(reply_to[0], 80), addr_spec=reply_to[1])
    msg.set_content(text)
    if html_body:
        msg.add_alternative(html_body, subtype="html")

    host = _env("SMTP_HOST") or "smtp.gmail.com"
    port = int(_env("SMTP_PORT") or 465)
    with smtplib.SMTP_SSL(host, port, context=ssl.create_default_context(), timeout=TIMEOUT) as server:
        server.login(user, password)
        server.send_message(msg)
    return True


def _send_whatsapp(text: str) -> bool:
    phone, key = _env("WHATSAPP_PHONE"), _env("CALLMEBOT_APIKEY")
    if not (phone and key):
        return False
    r = httpx.get(
        "https://api.callmebot.com/whatsapp.php",
        params={"phone": phone, "text": text, "apikey": key},
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    return True


def _send_telegram(text: str) -> bool:
    token, chat = _env("TELEGRAM_BOT_TOKEN"), _env("TELEGRAM_CHAT_ID")
    if not (token and chat):
        return False
    r = httpx.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        json={"chat_id": chat, "text": text},
        timeout=TIMEOUT,
    )
    r.raise_for_status()
    return True


def _run_all(jobs: dict) -> dict:
    """Runs every channel at the same time and waits a short while for them to finish."""
    pool = ThreadPoolExecutor(max_workers=max(len(jobs), 1))
    futures = {name: pool.submit(fn) for name, fn in jobs.items()}
    wait(futures.values(), timeout=TIMEOUT + 2)
    pool.shutdown(wait=False)

    result = {}
    for name, fut in futures.items():
        try:
            result[name] = bool(fut.result(timeout=0))
        except Exception as exc:  # noqa: BLE001 - an alert must never crash the request
            print(f"[notify] {name} failed: {type(exc).__name__}: {exc}")
            result[name] = False
    print(f"[notify] sent: {result}")
    return result


# ---------- the look of the emails ----------
# Email programs ignore normal stylesheets, so these emails are built from tables with the
# styling written directly on each piece. That is the one place where that is the right way.
INK, TEXT, MUTED, LINE, LAVENDER, PALE = "#2f2a4a", "#4a4468", "#8a84a6", "#ebe4f7", "#cdbef5", "#faf7ff"
FONT = "font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;"  # no inner quotes: it sits inside style="..." and style='...'


def _frame(label: str, headline: str, inner: str, preview: str, footer: str = "Sent automatically by your art shop website.") -> str:
    """The shared look: lavender top, white card, quiet footer. Everything in `inner` is already escaped."""
    e = html.escape
    return f"""<!doctype html>
<html><body style="margin:0;padding:0;background:#f4effc;">
<div style="display:none;max-height:0;overflow:hidden;opacity:0;">{e(preview)}</div>
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f4effc;"><tr><td align="center" style="padding:28px 14px;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:560px;background:#ffffff;border-radius:22px;overflow:hidden;border:1px solid {LINE};">
    <tr><td style="background:{LAVENDER};padding:18px 28px;{FONT}">
      <div style="font-size:12px;letter-spacing:1.5px;text-transform:uppercase;color:{INK};opacity:.7;">{e(label)}</div>
      <div style="font-size:22px;font-weight:700;color:{INK};padding-top:4px;">{e(headline)}</div>
    </td></tr>
    <tr><td style="padding:26px 28px 8px;{FONT}color:{TEXT};font-size:15px;line-height:1.65;">{inner}</td></tr>
    <tr><td style="padding:14px 28px 26px;{FONT}color:{MUTED};font-size:12px;line-height:1.6;border-top:1px solid {LINE};">
      {e(footer)}
    </td></tr>
  </table>
</td></tr></table>
</body></html>"""


def _section(title: str, body: str) -> str:
    return (f"<div style='font-size:12px;letter-spacing:1.2px;text-transform:uppercase;color:{MUTED};margin:22px 0 6px;'>{html.escape(title)}</div>"
            f"<div style='color:{INK};'>{body}</div>")


def _button(label: str, href: str) -> str:
    return (f"<table role='presentation' cellspacing='0' cellpadding='0' style='margin:24px 0 18px;'><tr>"
            f"<td style='background:{LAVENDER};border-radius:999px;'>"
            f"<a href='{html.escape(href, quote=True)}' style='display:inline-block;padding:12px 26px;{FONT}font-size:15px;font-weight:700;color:{INK};text-decoration:none;'>{html.escape(label)}</a>"
            f"</td></tr></table>")


# ---------- orders ----------
def _order_lines(order: dict) -> list[str]:
    return [f"- {i['title']} x {i['qty']}  ({_rupees(i['price'] * i['qty'])})" for i in order.get("items", [])]


def _order_text(order: dict, headline: str) -> str:
    c = order.get("customer", {})
    lines = [
        headline,
        "",
        f"Order: {order.get('order_id')}",
        f"Total: {_rupees(order.get('total'))}  (items {_rupees(order.get('subtotal'))} + shipping {_rupees(order.get('shipping'))})",
        "",
        "Items:",
        *_order_lines(order),
        "",
        "Customer:",
        f"{c.get('name')}",
        f"Phone: {c.get('phone')}",
        f"Email: {c.get('email')}",
        "",
        "Ship to:",
        f"{c.get('address')}",
        f"{c.get('city')}, {c.get('state')} - {c.get('pincode')}",
    ]
    return "\n".join(lines)


def _order_html(order: dict, label: str, headline: str, note: str = "") -> str:
    e = html.escape  # customers type this text, so it is escaped before going into the email
    c = order.get("customer", {})
    rows = "".join(
        f"<tr><td style='padding:7px 0;border-bottom:1px solid {LINE};color:{INK};'>{e(str(i['title']))}"
        f"<span style='color:{MUTED};'> &times; {int(i['qty'])}</span></td>"
        f"<td align='right' style='padding:7px 0;border-bottom:1px solid {LINE};color:{INK};white-space:nowrap;'>{e(_rupees(i['price'] * i['qty']))}</td></tr>"
        for i in order.get("items", [])
    )
    totals = (
        f"<tr><td style='padding:8px 0 2px;color:{MUTED};'>Shipping to {e(str(c.get('state')))}</td>"
        f"<td align='right' style='padding:8px 0 2px;color:{MUTED};'>{e(_rupees(order.get('shipping')))}</td></tr>"
        f"<tr><td style='padding:6px 0;font-size:17px;font-weight:700;color:{INK};'>Total</td>"
        f"<td align='right' style='padding:6px 0;font-size:17px;font-weight:700;color:{INK};'>{e(_rupees(order.get('total')))}</td></tr>"
    )
    who = (f"<b>{e(str(c.get('name')))}</b><br>"
           f"<a href='tel:{e(str(c.get('phone')), quote=True)}' style='color:{TEXT};text-decoration:none;'>{e(str(c.get('phone')))}</a><br>"
           f"<a href='mailto:{e(str(c.get('email')), quote=True)}' style='color:{TEXT};'>{e(str(c.get('email')))}</a>")
    where = (f"{e(str(c.get('address')))}<br>{e(str(c.get('city')))}, {e(str(c.get('state')))} &ndash; {e(str(c.get('pincode')))}")
    banner = (f"<div style='background:#fde8f0;border-radius:14px;padding:12px 16px;color:{INK};margin-bottom:6px;'>{e(note)}</div>" if note else "")
    inner = (
        f"{banner}<div style='color:{MUTED};font-size:13px;'>Order {e(str(order.get('order_id')))}</div>"
        f"<table role='presentation' width='100%' cellspacing='0' cellpadding='0' style='margin-top:10px;'>{rows}{totals}</table>"
        f"{_section('Customer', who)}{_section('Ship to', where)}<div style='height:8px;'></div>"
    )
    return _frame(label, headline, inner, f"{_rupees(order.get('total'))} from {c.get('name')}")


def _owner_jobs(order: dict) -> dict:
    """What to tell YOU when a new order has been paid for."""
    c = order.get("customer", {})
    headline = f"{c.get('name')} ordered for {_rupees(order.get('total'))}"
    text = _order_text(order, headline)
    short = _order_text(order, f"NEW ORDER {order.get('order_id')}").replace("\n\n", "\n")
    reply = (c.get("name", ""), c.get("email", ""))
    return {
        "email": lambda: _send_email(f"New order {order.get('order_id')}: {_rupees(order.get('total'))}", text,
                                     _order_html(order, "New order", headline), reply_to=reply),
        "whatsapp": lambda: _send_whatsapp(short),
        "telegram": lambda: _send_telegram(short),
    }


def order_paid(order: dict) -> dict:
    """A new order has been paid for. (You only.)"""
    return _run_all(_owner_jobs(order))


def order_needs_attention(order: dict) -> dict:
    """Someone paid, but the piece sold out a moment earlier. This one needs a refund."""
    c = order.get("customer", {})
    headline = f"{c.get('name')} paid, but the piece was already sold"
    text = _order_text(order, "ACTION NEEDED: " + headline) + "\n\nPlease refund this payment in the Razorpay dashboard."
    note = "Action needed: please refund this payment in the Razorpay dashboard and let the customer know."
    reply = (c.get("name", ""), c.get("email", ""))
    return _run_all({
        "email": lambda: _send_email(f"ACTION NEEDED: order {order.get('order_id')}", text,
                                     _order_html(order, "Action needed", headline, note), reply_to=reply),
        "whatsapp": lambda: _send_whatsapp(text),
        "telegram": lambda: _send_telegram(text),
    })


# ---------- the "Say hello" form ----------
def contact_message(record: dict) -> dict:
    """Someone wrote to you through the 'Say hello' form.
    The sender shows as the visitor's name, and Reply goes straight to the visitor."""
    e = html.escape
    name, email, message = record["name"], record["email"], record["message"]
    verified = record.get("email_verified")

    text = (f"{name} wrote to you from your website.\n\n{message}\n\n"
            f"Reply to this email to answer {name} ({email}).")
    who = (f"<div style='font-size:18px;font-weight:700;color:{INK};'>{e(name)}</div>"
           f"<a href='mailto:{e(email, quote=True)}' style='color:{TEXT};'>{e(email)}</a>"
           + (f" <span style='background:#dff4ea;color:#2f6b57;border-radius:99px;padding:2px 10px;font-size:12px;font-weight:700;'>verified with Google</span>" if verified else ""))
    note = (f"<div style='background:{PALE};border-left:4px solid {LAVENDER};border-radius:6px 14px 14px 6px;padding:14px 18px;"
            f"color:{INK};white-space:pre-wrap;line-height:1.65;'>{e(message)}</div>")
    reply_link = f"mailto:{email}?subject={quote('Re: your message to ' + SHOP)}"
    inner = (f"{who}{_section('Their message', note)}{_button('Reply to ' + name.split()[0] if name.split() else 'Reply', reply_link)}"
             f"<div style='color:{MUTED};font-size:13px;margin-bottom:10px;'>You can also just press Reply in your inbox. It goes straight to {e(name)}.</div>")
    page = _frame("Say hello form", "A new message for you", inner, message[:90])

    return _run_all({
        "email": lambda: _send_email(f"New message from {name}", text, page, from_name=name, reply_to=(name, email)),
    })


# ---------- a new customer review ----------
def new_review(record: dict) -> dict:
    """Someone left a review on the website. Tells you, and (if it is waiting) how to publish it."""
    e = html.escape
    name, rating, message = record["name"], int(record.get("rating", 5)), record["text"]
    stars = "\u2605" * rating + "\u2606" * (5 - rating)
    about = record.get("art_title") or ""
    waiting = not record.get("approved")
    how = ("This review is waiting for you. To publish it: Firebase console > Firestore > reviews > open it > set approved to true "
           "(the website shows it within a minute).") if waiting else "It is already live on your website."

    text = f"{name} left a {rating}-star review{' about ' + about if about else ''}.\n\n{message}\n\n{how}"
    body = (f"<div style='font-size:18px;font-weight:700;color:{INK};'>{e(name)}</div>"
            f"<div style='color:#e0a030;font-size:20px;letter-spacing:2px;'>{stars}</div>"
            + (f"<div style='color:{MUTED};font-size:14px;'>About: {e(about)}</div>" if about else ""))
    note = (f"<div style='background:{PALE};border-left:4px solid {LAVENDER};border-radius:6px 14px 14px 6px;padding:14px 18px;"
            f"color:{INK};white-space:pre-wrap;line-height:1.65;'>{e(message)}</div>")
    inner = f"{body}{_section('Their review', note)}<div style='color:{MUTED};font-size:14px;'>{e(how)}</div>"
    page = _frame("New review", "You have a new review", inner, message[:90])
    return _run_all({"email": lambda: _send_email(f"New {rating}-star review from {name}", text, page, from_name=name)})


# ---------- emails to the CUSTOMER ----------
def _site() -> str:
    return (_env("SITE_URL") or "https://dcolorheist.vercel.app").rstrip("/")


CUSTOMER_FOOTER = "You are getting this email because you placed an order on my website. Questions? Just reply to this email."


def _customer_email(order: dict, subject: str, text: str, page: str) -> dict:
    c = order.get("customer", {})
    return _run_all({"email": lambda: _send_email(subject, text, page, from_name=SHOP, to=c.get("email"))})


def _track_link(order: dict) -> str:
    """Opens that one order straight away, with nothing to type."""
    key = fulfilment.track_key(order["order_id"])
    return f"{_site()}/#track={quote(order['order_id'])}" + (f"&k={key}" if key else "")


def _confirmation_parts(order: dict):
    """The customer's confirmation: the order number, the expected date, and where to follow the order."""
    e = html.escape
    c = order.get("customer", {})
    first = (c.get("name") or "there").split()[0]
    link = _track_link(order)
    expected = fulfilment.pretty(order.get("expected_delivery", ""))
    try:
        days = (fulfilment.date.fromisoformat(order["expected_delivery"]) - fulfilment.date.fromisoformat(order["placed_on"])).days
    except (KeyError, ValueError):
        days = fulfilment.DELIVERY_DAYS

    text = (
        f"Hi {first},\n\nThank you for your order! It is confirmed and I will start getting it ready.\n\n"
        f"Order number: {order['order_id']}\n"
        f"Expected delivery: by {expected} (about {days} days)\n"
        f"Total paid: {_rupees(order.get('total'))}\n\n"
        "Items:\n" + "\n".join(_order_lines(order)) + "\n\n"
        f"Follow your order any time: {link}\n"
        f"You will need this order number and the email or phone you used. Keep it safe.\n\n"
        f"I will email you again when it ships.\n\n{SHOP}"
    )
    rows = "".join(
        f"<tr><td style='padding:7px 0;border-bottom:1px solid {LINE};color:{INK};'>{e(str(i['title']))}"
        f"<span style='color:{MUTED};'> &times; {int(i['qty'])}</span></td>"
        f"<td align='right' style='padding:7px 0;border-bottom:1px solid {LINE};color:{INK};white-space:nowrap;'>{e(_rupees(i['price'] * i['qty']))}</td></tr>"
        for i in order.get("items", [])
    )
    inner = (
        f"<p style='margin:0 0 14px;'>Hi {e(first)}, thank you for your order! It is confirmed and I will start getting it ready.</p>"
        f"<div style='background:{PALE};border-left:4px solid {LAVENDER};border-radius:6px 14px 14px 6px;padding:14px 18px;color:{INK};'>"
        f"<div style='font-size:12px;letter-spacing:1.2px;text-transform:uppercase;color:{MUTED};'>Your order number</div>"
        f"<div style='font-size:22px;font-weight:700;'>{e(order['order_id'])}</div>"
        f"<div style='margin-top:8px;'>Expected delivery: <b>by {e(expected)}</b> <span style='color:{MUTED};'>(about {days} days)</span></div></div>"
        f"<table role='presentation' width='100%' cellspacing='0' cellpadding='0' style='margin-top:18px;'>{rows}"
        f"<tr><td style='padding:8px 0 2px;color:{MUTED};'>Shipping</td><td align='right' style='padding:8px 0 2px;color:{MUTED};'>{e(_rupees(order.get('shipping')))}</td></tr>"
        f"<tr><td style='padding:6px 0;font-size:17px;font-weight:700;color:{INK};'>Total paid</td>"
        f"<td align='right' style='padding:6px 0;font-size:17px;font-weight:700;color:{INK};'>{e(_rupees(order.get('total')))}</td></tr></table>"
        f"{_button('Follow your order', link)}"
        f"<div style='color:{MUTED};font-size:13px;margin-bottom:10px;'>To open it you will need your order number and the email address or phone number you used. "
        f"I will email you again as soon as it ships.</div>"
    )
    page = _frame("Order confirmed", "Thank you for your order", inner, f"Order {order['order_id']} is confirmed", CUSTOMER_FOOTER)
    return f"Your order {order['order_id']} is confirmed", text, page


def customer_order_confirmed(order: dict) -> dict:
    """The confirmation email, sent to the customer alone (used by the "send it again" button)."""
    subject, text, page = _confirmation_parts(order)
    return _customer_email(order, subject, text, page)


def order_placed(order: dict) -> dict:
    """Right after payment: you AND the customer are told at the same moment. Running them together matters,
    because the hosting service stops a request that takes too long, and a second email sent afterwards
    could be lost."""
    subject, text, page = _confirmation_parts(order)
    who = order.get("customer", {}).get("email")
    jobs = _owner_jobs(order)
    jobs["customer_email"] = lambda: _send_email(subject, text, page, from_name=SHOP, to=who)
    return _run_all(jobs)


def login_code(email: str, code: str) -> dict:
    """The one-time code for "find my orders"."""
    e = html.escape
    text = (f"Your code to see your orders is {code}.\n\nIt works for 10 minutes. "
            f"If you didn't ask for it, you can safely ignore this email.\n\n{SHOP}")
    inner = (
        f"<p style='margin:0 0 14px;'>Use this code to see your orders:</p>"
        f"<div style='background:{PALE};border-left:4px solid {LAVENDER};border-radius:6px 14px 14px 6px;padding:16px 20px;"
        f"font-size:34px;letter-spacing:8px;font-weight:700;color:{INK};'>{e(code)}</div>"
        f"<div style='color:{MUTED};font-size:13px;margin:14px 0 10px;'>It works for 10 minutes. "
        f"If you didn't ask for it, you can safely ignore this email.</div>"
    )
    page = _frame("Your orders", "Your code", inner, f"Your code is {code}",
                  "You are getting this because someone asked to see the orders for this email address on my website.")
    return _run_all({"email": lambda: _send_email(f"{code} is your code to see your orders", text, page, from_name=SHOP, to=email)})


def customer_update(order: dict, changes: dict) -> dict:
    """Sent when you change an order and tick "email the customer"."""
    e = html.escape
    c = order.get("customer", {})
    first = (c.get("name") or "there").split()[0]
    status = changes.get("fulfilment")
    expected = fulfilment.pretty(order.get("expected_delivery", ""))
    if status == "shipped":
        headline, lead = "Your order is on its way", "Good news, your order has been shipped."
    elif status == "delivered":
        headline, lead = "Your order has been delivered", "Your order is marked as delivered. I hope you love it!"
    elif status == "packed":
        headline, lead = "Your order is packed", "Your order is packed and ready to go."
    elif status == "cancelled":
        headline, lead = "Your order has been cancelled", "Your order has been cancelled. Any amount you paid will be refunded to your original payment method. See the refund policy on my website for timing."
    elif "expected_delivery" in changes:
        headline, lead = "New delivery date", "The expected delivery date of your order has changed."
    else:
        headline, lead = "An update on your order", "Here is an update on your order."

    note = (changes.get("note") or "").strip()
    show_date = status not in ("delivered", "cancelled")
    courier, number, url = order.get("courier", ""), order.get("tracking_number", ""), order.get("tracking_url", "")
    link = _track_link(order)

    text_lines = [f"Hi {first},", "", lead, "", f"Order number: {order['order_id']}"]
    if show_date:
        text_lines.append(f"Expected delivery: by {expected}")
    if courier:
        text_lines.append(f"Courier: {courier}")
    if number:
        text_lines.append(f"Tracking number: {number}")
    if url:
        text_lines.append(f"Track your parcel: {url}")
    if note:
        text_lines += ["", f"A note from me: {note}"]
    text_lines += ["", f"Follow your order: {link}", "", SHOP]
    text = "\n".join(text_lines)

    facts = [f"<div>Order number: <b>{e(order['order_id'])}</b></div>"]
    if show_date:
        facts.append(f"<div style='margin-top:6px;'>Expected delivery: <b>by {e(expected)}</b></div>")
    if courier:
        facts.append(f"<div style='margin-top:6px;'>Courier: <b>{e(courier)}</b></div>")
    if number:
        facts.append(f"<div style='margin-top:6px;'>Tracking number: <b>{e(number)}</b></div>")
    box = f"<div style='background:{PALE};border-left:4px solid {LAVENDER};border-radius:6px 14px 14px 6px;padding:14px 18px;color:{INK};'>{''.join(facts)}</div>"
    note_html = _section("A note from me", f"<div style='white-space:pre-wrap;'>{e(note)}</div>") if note else ""
    buttons = (_button("Track your parcel", url) if url else "") + _button("View your order", link)
    inner = f"<p style='margin:0 0 14px;'>Hi {e(first)}, {e(lead[0].lower() + lead[1:])}</p>{box}{note_html}{buttons}"
    page = _frame("Order update", headline, inner, f"{headline}: order {order['order_id']}", CUSTOMER_FOOTER)
    return _customer_email(order, f"{headline}: order {order['order_id']}", text, page)
