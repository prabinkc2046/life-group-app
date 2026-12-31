"""Membership inbox for Life Group administrators."""
from collections import Counter
from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo
import streamlit as st
from modules.authentication import require_permission
from modules.membership_review import queue, decide, match_member, home_key
from modules import page_cache
from views.meeting_schedule import CSS

STYLE = CSS + """
<style>
.rq-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.rq-stats .sc-stat{padding:15px 18px;height:96px;min-width:0;border-radius:16px}
.rq-stats .sc-stat b{font:720 29px/1.5 system-ui}
.rq-stats .sc-stat:last-child{background:#fff9ed;border-color:#ead8b3;color:#795421}
.rq-stats .sc-stat:last-child b{color:#85591b}
.rq-top,.rq-meta{display:flex;align-items:center;gap:9px;flex-wrap:wrap}
.rq-top{justify-content:space-between;color:#174637;font:700 19px system-ui;margin-top:6px}
.rq-top small,.rq-mail{color:#587066;font:14px/1.5 system-ui}
.rq-body{display:grid;grid-template-columns:58px minmax(0,1fr);gap:14px;align-items:start}
.rq-date{border-radius:13px;background:#e3f0e8;color:#195844;text-align:center;padding:9px 0;font:700 12px system-ui;letter-spacing:.07em}
.rq-date b{display:block;font:700 24px/1.25 system-ui;color:inherit}
.rq-name{font:700 19px/1.35 system-ui;color:#163e33;overflow-wrap:anywhere}
.rq-mail{overflow-wrap:anywhere;margin:2px 0 12px}
.rq-chip{font:650 12px/1.5 system-ui;color:#176044;background:#e6f4ea;padding:3px 10px;border-radius:24px}
.rq-chip.check{background:#fff0cd;color:#785014}
.rq-grid{display:grid;grid-template-columns:1.3fr 1fr;gap:8px}
.rq-cell{border-radius:11px;padding:9px 12px;background:#f5f7f4;font:600 14px/1.45 system-ui;color:#1e4237;overflow-wrap:anywhere}
.rq-cell small{display:block;color:#63776e;font:500 12px/1.6 system-ui}
.rq-cell.check{border:1px dashed #dfb761;background:#fffbf2}
.rq-cell.found{background:#eaf5ee;border:1px solid #c4dfcd}
.st-key-reviewQueue [class*="st-key-reviewCard_"]{background:white;border-radius:17px;border:1px solid #dae5de;padding:17px;box-shadow:0 3px 9px #173b3205}
.st-key-reviewQueue [class*="st-key-reviewCard_"]:has(.rq-open){border-color:#75a68d;box-shadow:0 5px 20px #185c4a0b}
.st-key-reviewQueue [class*="st-key-openReq"] button{background:#e7f1e9!important;color:#185c4a!important;border:1px solid #cfe1d5!important;border-radius:11px!important;min-height:43px;transform:none!important}
.st-key-reviewQueue [role=radiogroup]{display:flex;flex-flow:row wrap;gap:8px}
.st-key-reviewQueue [role=radiogroup] label{background:white;border:1px solid #d9e6de;border-radius:24px;padding:8px 14px;margin:0!important;cursor:pointer}
.st-key-reviewQueue [role=radiogroup] label:has(input:checked){background:#e5f1e9;border-color:#185c4a}
.st-key-reviewQueue [role=radiogroup] label:focus-within{outline:2px solid #cb9a45}
.st-key-reviewQueue [role=radiogroup] label>div:first-child:has(input){position:absolute;opacity:0;width:1px}
.st-key-reviewQueue [data-testid=stRadioOption]>span:has(input)+div>div:first-child:not([data-testid]){display:none}
.st-key-rqFilter [role=radiogroup] label:has(input:checked){background:#185c4a}
.st-key-rqFilter [role=radiogroup] label:has(input:checked) p{color:white!important}
.mr-heading{font:700 17px system-ui;color:#163e33;padding-top:14px;border-top:1px solid #e1ebe4}
.mr-summary,.rq-empty{background:#eef5ee;color:#214f40;padding:14px 16px;border-radius:12px;overflow-wrap:anywhere}
.st-key-reviewBusy button:before{content:"";width:14px;height:14px;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;animation:sc-spin .8s linear infinite}
@media(prefers-reduced-motion:reduce){.st-key-reviewBusy button:before{animation:none}}
@media(max-width:700px){
.rq-stats{grid-template-columns:repeat(2,minmax(0,1fr))}
.rq-stats .sc-stat{height:78px;padding:10px;font-size:13px;text-align:left}
.rq-stats .sc-stat b{font-size:24px}
.rq-body{grid-template-columns:44px minmax(0,1fr);gap:10px}
.rq-date b{font-size:20px}.rq-grid{grid-template-columns:1fr}.rq-cell{padding:7px 10px}
.st-key-reviewQueue [class*="st-key-reviewCard_"]{padding:12px}
.st-key-reviewQueue [role=radiogroup] label{padding:7px 10px}
.st-key-reviewQueue [role=radiogroup] label p{font-size:13px}
}
</style>"""


