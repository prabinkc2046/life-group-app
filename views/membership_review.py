"""Membership inbox for Life Group administrators."""
from collections import Counter
from datetime import datetime
from html import escape
from zoneinfo import ZoneInfo
import streamlit as st
from modules.authentication import require_permission
from modules.membership_review import queue, decide
from views.meeting_schedule import CSS

STYLE = CSS + """
<style>
.rq-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.rq-stats .sc-stat{padding:14px 16px;min-width:0;border-radius:16px}
.rq-stats .sc-stat b{display:block;font:720 28px/1.4 system-ui}
.rq-stats .sc-stat:last-child{background:#fff9ed;border-color:#ead8b3;color:#795421}
.rq-top{display:flex;justify-content:space-between;align-items:baseline;color:#174637;font:700 19px system-ui;margin-top:8px}
.rq-top small{color:#587066;font:13px system-ui}
.rq-body{display:grid;grid-template-columns:48px minmax(0,1fr);gap:12px;align-items:center;overflow-wrap:anywhere}
.rq-avatar{width:48px;height:48px;border-radius:50%;background:#e3f0e8;color:#195844;display:grid;place-items:center;font:700 20px system-ui}
.rq-meta{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.rq-name{font:700 18px/1.35 system-ui;color:#163e33}
.rq-mail{color:#587066;font:14px/1.5 system-ui}
.rq-home{color:#1e4237;font:14px/1.6 system-ui;margin-top:3px}
.rq-chip{font:650 12px/1.5 system-ui;color:#176044;background:#e6f4ea;padding:2px 10px;border-radius:24px}
.rq-chip.check{background:#fff0cd;color:#785014}
.st-key-reviewQueue [class*="st-key-reviewCard_"]{background:white;border-radius:16px;border:1px solid #dae5de;padding:15px}
.st-key-reviewQueue [class*="st-key-reviewCard_"]:has(.rq-open){border:2px solid #185c4a;box-shadow:0 6px 22px #185c4a17}
.st-key-reviewQueue button:disabled{opacity:.5;cursor:not-allowed}
.st-key-reviewQueue [role=radiogroup]{display:flex;flex-flow:row wrap;gap:8px}
.st-key-reviewQueue [role=radiogroup] label{background:white;border:1px solid #d9e6de;border-radius:24px;padding:8px 14px;margin:0!important;cursor:pointer}
.st-key-reviewQueue [role=radiogroup] label:has(input:checked){background:#e5f1e9;border-color:#185c4a}
.st-key-reviewQueue [role=radiogroup] label:focus-within{outline:2px solid #cb9a45}
.st-key-reviewQueue [role=radiogroup] label>div:first-child:has(input){position:absolute;opacity:0;width:1px}
.st-key-reviewQueue [data-testid=stRadioOption]>span:has(input)+div>div:first-child:not([data-testid]){display:none}
.st-key-rqFilter [role=radiogroup] label:has(input:checked){background:#185c4a}
.st-key-rqFilter [role=radiogroup] label:has(input:checked) p{color:white!important}
.mr-heading{display:flex;align-items:center;gap:9px;font:700 16px system-ui;color:#163e33;padding-top:14px;border-top:1px solid #e1ebe4}
.mr-heading i{width:25px;height:25px;border-radius:50%;background:#185c4a;color:white;display:grid;place-items:center;font:700 13px system-ui}
.mr-summary,.mr-todo,.rq-empty{background:#eef5ee;color:#214f40;padding:13px 16px;border-radius:12px;overflow-wrap:anywhere}
.mr-todo{background:#fff9ed;color:#72501c}
.rq-empty{text-align:center;padding:32px 16px}
.st-key-reviewBusy button:before{content:"";width:14px;height:14px;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;margin-right:8px;animation:sc-spin .8s linear infinite}
@media(prefers-reduced-motion:reduce){.st-key-reviewBusy button:before{animation:none}}
@media(max-width:700px){
.rq-stats{grid-template-columns:repeat(2,minmax(0,1fr))}
.rq-stats .sc-stat{padding:10px 12px;font-size:13px}
.rq-stats .sc-stat b{font-size:23px}
.rq-body{grid-template-columns:40px minmax(0,1fr);gap:10px;align-items:start}
.rq-avatar{width:40px;height:40px;font-size:17px}
.st-key-reviewQueue [class*="st-key-reviewCard_"]{padding:12px}}
</style>"""


