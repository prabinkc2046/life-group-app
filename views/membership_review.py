"""Membership requests for Life Group administrators."""
from collections import Counter
from datetime import datetime
from html import escape
from uuid import uuid4
from zoneinfo import ZoneInfo

import streamlit as st
from modules import page_cache
from modules.authentication import require_permission
from modules.membership_review import queue, decide, match_member, home_key
from views.meeting_schedule import CSS

STYLE = CSS + """
<style>
.mi-top,.mi-person,.mi-head{display:flex;align-items:center;gap:12px;color:#163d33}
.mi-top{justify-content:space-between;margin:4px 0 0;font-size:15px}
.mi-top small,.mi-muted{color:#60776e;font-size:14px;line-height:1.45}
.mi-top b{background:#e5f1eb;color:#165642;padding:6px 13px;border-radius:24px}
[class*="st-key-miRow_"]{background:white;border:1px solid #dbe7df;border-radius:17px;
padding:17px 20px!important;box-shadow:0 3px 12px #193d3105}
[class*="st-key-miRow_"]:hover{border-color:#95b9aa}
.mi-person{overflow-wrap:anywhere;line-height:1.4}
.mi-face{display:grid;place-items:center;border-radius:50%;flex:0 0 44px;height:44px;
background:#e5f2ec;color:#175946;font-size:18px;font-weight:700}
.mi-head{flex-wrap:wrap;gap:4px 12px;font-size:18px;font-weight:730}
.mi-head time{font-size:12px;font-weight:450;color:#65786f}
.mi-house{margin-top:6px;font-size:14px;color:#264d42}
.mi-status{font-size:12px;border-radius:20px;padding:4px 9px;background:#eaf4ed;color:#216048;
display:inline-block;font-weight:650;margin-left:6px}
.mi-check{background:#fff2d8;color:#865419}
.mi-note,.mi-empty{background:#eff6f2;border-radius:14px;color:#174c3d;padding:15px 17px;
overflow-wrap:anywhere;line-height:1.5;font-size:15px}
.mi-empty{text-align:center;padding:38px 18px}
.mi-empty strong{font-size:20px}
.mi-empty div{font-size:15px;margin-top:5px}
.st-key-miActions{position:sticky;bottom:0;z-index:4;background:white;border-top:1px solid #e1ebe5;
padding:12px 0 max(6px,env(safe-area-inset-bottom))!important}
.st-key-miActions button,[class*="st-key-miOpen_"] button{min-height:44px;border-radius:11px}
.st-key-miReject button,.st-key-miReject button p{color:#9e392e!important}
.st-key-miDanger button{background:#a5372c!important;border-color:#a5372c!important}
@keyframes mi-spin{to{transform:rotate(360deg)}}
@media(max-width:680px){
[class*="st-key-miRow_"]{padding:14px!important}
.mi-person{align-items:flex-start;gap:10px}
.mi-face{height:36px;flex-basis:36px;font-size:15px}
.mi-status{display:table;margin:6px 0 0}
.mi-head{font-size:16px}
.st-key-miActions button{padding:6px 11px!important}
}
</style>"""


def skeleton(slot):
    with slot.container():
        st.html(STYLE + '<div class="sc-head"><small>ADMINISTRATION / MEMBERSHIP</small>'
                '<h1>Membership requests</h1></div>')
        field = st.empty()
        field.html('<div aria-busy="true">' +
                   '<div class="sc-line" style="height:98px;border-radius:16px;margin:14px 0"></div>'*2 +
                   '</div>')
        return field


def _date(row):
    try:
        dt = datetime.fromisoformat(row["submitted_at"])
        zone = ZoneInfo("Australia/Brisbane")
        return (dt if dt.tzinfo else dt.replace(tzinfo=zone)).astimezone(zone)
    except (TypeError, ValueError, KeyError):
        return None


def _person(row, badge=""):
    first = row["first_name"]
    dt = _date(row)
    stamp = dt.strftime("%d %b %Y") if dt else ""
    st.html(f"""<div class="mi-person">
    <div class="mi-face" aria-hidden="true">{escape(first[:1].upper())}</div>
    <div style="min-width:0"><div class="mi-head">{escape(first)}<time>{stamp}</time></div>
    <div class="mi-muted">{escape(row['email'])}</div>
    <div class="mi-house">Requested · <b>{escape(row['household_name'])}</b> {badge}</div>
    </div></div>""")


