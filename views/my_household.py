"""Signed-in household address management."""
from html import escape
import re
from urllib.parse import urlencode
from threading import Lock
from uuid import uuid4

import streamlit as st

from modules import page_cache
from modules.authentication import require_permission
from modules.database import get_database, is_true
from modules.households import current_timestamp
from modules.schedule import patch
from views.meeting_schedule import CSS

_WRITE = Lock()


def skeleton(slot):
    with slot.container():
        st.html(CSS + STYLE + '<div class="sc-head"><small>ACCOUNT / MY HOUSEHOLD</small>'
                '<h1>My household</h1></div>')
        field = st.empty()
        field.html('<div class="mh-load" aria-busy="true">' +
                   '<div class="sc-line" style="height:228px;border-radius:20px"></div>'*2 + '</div>')
        return field


def _read(db, user):
    require_permission(user, "view_dashboard")
    email = str(st.user.get("email", "")).strip().casefold()
    if not email or st.user.get("email_verified") is not True:
        raise PermissionError("Please sign in again.")
    blocks = db.values_batch_get(["Users!A:I", "Households!A:H"])["valueRanges"]
    users, homes = [v.get("values", []) for v in blocks]
    if not homes or homes[0] != "household_id display_name primary_user_id can_host is_active created_at updated_at home_address".split():
        raise ValueError("Ask an administrator to complete the household address setup.")

    def directory(rows, key, required):
        if not rows or not set(required.split()).issubset(rows[0]):
            raise ValueError("Check the household and member worksheet headings.")
        result = {}
        for row in rows[1:]:
            record = dict(zip(rows[0], row))
            if not record.get(key):
                continue
            if record[key] in result:
                raise ValueError("Ask an administrator to check duplicate directory IDs.")
            record["is_active"] = is_true(record.get("is_active", False))
            result[record[key]] = record
        return result

    people = directory(users, "user_id", "user_id email role household_id is_active")
    houses = directory(homes, "household_id", "household_id display_name is_active")
    me = people.get(user["user_id"], {})
    if (not me.get("is_active") or me.get("role") not in ("Admin", "Editor", "Member")
            or str(me.get("email", "")).strip().casefold() != email):
        raise PermissionError("Your account has changed. Please sign in again.")
    hid = me.get("household_id")
    if not hid or not houses.get(hid, {}).get("is_active"):
        raise PermissionError("Ask an admin to link your account to an active household.")
    number = next(i for i, values in enumerate(homes[1:], 2) if values and values[0] == hid)
    address = str(houses[hid].get("home_address") or "").strip()
    members = sorted(
        [(uid == user["user_id"], str(person.get("first_name") or "Member"))
         for uid, person in people.items()
         if person["is_active"] and person.get("household_id") == hid],
        key=lambda pair: (not pair[0], pair[1].casefold()))
    return (hid, houses[hid]["display_name"], address, number,
            members, is_true(houses[hid].get("can_host", False)))


def _save(user, original, address):
    with _WRITE:
        db = get_database()
        current = _read(db, user)
        if current != original:
            raise ValueError("Your household details changed. Use Refresh before editing again.")
        sheet = db.worksheet("Households")
        change = patch(sheet, current[3], 6, [current_timestamp(), address])
        db.batch_update({"requests": [change]})
        page_cache.invalidate()



