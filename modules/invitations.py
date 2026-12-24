"""One shared invitation per group. Keep the sheet in append order."""
from collections import deque
from datetime import datetime, timedelta
from hashlib import pbkdf2_hmac
from hmac import compare_digest
from secrets import choice, token_bytes, token_hex
from threading import RLock
from time import monotonic
from zoneinfo import ZoneInfo

import streamlit as st
from modules.database import get_database, get_user_by_email, is_true

TAB = "Invitation_Codes"
HEAD = "code_id code_hash is_active created_by created_at expires_at revoked_by revoked_at".split()
ZONE = ZoneInfo("Australia/Brisbane")
ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
LOCK = RLock()
_attempts = {}


def _email():
    if not st.user.is_logged_in or st.user.get("email_verified") is not True:
        raise PermissionError("Sign in with a verified Google account.")
    email = str(st.user.get("email") or "").strip().lower()
    if not email:
        raise PermissionError("A verified email is required.")
    return email


def _admin():
    account = get_user_by_email(_email()) or {}
    if not (account.get("role") == "Admin" and is_true(account.get("is_active"))
            and account.get("user_id")):
        raise PermissionError("Only an active administrator can manage invitations.")
    return str(account["user_id"])


def _read(db):
    rows = db.values_batch_get([TAB+"!A:H"])["valueRanges"][0].get("values", [])
    if not rows or rows[0] != HEAD:
        raise ValueError("Check Invitation_Codes or run the membership setup.")
    records = []
    for index, row in enumerate(rows[1:], 1):
        if not row:
            continue
        if len(row) < 6 or not row[0]:
            raise ValueError("Check the invitation history.")
        records.append((index, list(row) + [""] * (8-len(row))))
    return records


def _active(row):
    return is_true(row[2]) and not row[6] and not row[7]


def _valid(row):
    if not _active(row):
        return False
    start, end = (datetime.fromisoformat(v) for v in row[4:6])
    return start <= datetime.now(ZONE) < end


def _digest(code, salt):
    return pbkdf2_hmac("sha256", code.encode(), salt, 600000).hex()


def validate_code(value):
    """Return only the current code ID, never grant membership or a role."""
    email = _email()
    with LOCK:
        now = monotonic()
        for key in list(_attempts):
            if now - _attempts[key][-1] >= 900:
                del _attempts[key]
        history = _attempts.setdefault(email, deque())
        while history and now - history[0] >= 900:
            history.popleft()
        if len(history) >= 5:
            raise ValueError("Too many attempts. Wait 15 minutes before trying again.")
        history.append(now)
        code = str(value).strip().upper().replace("-", "").replace(" ", "")
        if len(code) == 14 and code.startswith("LG") and all(c in ALPHABET for c in code[2:]):
            rows = _read(get_database())
            if rows and _valid(rows[-1][1]):
                row = rows[-1][1]
                algorithm, rounds, salt, expected = row[1].split("$")
                if (algorithm == "pbkdf2_sha256" and rounds == "600000"
                        and compare_digest(_digest(code, bytes.fromhex(salt)), expected)
                        and _valid(row)):
                    del _attempts[email]
                    return row[0]
        raise ValueError("Invalid or expired invitation code.")


def _cells(values):
    return {"values": [{"userEnteredValue": {"boolValue": v} if isinstance(v, bool)
                         else {"stringValue": str(v)}} for v in values]}


def change_code(expected_id, days=None):
    """Pass None to revoke. Rotate and revoke in a single Sheets batch."""
    if days not in (None, 1, 7, 14, 30):
        raise ValueError("Select a supported duration.")
    with LOCK:
        actor = _admin()
        db = get_database()
        rows = _read(db)
        if (rows[-1][1][0] if rows else "") != expected_id:
            raise ValueError("Another admin changed the invitation. Reopen this panel.")
        sid = db.worksheet(TAB).id
        stamp = datetime.now(ZONE).replace(microsecond=0)
        requests = []
        for index, row in rows:
            if _active(row):
                for col, values in [(2, [False]), (6, [actor, stamp.isoformat()])]:
                    requests.append({"updateCells": {
                        "start": {"sheetId": sid, "rowIndex": index, "columnIndex": col},
                        "rows": [_cells(values)], "fields": "userEnteredValue"}})
        display = None
        if days:
            display = "LG-" + "-".join("".join(choice(ALPHABET) for _ in range(4))
                                       for _ in range(3))
            salt = token_bytes(16)
            digest = _digest(display.replace("-", ""), salt)
            encoded = f"pbkdf2_sha256$600000${salt.hex()}${digest}"
            row = [token_hex(16), encoded, True, actor, stamp.isoformat(),
                   (stamp + timedelta(days=days)).isoformat(), "", ""]
            requests.append({"appendCells": {"sheetId": sid, "rows": [_cells(row)],
                                             "fields": "userEnteredValue"}})
        if requests:
            db.batch_update({"requests": requests})
        return display

