"""Membership notifications. Log failures without exposing personal details."""
import json
import logging
import re
from contextlib import closing
from html import escape
from http.client import HTTPSConnection

import streamlit as st
from modules.database import is_true

SENDER = "Our Life Group <membership@dragonhotelandrestaurant.com.np>"
DEFAULT_APP_URL = "https://ourlifegroup.streamlit.app"
RESEND_HOST = "api.resend.com"
TIMEOUT = 15
log = logging.getLogger(__name__)


def _email_template(title, message, button, url):
    return f"""
    <!DOCTYPE html>
    <html><body style="margin:0;padding:24px 12px;background:#f4f7f5;font-family:Arial,sans-serif">
    <div style="max-width:540px;margin:0 auto;background:#fff;border:1px solid #e0ebe5;border-radius:18px;overflow:hidden">
      <div style="background:#185c4a;padding:26px 30px">
        <div style="color:#fff;font-size:22px;font-weight:700">Our Life Group</div>
        <div style="color:#d4e9df;font-size:14px;margin-top:6px">Growing together in faith</div>
      </div>
      <div style="padding:30px">
        <h2 style="margin:0 0 16px;color:#173d32;font-size:23px;line-height:1.4">{escape(title)}</h2>
        <p style="color:#456459;font-size:16px;line-height:1.7;margin:0 0 24px">{escape(message)}</p>
        <a href="{escape(url, quote=True)}" style="display:inline-block;background:#185c4a;color:#fff;padding:14px 24px;border-radius:10px;text-decoration:none;font-size:15px;font-weight:600">{escape(button)}</a>
        <div style="border-top:1px solid #e1ebe4;margin-top:30px;padding-top:18px;color:#71877d;font-size:13px;line-height:1.6">Our Life Group<br>Brisbane, Australia</div>
      </div>
    </div></body></html>
    """


def _send(recipient, token, title, message, button, path):
    try:
        config = st.secrets["resend"]
        key = str(config.get("api_key") or "").strip()
        recipient = str(recipient or "").strip().lower()
        if not key or "@" not in recipient:
            log.warning("%s email missing API key or valid recipient", title)
            return False
        url = str(config.get("app_url") or DEFAULT_APP_URL).strip().rstrip("/") + path
        body = {
            "from": SENDER, "to": [recipient],
            "subject": f"{title} · Our Life Group",
            "text": f"{message}\n\n{button}\n{url}",
            "html": _email_template(title, message, button, url),
        }
        headers = {
            "Authorization": f"Bearer {key}", "Content-Type": "application/json",
            "User-Agent": "OurLifeGroup/1.0", "Idempotency-Key": str(token),
        }
        with closing(HTTPSConnection(RESEND_HOST, timeout=TIMEOUT)) as conn:
            conn.request("POST", "/emails", body=json.dumps(body).encode(), headers=headers)
            response = conn.getresponse()
            status = response.status
            raw = response.read()
        try:
            result = json.loads(raw)
        except ValueError:
            result = {}
        if not isinstance(result, dict):
            result = {}
        if 200 <= status < 300 and result.get("id"):
            return True
        code = str(result.get("name", "unconfirmed"))
        if not re.fullmatch(r"[a-zA-Z_]{1,64}", code):
            code = "unconfirmed"
        log.warning("%s email unconfirmed (Resend HTTP %s, %s)", title, status, code)
    except Exception as exc:
        log.warning("%s email unconfirmed (%s)", title, type(exc).__name__)
    return False


def notify(db, request_id):
    sent = False
    seen = set()
    try:
        rows = db.worksheet("Users").get("A1:F")
        for values in rows[1:]:
            user = dict(zip(rows[0], values))
            email = str(user.get("email") or "").strip().lower()
            if (user.get("role") == "Admin" and is_true(user.get("is_active", ""))
                    and email and email not in seen and user.get("user_id")):
                seen.add(email)
                if _send(
                    email, f"membership-{request_id}-{user['user_id']}",
                    "New membership request",
                    "A new membership request has been submitted to Our Life Group. "
                    "Please review the request and approve or reject the application.",
                    "Review membership requests", "/?page=requests",
                ):
                    sent = True
        if not seen:
            log.warning("No active administrator email found")
    except Exception as exc:
        log.warning("Admin notification failed (%s)", type(exc).__name__)
    return sent


def approved(email, request_id):
    if not request_id:
        log.warning("Membership approval email missing request ID")
        return False
    return _send(
        email, f"approved-{request_id}", "Your membership is approved",
        "Welcome to Our Life Group! Your membership request has been approved. "
        "You can now sign in using the same Google account you used to request membership. "
        "We look forward to seeing you at our next gathering.",
        "Open Our Life Group", "/",
    )