def _choices(homes, requested):
    counts = Counter(home_key(h["display_name"]) for h in homes.values())
    ids = sorted((hid for hid, h in homes.items() if counts[home_key(h["display_name"])] == 1),
                 key=lambda hid: homes[hid]["display_name"].casefold())
    exact = next((hid for hid in ids if home_key(homes[hid]["display_name"]) == home_key(requested)), None)
    return ids, exact


def _options(row, homes, people, token):
    requested = row["household_name"]
    ids, exact = _choices(homes, requested)
    create = "__new__"
    options = ids + [create]
    selected = st.selectbox(
        "Household", options, index=ids.index(exact) if exact else (None if homes else 0),
        format_func=lambda h: "＋ Create a new household" if h == create else homes[h]["display_name"],
        placeholder="Choose a household or create one", key=token+"home",
    )
    if len(ids) < len(homes):
        st.caption("Households with identical names are hidden. Rename them in Households & Members first.")
    if selected is None:
        st.caption("Check the household before approving. The requested name has no unique match.")
        return None
    new = selected == create
    home = None if new else homes[selected]
    if new:
        name = st.text_input("New household name", requested, key=token+"new").strip()
        if not name or any(home_key(h["display_name"]) == home_key(name) for h in homes.values()):
            st.warning("Enter a unique name or select the existing household above.")
            return None
    else:
        name = home["display_name"]

    first = row["first_name"].strip()
    if st.toggle("Correct first name", key=token+"correct"):
        first = st.text_input("First name", first, key=token+"first").strip()
    if not first:
        return None
    if any(p["email"].strip().casefold() == row["email"].strip().casefold() for p in people.values()):
        st.warning("This Google account is already in the directory. Check Households & Members.")
        return None
    link = None
    if home:
        try:
            link = match_member(people, selected, first)
        except ValueError as exc:
            st.warning(str(exc))
            return None
        if not link:
            candidates = [p for p in people.values() if p["household_id"] == selected
                          and p["is_active"] and p["role"] == "Member" and not p["email"].strip()]
            if candidates:
                st.caption("These members have no sign-in email. Is the applicant one of them?")
                by_id = {p["user_id"]:p for p in candidates}
                choice = st.selectbox("Member", list(by_id)+[create], index=None,
                    placeholder="Choose a person or add a new member",
                    format_func=lambda k: f"Add {first} as a new member" if k == create else by_id[k]["first_name"],
                    key=f"{token}_{selected}_{first}_person")
                if not choice:
                    return None
                if choice != create:
                    first = by_id[choice]["first_name"]
                    try:
                        link = match_member(people, selected, first)
                    except ValueError as exc:
                        st.warning(str(exc))
                        return None
    if link:
        st.html(f'<div class="mi-note">Link this Google account to <b>{escape(link["first_name"])}</b>'
                f' in <b>{escape(name)}</b>. Their permissions stay the same.</div>')
        if not st.checkbox("I’ve verified this email belongs to this member.",
                           key=token+"verify"+link["user_id"]):
            return None
        return dict(first=first, household=home, link=link)

    with st.expander("Access & attendance"):
        role = st.selectbox("Role", ["Member", "Editor", "Admin"], key=token+"role")
        family = st.checkbox("Can reply for the household", key=token+"family")
    elevated = False
    if role != "Member":
        power = "manage members and settings" if role == "Admin" else "edit meetings, worship and studies"
        elevated = st.checkbox(f"Allow {first} to {power}", key=f"{token}_{role}_{selected}_{first}")
    who = escape(first)
    where = escape(name)
    summary = (f'Create <b>{where}</b> with <b>{who}</b> as primary contact. Hosting stays off.'
               if new else f'Add <b>{who}</b> to <b>{where}</b> as a new member.')
    access = role + (" · Can reply for the household" if family else "")
    st.html(f'<div class="mi-note">{summary}<br><b>Access</b> · {access}</div>')
    if role != "Member" and not elevated:
        return None
    return dict(first=first, household=home, new_name=name if new else "",
                role=role, elevated=elevated, family=family)