STYLE = """
<style>
.mh-load{display:grid;grid-template-columns:1fr 1fr;gap:1rem}
.st-key-mhProfile,.st-key-mhLocation{
 background:#fff;border:1px solid #dae7df;border-radius:20px;
 padding:clamp(18px,2.1vw,28px)!important;box-shadow:0 4px 16px #143d3006}
.st-key-mhProfile{background:linear-gradient(145deg,#103e34,#1b644f);border-color:transparent}
.mh-family,.mh-location{overflow-wrap:anywhere;line-height:1.45}
.mh-family{color:white}
.mh-family .mh-tag,.mh-location .mh-tag{font-size:12px;font-weight:750;
 letter-spacing:.12em;text-transform:uppercase;color:#507468}
.mh-family .mh-tag{color:#c0e3d5}
.mh-family .mh-name,.mh-location .mh-street{font-weight:730;letter-spacing:-.025em;
 font-size:clamp(21px,1.65vw,26px);line-height:1.25;margin:10px 0 6px}
.mh-family .mh-name{color:white}
.mh-family .mh-status{display:inline-flex;align-items:center;gap:7px;border-radius:30px;
 padding:5px 11px;font-size:13px;background:#ffffff18;color:white;margin:5px 0 18px}
.mh-status:before{content:"";background:#e7ce92;width:7px;height:7px;border-radius:50%}
.mh-person{display:flex;gap:11px;align-items:center;border-top:1px solid #ffffff29;
 padding:12px 0;color:white;font-size:16px;font-weight:600}
.mh-person:last-child{padding-bottom:0}
.mh-person .mh-initial{display:grid;place-items:center;flex:0 0 36px;height:36px;
 border-radius:50%;background:#e5f3ec;color:#154d40;font-size:14px}
.mh-person:nth-child(even) .mh-initial{background:#f6e5c0}
.mh-person .mh-you{margin-left:auto;font-size:13px;color:#c6e9dc;font-weight:500}
.mh-location .mh-street{color:#163e33}
.mh-location .mh-area{color:#456459;font-size:16px}
.mh-location a.mh-map{display:inline-flex;align-items:center;gap:7px;min-height:44px;
 color:#11684e!important;font-weight:650;font-size:14px;text-decoration:none;
 border-radius:9px;margin:4px 0 0 -8px;padding:0 8px}
.mh-location a.mh-map:hover{background:#edf6f1;text-decoration:underline}
.mh-location .mh-note{border-top:1px solid #e4ede7;padding-top:14px;
 margin-top:10px;color:#587167;font-size:14px}
.st-key-mhLocation button,.st-key-mhControls button{min-height:44px;border-radius:11px}
.st-key-mhControls button[kind*="secondary" i]{border:1px solid #ccdcd4!important}
.st-key-mhRemove button,.st-key-mhRemove button p{color:#9b4037!important}
@media(max-width:720px){.mh-load{grid-template-columns:1fr}
.st-key-mhGrid [data-testid="stHorizontalBlock"]:has(.st-key-mhProfile){flex-wrap:wrap!important}
.st-key-mhGrid [data-testid="stColumn"]{flex:1 1 100%!important;width:100%!important}}
@keyframes mh-spin{to{transform:rotate(360deg)}}
</style>"""

STATES = ("QLD", "NSW", "VIC", "ACT", "SA", "WA", "TAS", "NT")


def _parts(address):
    if not address:
        return "", "", "QLD", ""
    clean = re.sub(r",?\s+Australia$", "", address.strip(), flags=re.I)
    match = re.fullmatch(r"(.+),\s*([^,]+?)[,\s]+(QLD|NSW|VIC|ACT|SA|WA|TAS|NT)(?:[,\s]+([0-9]{4}))?", clean, re.I)
    if not match:
        return address, "", None, ""
    street, suburb, state, code = match.groups()
    return street.strip(), suburb.strip(), state.upper(), code or ""


def _family(name, members, hosting):
    rows = []
    for mine, first in members:
        tag = '<span class="mh-you">You</span>' if mine else ""
        rows.append(f'<div class="mh-person"><span class="mh-initial" aria-hidden="true">'
                    f'{escape(first[:1].upper())}</span>{escape(first)}{tag}</div>')
    status = "Available to host" if hosting else "Not volunteering to host"
    st.html(f'<div class="mh-family"><div class="mh-tag">Household</div>'
            f'<div class="mh-name">{escape(str(name))}</div>'
            f'<div class="mh-status">{status}</div>{"".join(rows)}</div>')


def _location(address):
    if address:
        street, suburb, state, code = _parts(address)
        area = " ".join(filter(None, (suburb, state, code)))
        url = "https://www.google.com/maps/search/?" + urlencode({"api": 1, "query": address})
        body = (f'<div class="mh-street">{escape(street)}</div>'
                f'<div class="mh-area">{escape(area)}</div>'
                f'<a class="mh-map" target="_blank" rel="noopener noreferrer" href="{escape(url)}">'
                'View on Google Maps <span aria-hidden="true">↗</span></a>'
                '<div class="mh-note">Signed-in members can see this address when you host.</div>')
    else:
        body = ('<div class="mh-street">Planning to host?</div>'
                '<div class="mh-area">Add your address so members can find you on meeting day.</div>'
                '<div class="mh-note">Optional · Shared with signed-in members when you host.</div>')
    st.html('<div class="mh-location"><div class="mh-tag">Home address</div>' + body + '</div>')