def norm(value):
    return " ".join(value.replace("&", " & ").split()).casefold()


def stats(numbers=None):
    labels = ["Pending", "Households requested", "Name matched", "Needs checking"]
    cards = ""
    for i, label in enumerate(labels):
        value = f"<b>{numbers[i]}</b>" if numbers else '<div class="sc-line" style="width:42%;margin-top:14px"></div>'
        cards += f'<div class="sc-stat">{label}{value}</div>'
    return '<div class="rq-stats">' + cards + '</div>'


def heading(number, text):
    st.html(f'<div class="mr-heading"><i>{number}</i>{text}</div>')


def skeleton(slot):
    def bar(width, height=14, radius=8):
        return f'<div class="sc-line" style="width:{width};height:{height}px;border-radius:{radius}px;margin:0 0 8px"></div>'

    with slot.container():
        st.html(STYLE + """<div class="sc-head"><small>ADMINISTRATION / MEMBERSHIP</small>
        <h1>Membership requests</h1><p>Review new members and connect them to their households.</p></div>""")
        field = st.empty()
        pills = "".join(bar(w, 36, 24) for w in ("60px", "130px", "140px"))
        card = ('<div class="sc-panel" style="margin-top:12px"><div class="rq-body">'
                + bar("100%", 40, 40) + '<div>' + bar("35%", 18) + bar("55%") + bar("45%")
                + '</div></div></div>')
        field.html(stats() + '<div aria-busy="true"><div class="rq-top">Review queue</div>'
                   f'<div style="display:flex;gap:8px;margin-top:12px">{pills}</div>' + card*3 + '</div>')
        return field


def _card(row, matched, opened):
    try:
        dt = datetime.fromisoformat(row["submitted_at"]).astimezone(ZoneInfo("Australia/Brisbane"))
        stamp = f'{dt:%d %b %Y · %I:%M %p}'
    except (ValueError, TypeError):
        stamp = "Date unavailable"
    tone, status = ("found", "Name matched") if matched else ("check", "Check household")
    st.html(f"""<div class="rq-body {'rq-open' if opened else ''}">
    <div class="rq-avatar">{escape(row["first_name"][:1].upper())}</div>
    <div><div class="rq-meta"><span class="rq-name">{escape(row["first_name"])}</span>
    <span class="rq-chip {tone}">{status}</span></div><div class="rq-mail">{escape(row["email"])}</div>
    <div class="rq-home">Wants to join <b>{escape(row["household_name"])}</b></div>
    <div class="rq-mail">Received {stamp} (Brisbane)</div></div></div>""")


@st.fragment
def _panel(user, state, selection, capacity):
    pending, homes = state
    counts = Counter(norm(h["display_name"]) for h in homes.values())
    names = {k:norm(r["household_name"]) for k,r in pending.items()}
    matched = {k for k,n in names.items() if counts[n] == 1}
    with st.container(key="reviewQueue"):
        st.html(stats([len(pending), len(set(names.values())), len(matched), len(pending)-len(matched)]))
        if not pending:
            st.html('<div class="rq-empty"><strong>All caught up 🎉</strong><br>No requests are waiting for review.</div>')
            for _ in range(capacity + 3):
                st.empty()
            return
        st.html('<div class="rq-top">Review queue <small>Oldest first</small></div>')
        view = st.radio("Filter requests", ["All", "Name matched", "Needs checking"],
                        horizontal=True, label_visibility="collapsed", key="rqFilter")
        ids = [k for k in pending if view=="All" or (k in matched)==(view=="Name matched")]
        notice = st.empty()
        notice.caption(f"Showing {len(ids)} of {len(pending)}" if ids else
                       "No requests in this view. Choose All to see the full queue.")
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
                              type="secondary" if opened else "primary",
                              icon=":material/close:" if opened else ":material/rate_review:",
                              on_click=selection.__setitem__, args=(0, None if opened else rid))
                detail = st.empty()
                if opened:
                    with detail.container():
                        _review(user, state, row)
        # Clear unused card positions when the queue or filter shrinks.
        for _ in range(capacity - len(ids)):
            st.empty()