def norm(value):
    return home_key(value)


def stats(numbers=None):
    labels = ["Pending", "Households requested", "Name matched", "Needs checking"]
    cards = ""
    for i, label in enumerate(labels):
        value = f"<b>{numbers[i]}</b>" if numbers else '<div class="sc-line" style="width:42%;margin-top:10px"></div>'
        cards += f'<div class="sc-stat">{label}{value}</div>'
    return '<div class="rq-stats">' + cards + '</div>'


def skeleton(slot):
    with slot.container():
        st.html(STYLE + """<div class="sc-head"><small>ADMINISTRATION / MEMBERSHIP</small>
        <h1>Membership requests</h1><p>Review new members and connect them to their households.</p></div>""")
        field = st.empty()
        card = '<div class="sc-panel"><div class="sc-line" style="width:40%"></div><div class="sc-line" style="height:56px;margin-top:16px"></div></div>'
        field.html(stats() + '<div aria-busy="true">' + card*3 + '</div>')
        return field


def _card(row, matched, opened):
    try:
        dt = datetime.fromisoformat(row["submitted_at"]).astimezone(ZoneInfo("Australia/Brisbane"))
        date = f'{dt:%b}'.upper()+f'<b>{dt:%d}</b>'
        stamp = f'{dt:%d %b %Y · %I:%M %p}'
    except (ValueError, TypeError):
        date, stamp = "—", "Date unavailable"
    tone, status = ("found", "Name matched") if matched else ("check", "Check household")
    st.html(f"""<div class="rq-body {'rq-open' if opened else ''}"><div class="rq-date">{date}</div>
    <div><div class="rq-meta"><span class="rq-name">{escape(row["first_name"])}</span>
    <span class="rq-chip {tone}">{status}</span></div><div class="rq-mail">{escape(row["email"])}</div>
    <div class="rq-grid"><div class="rq-cell {tone}"><small>Requested household</small>{escape(row["household_name"])}</div>
    <div class="rq-cell"><small>Received · Brisbane</small>{stamp}</div></div></div></div>""")


@st.fragment
def _panel(user, state, selection, capacity):
    pending, homes, _ = state
    counts = Counter(norm(h["display_name"]) for h in homes.values())
    names = {k:norm(r["household_name"]) for k,r in pending.items()}
    matched = {k for k,n in names.items() if counts[n] == 1}
    with st.container(key="reviewQueue"):
        st.html(stats([len(pending), len(set(names.values())), len(matched), len(pending)-len(matched)]))
        if not pending:
            st.html('<div class="rq-empty"><strong>All caught up</strong><br>No requests are waiting for review.</div>')
            for _ in range(capacity + 3):
                st.empty()
            return
        st.html('<div class="rq-top">Review queue <small>Oldest first</small></div>')
        view = st.radio("Filter requests", ["All", "Name matched", "Needs checking"],
                        horizontal=True, label_visibility="collapsed", key="rqFilter")
        ids = [k for k in pending if view=="All" or (k in matched)==(view=="Name matched")]
        notice = st.empty()
        if not ids:
            notice.caption("No requests in this view. Choose All to see the full queue.")
        if selection[0] not in ids:
            selection[0] = None
        for rid in ids:
            row = pending[rid]
            opened = selection[0] == rid
            with st.container(key="reviewCard_"+rid):
                info, button = st.columns([4,1], vertical_alignment="center")
                with info:
                    _card(row, rid in matched, opened)
                button.button("Close" if opened else "Review", width="stretch", key="openReq"+rid,
                              on_click=selection.__setitem__, args=(0, None if opened else rid))
                detail = st.empty()
                if opened:
                    with detail.container():
                        _review(user, state, row)
        # Clear unused card positions when the queue or filter shrinks.
        for _ in range(capacity - len(ids)):
            st.empty()


