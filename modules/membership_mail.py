"""Resend notifications. Never include invitations or home addresses."""
import json
import logging
from html import escape
from http.client import HTTPSConnection
import streamlit as st
from modules.database import is_true

SENDER = "Our Life Group <membership@dragonhotelandrestaurant.com.np>"
log = logging.getLogger(__name__)


def _send(recipient, token, title, message, button, path):
    conn = None
    try:
        config = st.secrets["resend"]
        url = config.get("app_url", "https://ourlifegroup.streamlit.app").rstrip("/") + path
        body = {
            "from": SENDER, "to": [recipient], "subject": title + " · Our Life Group",
            "text": f"{message}\n\n{button}\n{url}",
            "html": f'<div style="max-width:520px;margin:auto;padding:24px;font:16px/1.6 Arial;color:#174637">'
                    f'<b>Our Life Group</b><h2>{escape(title)}</h2><p>{escape(message)}</p>'
                    f'<a href="{escape(url,quote=True)}" style="display:inline-block;color:white;background:#185c4a;'
                    f'padding:12px 18px;border-radius:10px;text-decoration:none">{escape(button)}</a></div>'
        }
        conn = HTTPSConnection("api.resend.com", timeout=8)
        conn.request("POST", "/emails", body=json.dumps(body).encode(), headers={
            "Authorization":"Bearer " + config["api_key"], "Content-Type":"application/json",
            "User-Agent":"OurLifeGroup/1.0", "Idempotency-Key":token})
        response = conn.getresponse()
        response.read()
        if 200 <= response.status < 300:
            return True
        log.warning("Resend rejected membership notification (HTTP %s)", response.status)
    except Exception as exc:
        log.warning("Membership notification failed (%s)", type(exc).__name__)
    finally:
        if conn:
            conn.close()
    return False


def notify(db, request_id):
    sent = False
    try:
        rows = db.worksheet("Users").get("A1:F")
        seen = set()
        for values in rows[1:]:
            u = dict(zip(rows[0], values))
            email = u.get("email","").strip().lower()
            if (u.get("role")=="Admin" and is_true(u.get("is_active",""))
                    and email and email not in seen and u.get("user_id")):
                seen.add(email)
                if _send(email, f"membership-{request_id}-{u['user_id']}",
                         "New membership request", "A new membership request is ready for review.",
                         "Review membership requests", "/?page=requests"):
                    sent = True
    except Exception as exc:
        log.warning("Admin notification failed (%s)", type(exc).__name__)
    return sent


def approved(email, request_id):
    return _send(email, "approved-"+request_id, "Your membership is approved",
                 "Welcome to Our Life Group! Sign in with the Google account you used to apply to see your next meeting.",
                 "Open Our Life Group", "/")