_STYLE = """
<style>
.inv-status{background:linear-gradient(120deg,#113e34,#216851);padding:20px;border-radius:18px;text-align:center}
.inv-status.off{background:#f3f7f2;border:1px solid #dce7df}
.inv-status small{display:inline-block;font:700 11px system-ui;letter-spacing:.13em;border-radius:20px;
 padding:4px 12px;background:#ffdd98;color:#4d3705}
.inv-status.off small{background:#e2eae4;color:#48604f}
.inv-status strong{display:block;font:700 22px/1.35 system-ui;color:white;margin:10px 0 4px}
.inv-status div{font:14px/1.55 system-ui;color:#e3f3ea}
.inv-status.off strong{color:#163f34}.inv-status.off div{color:#536e61}
.inv-note{color:#496357;background:#fbf6e9;border-radius:12px;padding:10px 13px;font:13px/1.55 system-ui;text-align:center}
.inv-skel{border-radius:14px;margin-bottom:12px;background:linear-gradient(100deg,#e3ede6 25%,#f6faf7 45%,#e3ede6 65%);
 background-size:220%;animation:inviteLoad 1.3s linear infinite}

/* Validity choices as tappable pills */
.st-key-invDuration [role=radiogroup]{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:7px;width:100%}
.st-key-invDuration [role=radiogroup] label{justify-content:center;margin:0!important;padding:10px 4px;
 border:1px solid #d5e3da;border-radius:12px;background:white;cursor:pointer}
.st-key-invDuration [role=radiogroup] label:has(input:checked){background:#e4f0e9;border:2px solid #185c4a}
.st-key-invDuration [role=radiogroup] label:focus-within{outline:2px solid #c69b57}
.st-key-invDuration [role=radiogroup] label>div:first-child:has(input){position:absolute;opacity:0;width:1px}
.st-key-invDuration [data-testid=stRadioOption]>span:has(input)+div>div:first-child:not([data-testid]){display:none}

.st-key-invitePanel .stButton button{min-height:48px!important;border-radius:12px!important;transform:none!important}
.st-key-invitePanel .stButton button[kind=primary]{background:#185c4a!important;
 color:white!important;border-color:#185c4a!important}
.st-key-invitePanel [class*="st-key-invRevoke"] button{background:#fff7f4!important;
 color:#95392b!important;border-color:#eed3cc!important}
.st-key-invitePanel .stButton button:disabled{cursor:default}
.st-key-invitePanel [class*="st-key-invWaiting"] button,
.st-key-invitePanel .st-key-invRevokeWaiting button{opacity:.5!important}
.st-key-invitePanel [class*="st-key-invBusy"] button{opacity:1!important}
.st-key-invitePanel [data-testid="stCode"] code{font:700 clamp(18px,5.5vw,26px)/1.8 ui-monospace,monospace;letter-spacing:.06em}
.st-key-invitePanel [data-testid="stCode"] pre{border:2px dashed #185c4a;border-radius:14px;background:#f6faf7}
.st-key-invitePanel [class*="st-key-invBusy"] button:before{content:"";display:inline-block;
 width:15px;height:15px;border-radius:50%;border:2px solid currentColor;
 border-right-color:transparent;animation:inviteTurn .75s linear infinite;margin-right:6px}
@keyframes inviteTurn{to{transform:rotate(360deg)}}
@keyframes inviteLoad{to{background-position:-220%}}
@media(prefers-reduced-motion:reduce){.inv-skel,.st-key-invitePanel [class*="st-key-invBusy"] button:before{animation:none}}
</style>"""


def _banner(tag, title, detail, live=True):
    # All values are internal labels or formatted dates.
    tone = "" if live else " off"
    st.html(f'<div class="inv-status{tone}"><small>{tag}</small><strong>{title}</strong>'
            f'<div>{detail}</div></div>')