def _review(user, state, row):
    _, homes, people = state
    rid, person, requested = row["request_id"], row["first_name"], row["household_name"]
    if row.get("home_address"):
        st.caption("Home address · for hosting only")
        st.text(row["home_address"])
    action = st.radio("Decision", ["Approve", "Reject"], horizontal=True, key="decision_"+rid)
    options = {}
    if action == "Approve":
        st.html('<div class="mr-heading">Household assignment</div>')
        ordered = sorted(homes, key=lambda h: norm(homes[h]["display_name"]))
        matches = [h for h in ordered if norm(homes[h]["display_name"]) == norm(requested)]
        modes = ["Add to an existing household", "Create a new household for this applicant"]
        mode = st.radio("Household assignment", modes if homes else modes[1:],
                        index=0 if matches or not homes else 1, key="mode_"+rid, label_visibility="collapsed")
        hid, name = None, ""
        if mode == modes[0]:
            counts = Counter(norm(h["display_name"]) for h in homes.values())
            unique = [h for h in ordered if counts[norm(homes[h]["display_name"])] == 1]
            if len(unique) < len(ordered):
                st.warning("Some households share a name. Give them distinct names in Households & Members before selecting them.")
            hid = st.selectbox("Existing household", unique,
                               index=unique.index(matches[0]) if len(matches)==1 else None,
                               format_func=lambda h: homes[h]["display_name"],
                               placeholder="Select a household", key="home_"+rid)
            if hid:
                name = homes[hid]["display_name"]
            elif not matches:
                st.caption("No exact match. Choose the right household above or select Create a new household.")
            valid = hid is not None
        else:
            name = st.text_input("New household name", requested, key="new_"+rid)
            st.caption("Approval creates this household and makes the applicant its primary contact. Hosting stays off until they agree.")
            duplicate = any(norm(h["display_name"]) == norm(name) for h in homes.values())
            if duplicate:
                st.warning("This household already exists. Choose Add to an existing household above.")
            valid = bool(name.strip()) and not duplicate
        st.html('<div class="mr-heading">Member details</div>')
        first = st.text_input("First name", person, key="name_"+rid)
        existing = None
        if hid and first.strip():
            try:
                existing = match_member(people, hid, first)
            except ValueError as exc:
                st.warning(str(exc))
                valid = False
        if existing:
            st.html(f'<div class="mr-summary"><b>Existing member · {escape(existing["first_name"])}</b>'
                    f'<br>{escape(name)}<br>{escape(row["email"])}</div>')
            st.caption("Approval adds this email to the existing member. Their role and attendance permissions stay the same.")
            ready = st.checkbox("I’ve verified that this Google account belongs to this member.",
                                key=f"link_{rid}_{existing['user_id']}_{row['email']}")
            options = dict(first=first, household=homes[hid], link=existing)
        elif not valid:
            ready = False
        else:
            if hid:
                st.caption("No matching first name. Approval will create a new member. For a nickname, enter the first name used in the directory.")
            role = st.selectbox("Role", ["Member", "Editor", "Admin"], key="role_"+rid)
            elevated = False
            if role != "Member":
                info = ("manage members, permissions and settings" if role == "Admin"
                        else "edit meetings, worship and discussion guides")
                elevated = st.checkbox(f"Allow this {role} to {info}", key=role+rid)
            family = st.checkbox("Can confirm attendance for the household", key="family_"+rid)
            options = dict(first=first, household=homes.get(hid), new_name=name if not hid else "",
                           role=role, family=family, elevated=elevated)
            ready = valid and bool(first.strip()) and (role == "Member" or elevated)
            if ready:
                verb = "Add to" if hid else "Create"
                st.html(f'<div class="mr-summary">{verb} <b>{escape(name)}</b> · {escape(first)} joins as <b>{role}</b></div>')
    else:
        ready = st.checkbox("Confirm rejection. No account or household will be created.", key="reject_"+rid)
    target = st.empty()
    if target.button(action + " request", type="primary" if action == "Approve" else "secondary",
                     key="save_"+action+rid, width="stretch", disabled=not ready):
        with target.container(key="reviewBusy"):
            st.button("Saving…", disabled=True, width="stretch")
        try:
            mailed = decide(user, row, "Approved" if action == "Approve" else "Rejected", **options)
        except (ValueError, PermissionError) as exc:
            st.toast(str(exc), icon="⚠️")
        except Exception:
            st.toast("Save unconfirmed. Refresh before retrying.", icon="⚠️")
        else:
            page_cache.clear()
            if action == "Approve" and not mailed:
                st.toast("Approved. Email could not be confirmed. Please let the member know.", icon="⚠️")
            st.toast("Email linked to existing member." if options.get("link") else
                     "Member added." if action == "Approve" else "Request rejected.")
            try:
                state[:] = queue(user, directory=True)
            except Exception:
                st.rerun()
        st.rerun(scope="fragment")


def render(user, slot, field=None):
    require_permission(user, "manage_members")
    if field is None:
        field = skeleton(slot)
    try:
        state = list(queue(user, directory=True))
    except Exception:
        field.error("Could not load requests. Check administrator access and worksheet headers, then refresh.")
        return
    field.empty()
    _panel(user, state, [None], len(state[0]))