def _commit(user, row, options, reject):
    busy = st.empty()
    busy.html("""<style>
    .st-key-miActions{pointer-events:none}
    .st-key-miSubmit button::before,.st-key-miDanger button::before{
      content:"";width:14px;height:14px;border:2px solid currentColor;border-right-color:transparent;
      border-radius:50%;animation:mi-spin .7s linear infinite}
    </style>""")
    try:
        mailed = decide(user, row, "Rejected" if reject else "Approved", **options)
    except (PermissionError, ValueError) as exc:
        st.error(str(exc))
        return
    except Exception:
        st.error("Could not confirm the save. Close this window and refresh before trying again.")
        return
    finally:
        busy.empty()
    page_cache.clear()
    name = row["first_name"]
    if reject:
        text = f"Request from {name} rejected. No account was created."
    elif not mailed:
        text = f"{name} was approved. Email unconfirmed. Please let them know they can sign in."
    else:
        text = f"{name} was approved. Approval email accepted for sending."
    st.session_state["_miResult"] = (user["user_id"], text, not reject and not mailed)
    st.session_state["_miToast"] = True
    st.rerun()


@st.dialog("Review request")
def _review(user, row, homes, people, token):
    _person(row)
    reject = st.session_state.get("_miReject") == token
    if reject:
        st.warning("Reject this request? No account or household will be created.")
        with st.container(horizontal=True, horizontal_alignment="right", key="miActions"):
            st.button("Back", on_click=st.session_state.pop, args=("_miReject", None))
            with st.container(key="miDanger", width="content"):
                confirm = st.button("Reject request", type="primary")
        if confirm:
            _commit(user, row, {}, True)
        return
    if row.get("home_address"):
        with st.expander("Submitted home address"):
            st.text(row["home_address"])
            st.caption("Approval fills an empty address and keeps any existing one.")
    options = _options(row, homes, people, token)
    with st.container(horizontal=True, vertical_alignment="center", key="miActions", gap="small"):
        with st.container(key="miReject", width="content"):
            st.button("Reject", type="tertiary", on_click=st.session_state.update,
                      args=({"_miReject": token},))
        with st.container(horizontal=True, horizontal_alignment="right", gap="small"):
            if st.button("Cancel"):
                st.rerun()
            with st.container(key="miSubmit", width="content"):
                approve = st.button("Approve", type="primary", disabled=options is None)
    if approve and options is not None:
        _commit(user, row, options, False)


@st.fragment
def _inbox(user, pending, homes, people):
    if not pending:
        st.html('<div class="mi-empty"><strong>All caught up</strong>'
                '<div>No membership requests are waiting for review.</div></div>')
        return
    st.html(f'<div class="mi-top"><b>{len(pending)} pending</b><small>Oldest first</small></div>')
    query = ""
    if len(pending) > 5:
        query = st.text_input("Search requests", placeholder="Search names, households or emails",
                              label_visibility="collapsed", key="miSearch").strip().casefold()
    rows = sorted(pending.values(), key=lambda r: _date(r) or datetime.max.replace(tzinfo=ZoneInfo("UTC")))
    visible = [r for r in rows if query in " ".join(r[k] for k in
               ("first_name","email","household_name")).casefold()]
    if not visible:
        st.caption("No requests match your search.")
    for row in visible:
        rid = row["request_id"]
        _, exact = _choices(homes, row["household_name"])
        badge = ('<span class="mi-status">Household found</span>' if exact else
                 '<span class="mi-status mi-check">Choose household</span>')
        with st.container(key="miRow_"+rid):
            info, action = st.columns([4,1], vertical_alignment="center")
            with info:
                _person(row, badge)
            with action:
                if st.button("Review", key="miOpen_"+rid, width="stretch", type="primary"):
                    _review(user, row, homes, people, uuid4().hex)


@st.fragment
def _notice(user_id):
    result = st.session_state.get("_miResult")
    if not result or result[0] != user_id:
        return
    _, text, warning = result
    icon = "⚠️" if warning else "✅"
    if st.session_state.pop("_miToast", False):
        st.toast(text, icon=icon, duration="long")
    with st.container(horizontal=True, vertical_alignment="center"):
        (st.warning if warning else st.success)(text, icon=icon)
        st.button("Dismiss", key="miDismiss", type="tertiary",
                  on_click=st.session_state.pop, args=("_miResult", None))


def render(user, slot, field=None):
    require_permission(user, "manage_members")
    if field is None:
        field = skeleton(slot)
    with field.container():
        _notice(user["user_id"])
        loading = st.empty()
        loading.html('<div class="sc-line" style="height:98px;border-radius:16px"></div>'*2)
        try:
            state = queue(user, directory=True)
        except Exception:
            loading.error("Could not refresh requests. Check administrator access and refresh.")
            return
        with loading.container():
            _inbox(user, *state)