# Close through the native dialog control without rerunning the whole dashboard.
_close = st.components.v2.component("lifegroup.invitation_close", isolate_styles=False,
    html='<button type="button" style="width:100%;min-height:46px;background:white;color:#185c4a;border:1px solid #cadcd2;border-radius:12px;font:600 15px system-ui;cursor:pointer"></button>',
    js="""export default function({parentElement,data}) {
      const b=parentElement.querySelector('button');
      b.textContent=data;
      b.onclick=()=> {
        const close=b.closest('[data-testid="stDialog"]')?.querySelector('button[aria-label="Close"]');
        if(close) close.click();
        else b.textContent='Use the × above to close';
      };
    }""")


def manage():
    # A fresh state per opening. Only the identifier and expiry are retained.
    _dialog({})


@st.dialog("Invitation code")
def _dialog(state):
    st.html(_STYLE)
    with st.container(key="invitePanel"):
        loading = st.empty()
        if "id" not in state:
            loading.html('<div aria-busy="true" aria-label="Checking invitation">'
                         '<div class="inv-skel" style="height:122px"></div>'
                         '<div class="inv-skel" style="height:46px"></div>'
                         '<div class="inv-skel" style="height:48px"></div></div>')
            try:
                _admin()
                rows = _read(get_database())
                current = rows[-1][1] if rows else None
                live = bool(current and _valid(current))
                state.update(id=current[0] if current else "",
                             expiry=datetime.fromisoformat(current[5]).astimezone(ZONE) if live else None)
            except Exception:
                loading.error("Could not check the invitation. Check admin access and reopen this window.")
                return
            loading.empty()

        if state.get("finished"):
            st.rerun()
        expiry = state["expiry"]
        live = bool(expiry and expiry > datetime.now(ZONE))
        revoked = state.get("revoked", False)
        body = st.empty()
        footer = st.empty()
        with body.container():
            if live:
                left = (expiry - datetime.now(ZONE)).days
                remaining = "Less than a day left" if left < 1 else f"{left} day{'s' if left > 1 else ''} left"
                _banner("● ACTIVE", "Invitations are open",
                        f"{remaining}<br>Expires {expiry:%d %b %Y at %I:%M %p} · Brisbane time")
            elif revoked:
                _banner("REVOKED", "Code revoked",
                        "The old code no longer works. Create another code or leave invitations closed.", False)
            else:
                _banner("INACTIVE", "Invitations are closed",
                        "Generate a code to share privately with your group on WhatsApp.", False)
            days = st.radio("New code validity", [1, 7, 14, 30], index=1, horizontal=True,
                            format_func=lambda d: "1 day" if d == 1 else f"{d} days",
                            key="invDuration")
            note = ("Replacing or revoking this code stops it immediately. Pending requests are kept."
                    if live else "Everyone who applies still needs approval from an administrator.")
            st.html(f'<div class="inv-note">{note}</div>')
            primary = "Replace code" if live else "Create another code" if revoked else "Generate code"
            first, second = st.empty(), st.empty()
            issue = first.button(primary, type="primary", width="stretch", key="invIssue_"+primary,
                                 icon=":material/autorenew:" if live else ":material/key:")
            other = False
            if live:
                other = second.button("Revoke code", width="stretch", key="invRevokeAction",
                                      icon=":material/block:")
            else:
                with second.container():
                    _close(data="Cancel", key="invCancel", height=48)
            if not (issue or other):
                return
            busy = "Replacing…" if issue and live else "Generating…" if issue else "Revoking…"
            with (first if issue else second).container(key="invBusyAction"):
                st.button(busy, type="primary" if issue else "secondary", disabled=True, width="stretch")
            with (second if issue else first).container():
                st.button(("Revoke code" if live else "Cancel") if issue else primary,
                          type="secondary" if issue else "primary", disabled=True, width="stretch",
                          key="invRevokeWaiting" if issue and live else "invWaiting")
        try:
            code = change_code(state["id"], days if issue else None)
        except Exception:
            code = False
        finally:
            # Streamlit can retain trailing children when the result is shorter.
            first.empty()
            second.empty()
        if code is False:
            body.error("Change unconfirmed. Close and reopen this window to check the current code before retrying.")
            return
        if not issue:
            state.update(revoked=True, expiry=None)
            st.rerun(scope="fragment")
        state["finished"] = True
        with body.container():
            duration = "1 day" if days == 1 else f"{days} days"
            _banner("● ACTIVE", "Your code is ready", f"Valid for {duration}. Copy it before closing this window.")
            st.code(code, language=None)
            st.caption("Tap the copy icon, then share privately in WhatsApp. This code cannot be displayed again.")
        with footer.container():
            _close(data="Done", key="invDone", height=48)