def _review(user, state, row):
    _, homes = state
    rid, person, requested = row["request_id"], row["first_name"], row["household_name"]
    heading(1, "Your decision")
    action = st.radio("Decision", ["Approve", "Reject"], horizontal=True, key="decision_"+rid,
                      label_visibility="collapsed")
    options = {}
    missing = []
    if action == "Approve":
        heading(2, "Household")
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
                               placeholder="Type to search households", key="home_"+rid)
            if hid:
                name = homes[hid]["display_name"]
                st.caption("Approval adds this member to the selected household. Its primary contact and hosting settings stay the same.")
            elif not matches:
                st.caption("No exact match. Choose the right household above or select Create a new household.")
            valid = hid is not None
            if not valid:
                missing.append("select a household")
        else:
            name = st.text_input("New household name", requested, key="new_"+rid)
            st.caption("Approval creates this household and makes the applicant its primary contact. Hosting stays off until they agree.")
            duplicate = any(norm(h["display_name"]) == norm(name) for h in homes.values())
            if duplicate:
                st.warning("This household already exists. Choose Add to an existing household above.")
            valid = bool(name.strip()) and not duplicate
            if not valid:
                missing.append("enter a new household name")
        heading(3, "Member details")
        a,b = st.columns(2)
        first = a.text_input("First name", person, key="name_"+rid)
        role = b.selectbox("Role", ["Member", "Editor", "Admin"], key="role_"+rid)
        elevated = False
        if role != "Member":
            info = ("manage members, permissions and settings" if role == "Admin"
                    else "edit meetings, worship and discussion guides")
            elevated = st.checkbox(f"Allow this {role} to {info}", key=role+rid)
            if not elevated:
                missing.append(f"confirm the {role} permissions")
        family = st.checkbox("Can confirm attendance for the household", key="family_"+rid)
        options = dict(first=first, household=homes.get(hid), new_name=name if not hid else "",
                       role=role, family=family, elevated=elevated)
        if not first.strip():
            missing.append("enter a first name")
        ready = valid and bool(first.strip()) and (role == "Member" or elevated)
        if ready:
            verb = "Add to" if hid else "Create"
            st.html(f'<div class="mr-summary">✓ {verb} <b>{escape(name)}</b> · {escape(first)} joins as <b>{role}</b></div>')
    else:
        heading(2, "Confirm")
        ready = st.checkbox("Confirm rejection. No account or household will be created.", key="reject_"+rid)
        if not ready:
            missing.append("tick the rejection confirmation")
    if missing:
        st.html(f'<div class="mr-todo">To continue: {escape(", ".join(missing))}.</div>')
    target = st.empty()
    if target.button(action + " request", type="primary" if action == "Approve" else "secondary",
                     icon=":material/check:" if action == "Approve" else ":material/block:",
                     key="save_"+action+rid, width="stretch", disabled=not ready):
        with target.container(key="reviewBusy"):
            st.button("Saving…", disabled=True, width="stretch")
        try:
            decide(user, row, "Approved" if action == "Approve" else "Rejected", **options)
        except (ValueError, PermissionError) as exc:
            st.toast(str(exc), icon="⚠️")
        except Exception:
            st.toast("Save unconfirmed. Refresh before retrying.", icon="⚠️")
        else:
            st.toast("Member added." if action == "Approve" else "Request rejected.", icon="✅")
            try:
                state[:] = queue(user)
            except Exception:
                st.rerun()
        st.rerun(scope="fragment")


def render(user, slot, field=None):
    require_permission(user, "manage_members")
    if field is None:
        field = skeleton(slot)
    try:
        state = list(queue(user))
    except Exception:
        field.error("Could not load requests. Check administrator access and worksheet headers, then refresh.")
        return
    field.empty()
    _panel(user, state, [None], len(state[0]))