def _commit(user, original, value):
    # Style only the existing submit button while the database write is in flight.
    busy = st.empty()
    busy.html("""<style>
    .st-key-mhSubmit button{pointer-events:none;cursor:wait}
    .st-key-mhSubmit button::before{content:"";width:15px;height:15px;
    border:2px solid currentColor;border-right-color:transparent;border-radius:50%;
    animation:mh-spin .7s linear infinite}
    .st-key-mhControls{pointer-events:none}
    </style>""")
    try:
        _save(user, original, value)
    except (PermissionError, ValueError) as exc:
        st.warning(str(exc))
        return
    except Exception:
        st.error("Could not confirm the change. Close this window and refresh before retrying.")
        return
    finally:
        busy.empty()
    st.session_state["_home_notice"] = "Address saved" if value else "Address removed from the dashboard"
    st.rerun()


def _actions(label):
    with st.container(key="mhControls", horizontal=True, horizontal_alignment="right", gap="small"):
        if st.form_submit_button("Cancel"):
            st.rerun()
        with st.container(key="mhSubmit", width="content"):
            return st.form_submit_button(label, type="primary")


def _edit(user, original, token):
    street, suburb, state, postcode = _parts(original[2])
    st.caption("Signed-in members can see this address when you host.")
    if original[2] and state is None:
        st.caption("Check the existing address and move the suburb and state into their own fields.")
    with st.form("mhForm_" + token, border=False, enter_to_submit=False):
        street = st.text_input("Street address", street, placeholder="Unit, street number and name")
        suburb = st.text_input("Suburb", suburb, placeholder="Suburb")
        left, right = st.columns(2)
        state = left.selectbox("State", STATES, index=STATES.index(state) if state else None,
                               placeholder="Select state")
        postcode = right.text_input("Postcode (optional)", postcode, max_chars=4, placeholder="4 digits")
        save = _actions("Save address")
    if not save:
        return
    street, suburb, postcode = (" ".join(v.split()) for v in (street, suburb, postcode))
    if not street or not suburb or not state:
        st.warning("Enter your street, suburb and state.")
        return
    if postcode and not re.fullmatch(r"[0-9]{4}", postcode):
        st.warning("Enter a four-digit postcode or leave it blank.")
        return
    value = f"{street}, {suburb}, {state} {postcode}".strip()
    if len(value) > 250:
        st.warning("Use 250 characters or fewer.")
        return
    _commit(user, original, value)


@st.dialog("Remove home address?")
def _remove(user, original):
    st.write("This hides the address for everyone in your household and removes directions from the dashboard.")
    st.caption("The original membership request is kept.")
    with st.form("mhConfirmRemove", border=False, enter_to_submit=False):
        remove = _actions("Remove address")
    if remove:
        _commit(user, original, "")


@st.fragment
def _card(user, original):
    address = original[2]
    with st.container(key="mhLocation"):
        _location(address)
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            edit = st.button("Edit address" if address else "Add address", key="mhOpen",
                             icon=":material/edit:" if address else ":material/add:",
                             type="secondary" if address else "primary")
            remove = False
            if address:
                with st.container(key="mhRemove", width="content"):
                    remove = st.button("Remove", type="tertiary", key="mhDelete")
    if edit:
        st.dialog("Edit home address" if address else "Add home address")(_edit)(
            user, original, uuid4().hex)
    elif remove:
        _remove(user, original)


def render(user, slot, field=None):
    if field is None:
        field = skeleton(slot)
    try:
        original = _read(get_database(), user)
    except (PermissionError, ValueError) as exc:
        field.info(str(exc))
        return
    except Exception:
        field.error("Could not load your household. Please select Refresh.")
        return
    if "_home_notice" in st.session_state:
        st.toast(st.session_state.pop("_home_notice"), icon="✅")
    with field.container(), st.container(key="mhGrid"):
        family, location = st.columns(2, gap="medium")
        with family, st.container(key="mhProfile"):
            _family(original[1], original[4], original[5])
        with location:
            _card(user, original)
