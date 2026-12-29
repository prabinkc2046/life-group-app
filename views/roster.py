"""views/roster.py — Streamlit interface for the shared roster."""
from collections import Counter
from datetime import date
from html import escape
from hashlib import sha256
import streamlit as st

from modules import page_cache, roster_rotation as planner
from modules.authentication import require_permission, has_permission
from modules.database import get_database
from modules.schedule import events, today
from modules.roster import (pending_decision, ROLE, read, current, editable, label, options, issues,
                            household, overlap, lead_home, commit)
from modules.roster_import import COLUMNS, columns_for, clean, decode, review, csv_template
from views.meeting_schedule import CSS, fmt

HEIGHT = 680
DUTIES = (("Hosting", "#166653"), ("Study", "#6562aa"), ("Snacks", "#b8701c"))

STYLE = """
<style>
.sc-stats{display:grid!important;grid-template-columns:repeat(4,minmax(0,1fr))!important;gap:10px!important}
.sc-stat{min-width:0}
.ro-card{display:grid;grid-template-columns:62px minmax(0,1fr);gap:14px;background:#fff;color:#183b32;
border:1px solid #dfe8e2;border-radius:16px;padding:14px;margin-bottom:10px;overflow-wrap:anywhere}
.ro-date{align-self:start;text-align:center;background:#e4f0e9;border-radius:12px;padding:8px 0;
font:600 13px system-ui;color:#185c4a}
.ro-date b{display:block;font-size:25px;line-height:1.2}
.ro-meta{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-weight:700;margin-bottom:8px}
.ro-review{background:#fbf1da;color:#67491c;border-radius:20px;padding:2px 10px;font-size:12px}
.ro-duties{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px}
.ro-duty{background:#f7f8f5;border:1px solid transparent;border-radius:10px;padding:7px 10px;font-weight:600}
.ro-duty small{display:block;font-weight:500;color:#6b7c75}
.ro-duty.mine{background:#e4f0e9;border-color:#185c4a}
.ro-duty.open{background:#fffaf0;border:1px dashed #d69b39}
.ro-note{margin-top:8px;font-size:13px;color:#6b7c75}
.st-key-ro_filter [role="radiogroup"]{gap:8px;flex-wrap:wrap}
.st-key-ro_filter label{background:#fff;border:1px solid #dfe8e2;border-radius:24px;padding:6px 14px;margin:0}
.st-key-ro_filter label:has(input:checked){background:#e4f0e9;border-color:#185c4a}
@media(max-width:640px){
.sc-stats{grid-template-columns:repeat(2,minmax(0,1fr))!important}
.st-key-sc_panel,.ro-skel{height:auto!important;max-height:none!important;overflow:visible!important}
.ro-card{grid-template-columns:50px minmax(0,1fr);gap:10px;padding:10px}
.ro-duties{grid-template-columns:repeat(2,minmax(0,1fr))}}
.rp-intro{padding:18px;background:#f2f7f4;border-radius:16px;color:#174e3f;margin:6px 0}
.rp-intro b{font-size:1.16rem;letter-spacing:-.02em}
.rp-intro div{color:#526b61;font-size:.93rem;margin-top:5px}
.rp-review{padding:15px;background:white;border:1px solid #dae6de;border-radius:14px;
color:#174e3f;margin-bottom:10px;overflow-wrap:anywhere}
.rp-review>b{display:block;margin-bottom:9px;font-size:.95rem}
.rp-review>div{display:grid;grid-template-columns: minmax(85px,28%) 1fr;gap:10px;
padding:7px 0;border-top:1px solid #edf2ee;font-size:.91rem}
.rp-review span,.rp-review del{color:#61736c;font-weight:400}
.rp-review del{display:block;font-size:.84rem}
@media(max-width:640px){.ro-duties>.ro-duty:last-child{grid-column:1/-1}}
@keyframes rpSpin{to{transform:rotate(360deg)}}
.st-key-sc_panel [data-testid="stDownloadButton"] button{width:fit-content!important;
min-width:0!important;background:transparent!important;color:#185c4a!important;border:0!important}
.st-key-sc_panel [data-testid="stDownloadButton"] button:hover{background:#edf5ef!important}
[class*="st-key-roCard_"]{position:relative!important;gap:0!important}
[class*="st-key-roCard_"] .ro-meta{padding-right:44px;min-height:32px}
[class*="st-key-roCard_"] .ro-card{margin-bottom:0}
[class*="st-key-roPencil_"]{position:absolute!important;right:6px;top:6px;
width:42px!important;z-index:2}
[class*="st-key-roPencil_"] button{min-width:42px!important;width:42px!important;
height:42px!important;padding:0!important;border-radius:50%!important;
background:transparent!important;border:0!important;color:#185c4a!important}
[class*="st-key-roPencil_"] button:hover,[class*="st-key-roPencil_"] button:focus-visible{
background:#e4f0e9!important}
[class*="st-key-roPencil_"] button p{position:absolute;width:1px;height:1px;
overflow:hidden;clip-path:inset(50%);white-space:nowrap}
 .st-key-roLive .rp-review{background:#f4faf6;padding:18px;margin:0}
.st-key-roLive .rp-review>div{grid-template-columns:1fr;gap:3px;padding:10px 0}
.st-key-roLive .rp-review span{font-size:.82rem}
.st-key-roLive .rp-review strong{white-space:pre-line;overflow-wrap:anywhere}
@media(max-width:760px){
.st-key-roLive [data-testid="stHorizontalBlock"]{flex-direction:column!important;gap:1rem!important}
.st-key-roLive [data-testid="stColumn"]{width:100%!important;flex:0 0 auto!important;min-width:0!important}
}

.st-key-roActions [data-testid="stHorizontalBlock"],
.st-key-roActions[data-testid="stHorizontalBlock"],
.st-key-roLive .st-key-roActions [data-testid="stHorizontalBlock"],
.st-key-roLive .st-key-roActions[data-testid="stHorizontalBlock"]{
  flex-flow:row nowrap!important;justify-content:flex-end!important;
  align-items:center!important;gap:8px!important}
.st-key-roActions button{height:40px!important;min-width:0!important;
  border-radius:8px!important;padding:0 14px!important;white-space:nowrap}
.st-key-roActions button p{font-size:14px!important;font-weight:500!important}
.st-key-roActions .st-key-roCancel button{
  background:#fff!important;border:1px solid #d5dce0!important;color:#26332f!important;
  box-shadow:0 1px 2px rgb(0 0 0 / 5%)!important;transition:background .15s,border-color .15s}
.st-key-roActions .st-key-roCancel button p{color:inherit!important}
.st-key-roActions .st-key-roCancel button:hover{
  background:#f5f7f7!important;border-color:#b9c6c2!important}
.st-key-roActions .st-key-roCancel button:focus-visible{
  outline:2px solid #35866e!important;outline-offset:2px}
@media(max-width:480px){
  .st-key-roActions button{padding:0 9px!important;height:44px!important}
  .st-key-roActions button p{font-size:13px!important}
  .st-key-roActions button [data-testid="stIconMaterial"]{display:none!important}
}

[role="dialog"]:has(.st-key-roPlan){width:min(1100px,96vw)!important;max-width:96vw!important}
.st-key-roHidden{display:none!important}
[data-testid="stColumn"]:has(.st-key-roShutLeft),[data-testid="stColumn"]:has(.st-key-roShutRight){
flex:0 0 52px!important;width:52px!important;min-width:52px!important}
.rd-key{display:flex;gap:16px;flex-wrap:wrap;font-size:.82rem;margin-bottom:6px}
.rd-key i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px}
.rd-row{padding:9px 0;border-bottom:1px solid #e5ece8;color:#173f35}
.rd-name{display:flex;justify-content:space-between;gap:8px;font-size:.9rem;overflow-wrap:anywhere}
.rd-bar{display:flex;margin-top:5px;min-height:28px}
.rd-bar span{text-align:center;font-size:.78rem;min-width:14px}
.rd-bar i{display:block;height:9px;margin:0 1px 3px;border-radius:3px}
@media(max-width:640px){[data-testid="stColumn"]:has(.st-key-roShutLeft),
[data-testid="stColumn"]:has(.st-key-roShutRight){width:100%!important;flex-basis:auto!important}}

.st-key-sc_panel [role="tablist"]{
  display:grid!important;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);
  box-sizing:border-box;width:100%;height:auto!important;max-height:none!important;
  background:#eaf1ec!important;border-radius:15px;padding:4px!important;gap:3px!important;
  border:0!important;overflow:hidden}
.st-key-sc_panel [role="tablist"] [role="tab"]{
  position:relative;display:flex!important;align-items:center;justify-content:center;
  min-width:0!important;width:100%!important;max-width:none!important;min-height:44px;
  height:auto!important;padding:6px 1px!important;margin:0!important;box-sizing:border-box;
  border:0!important;border-radius:11px!important;background:transparent!important;
  color:#123a31!important;box-shadow:none!important;touch-action:manipulation;cursor:pointer}
.st-key-sc_panel [role="tab"] p{
  color:inherit!important;font-size:15px!important;font-weight:500!important;
  line-height:1.25!important;white-space:nowrap;margin:0!important}
.st-key-sc_panel [role="tablist"] [role="tab"][aria-selected="true"]{
  background:#fff!important;color:#125e4b!important;box-shadow:0 2px 8px #103f341c!important}
.st-key-sc_panel [role="tablist"] [role="tab"][aria-selected="true"]::after{
  content:"";position:absolute;inset:auto 0 0;height:2px;background:#17634f;
  border-radius:3px;pointer-events:none}
.st-key-sc_panel [role="tab"]:focus-visible{outline:2px solid #17634f!important;outline-offset:-2px}
.st-key-sc_panel [data-baseweb="tab-highlight"],.st-key-sc_panel [data-baseweb="tab-border"]{display:none!important}
@media(hover:hover){
  .st-key-sc_panel [role="tablist"] [role="tab"][aria-selected="false"]:hover{background:#ffffff85!important}
}
@media(max-width:640px){
  .st-key-sc_panel [role="tab"] p{font-size:clamp(11px,3.45vw,13px)!important}
}
</style>"""


def heading(items=None):
    active = [m for m in items or [] if editable(m)]
    counts = [len(active),sum(all(current(m)[i] for i in (0,1,2,4)) for m in active),
              sum(not m["host_household_id"] for m in active),
              sum(sum(not current(m)[i] for i in (0,1,2,4)) for m in active)]
    cards = ""
    for title,n in zip(["Upcoming","Complete","Host gaps","Open duties"],counts):
        value = (f"<b>{n}</b>" if items is not None else
                 '<div class="sc-line" style="width:50%;margin:10px auto 0"></div>')
        cards += f'<div class="sc-stat">{title}{value}</div>'
    return CSS + STYLE + f"""<div class="sc-head"><small>MAIN MENU / ROSTER</small>
    <h1>Group roster</h1><p>Upcoming duties for the selected year · Brisbane time</p></div>
    <div class="sc-stats">{cards}</div>"""


def skeleton(slot):
    def bar(width,height=14,extra=""):
        return f'<div class="sc-line" style="width:{width};height:{height}px;margin:0 0 10px;{extra}"></div>'
    pills = "".join(bar(w,34,"border-radius:24px") for w in ("100px","90px","110px"))
    duties = "".join(bar("100%",46) for _ in range(3))
    card = (f'<div class="ro-card">{bar("100%",62)}<div>{bar("45%")}'
            f'<div class="ro-duties">{duties}</div></div></div>')
    slot.html(heading()+f'<div class="sc-panel ro-skel" role="status" aria-label="Loading roster" '
              f'style="height:{HEIGHT}px;overflow:hidden">{bar("110px",12)}{bar("100%",40)}'
              f'{bar("55%",28)}<div style="display:flex;gap:8px">{pills}</div>{card*4}</div>')


def show_list(data,items,user):
    view = st.radio("Filter",["Upcoming","My duties","Open duties","All dates"],
                    horizontal=True,label_visibility="collapsed",key="ro_filter")
    rows = []
    for m in items:
        day = date.fromisoformat(m["meeting_date"])
        values = current(m)
        hid=data["people"][user["user_id"]]["household_id"]
        mine=[bool(k and hid and household(data,i,k)==hid) for i,k in enumerate(values[:5])]
        if view!="All dates" and not editable(m):
            continue
        if view=="My duties" and not any(mine) or view=="Open duties" and all(values[i] for i in (0,1,2,4)):
            continue
        if m["status"]!="Scheduled":
            body = escape(m["status"])
            tag = "No gathering"
        else:
            boxes = []
            for title, indices in GROUPS:
                assigned = [i for i in indices if values[i]]
                yours = any(mine[i] for i in assigned)
                kind = " mine" if yours else "" if assigned else " open"
                you = " · You ✓" if yours else ""
                names = "<br>".join(dict.fromkeys(escape(label(data, i, values[i])) for i in assigned))
                if indices==(2,4) and len(assigned)==1:
                    names+="<br>1 more needed"
                boxes.append(f'<div class="ro-duty{kind}"><small>{escape(title)}{you}</small>'
                             f'{names or "Unassigned"}</div>')
            body = '<div class="ro-duties">'+"".join(boxes)+'</div>'
            if values[5] and user["role"] in ("Admin","Editor"):
                body += '<div class="ro-note">Planner note · '+escape(values[5])+'</div>'
            tag = fmt(m["meeting_time"])
            if editable(m) and issues(data,m,values):
                tag += ' <span class="ro-review">Review</span>'
        card = (f'<div class="ro-card"><div class="ro-date">{day:%b}<b>{day.day}</b></div>'
                f'<div><div class="ro-meta">{day:%A} · {tag}</div>{body}</div></div>')
        rows.append((m, day, card))
    if not rows:
        st.info("No matching dates in this year.", icon=":material/event_busy:")
        return None
    if not has_permission(user, "manage_meetings"):
        st.html("".join(card for _, _, card in rows))
        return None
    selected = None
    for meeting, day, card in rows:
        if not editable(meeting):
            st.html(card)
            continue
        mid = meeting["meeting_id"]
        with st.container(key=f"roCard_{mid}", gap=None):
            st.html(card)
            caption = f"Edit roster for {day:%a %d %b %Y}"
            if st.button(caption, icon=":material/edit:", type="tertiary",
                         key=f"roPencil_{mid}", help=caption):
                selected = mid
    return selected


GROUPS = (("Host", (0,)), ("Study led by", (1, 3)), ("Snacks", (2, 4)))


def names_for(data, values, indices):
    return " · ".join(dict.fromkeys(label(data, i, values[i]) for i in indices if values[i])) or "Unassigned"


def friendly(message):
    return message


def preview_card(data, mid, values):
    meeting = data["events"][mid]
    old = current(meeting)
    day = date.fromisoformat(meeting["meeting_date"])
    rows = []
    for title, indices in (*GROUPS, ("Planner note", (5,))):
        if indices == (5,):
            if not old[5] and not values[5]:
                continue
            before, after = old[5], values[5] or "Removed"
        else:
            before = names_for(data, old, indices) if any(old[i] for i in indices) else ""
            after = names_for(data, values, indices)
        prior = f"<del>{escape(before)}</del> " if before and before != after else ""
        rows.append(f'<div><span>{title}</span><strong>{prior}{escape(after)}</strong></div>')
    return (f'<article class="rp-review"><b>{day:%a %d %b %Y} · {escape(fmt(meeting["meeting_time"]))}</b>'
            + "".join(rows) + "</article>")


# Use Streamlit's own dismiss control so the underlying tab stays mounted.
# If the browser markup changes, the ordinary Python button still works.
_cancel_bridge = st.components.v2.component(
    "lifegroup.roster_cancel",
    html="<span></span>",
    isolate_styles=False,
    js="""
    export default function({parentElement}) {
        const doc = parentElement.ownerDocument;
        const root = parentElement.closest('[role="dialog"]') ||
                     parentElement.closest('[data-testid="stDialog"]');
        if (!root) return;
        function cancel(event) {
            const button = event.target.closest?.('.st-key-roCancel button');
            if (!button || button.disabled || !root.contains(button)) return;
            const close = root.querySelector(
                'button[data-testid="stDialogCloseButton"],' +
                '[data-testid="stDialogCloseButton"] button,' +
                'button[aria-label="Close" i],button[aria-label="Close dialog" i],' +
                'button[data-baseweb="close"]'
            );
            if (!close || close.disabled || close === button) return;
            event.preventDefault();
            event.stopImmediatePropagation();
            close.click();
        }
        doc.addEventListener("click", cancel, true);
        return () => doc.removeEventListener("click", cancel, true);
    }
    """,
)


def roster_cancelled():
    st.session_state["_ro_dismissed"] = True
    for source in ("MANUAL", "ROTATION", "CLEAR"):
        st.session_state.pop("ro_review_" + source, None)


def dialog_actions(title=None, *, key=None, disabled=False, **kwargs):
    """Keep Cancel and the current primary action in the same footer."""
    _cancel_bridge(key="roCancelBridge", height=1)
    with st.container(key="roActions", horizontal=True, horizontal_alignment="right",
                      vertical_alignment="center", gap="small"):
        if st.button("Cancel", key="roCancel", type="secondary", width="content"):
            roster_cancelled()
            st.rerun()
        if title:
            return st.button(title, key=key, type="primary", disabled=disabled,
                             width="content", **kwargs)
    return False


def confirmation(user, data, changes, source, context=None):
    if not changes and not context:
        st.caption("No changes to save.")
        return
    token = sha256(repr((source, context, changes, [current(data["events"][k]) for k in changes])).encode()).hexdigest()
    review_key = "ro_review_" + source
    if source not in ("MANUAL","ROTATION") and st.session_state.get(review_key) != token:
        st.session_state.pop(review_key, None)
        preview = st.button if source == "IMPORT" else dialog_actions
        preview("Preview changes",
                  icon=":material/visibility:", key="preview_" + source, **({"type":"primary"} if source == "IMPORT" else {}),
                  on_click=st.session_state.update, args=({review_key: token},))
        return
    n = len(changes)
    count = f"{n} meeting" + ("s" if n != 1 else "")
    if source not in ("MANUAL","ROTATION"):
        st.markdown(f"**Review · {count}**")
        if not changes:
            st.caption("Only study preferences will change.")
        elif source == "CLEAR":
            st.warning("Review the crossed-out assignments below. Clearing them cannot be undone here.")
        with st.container(height=300 if n > 2 else "content", border=False):
            if changes:
                st.html("".join(preview_card(data, mid, v) for mid, v in changes.items()))
    if source != "ROTATION" and any(v[5] for v in changes.values()):
        st.caption("Planner notes are visible to admins and editors and included in their exports.")
    # Keep the same widget and layout position throughout the save.
    if source == "CLEAR" and not st.checkbox(f"Clear the reviewed assignments for {count}", key="clear_"+token):
        dialog_actions("Clear roster", key="roClearDisabled", disabled=True)
        return
    title = {"CLEAR":"Clear roster", "MANUAL":"Save roster", "ROTATION":"Save rotation", "IMPORT":"Import roster"}[source]
    if not changes:
        title = "Save preferences"
    key = "ro_save_" + token
    status = st.empty()
    if source == "IMPORT":
        clicked = st.button(title, type="primary", icon=":material/check:", key=key)
    else:
        clicked = dialog_actions(title, icon=":material/check:", key=key)
    if not clicked:
        return
    status.html(f"""
    <style>
    .st-key-{key} button {{
        position:relative!important;pointer-events:none!important;
    }}
    .st-key-{key} button > * {{opacity:0!important}}
    .st-key-{key} button::before {{
        content:"";position:absolute;top:50%;left:calc(50% - 39px);
        width:15px;height:15px;box-sizing:border-box;margin-top:-7.5px;
        border:2px solid currentColor;border-right-color:transparent;
        border-radius:50%;animation:rpSpin .75s linear infinite;
    }}
    .st-key-{key} button::after {{
        content:"Saving…";position:absolute;left:50%;top:50%;
        transform:translate(-34%,-50%);font-size:.9rem;white-space:nowrap;
    }}
    </style>
    <span role="status" style="position:absolute;clip-path:inset(50%);width:1px;height:1px">Saving…</span>
    """)
    try:
        require_permission(user, "manage_meetings")
        if context:
            planner.save(user, data, changes, context)
        else:
            commit(user, data, changes, source)
    except PermissionError:
        st.rerun()
    except ValueError as exc:
        st.error(friendly(str(exc)))
    except Exception:
        st.error("Save unconfirmed. Refresh and check the roster before retrying.")
    else:
        st.session_state.pop(review_key, None)
        if source == "IMPORT":
            st.session_state.ro_imported = st.session_state.get("ro_imported", 0) + 1
        page_cache.clear()
        st.session_state["ro_saved"] = ("Rotation rules saved." if not changes else
            f"Roster cleared for {count}." if source == "CLEAR" else f"Roster saved for {count}.")
        st.rerun()
    status.empty()


@st.dialog("Add roster", width="large", on_dismiss="ignore")
def manual(user, data, upcoming, session):
    require_permission(user, "manage_meetings")
    assignment_dialog(user, data, upcoming, f"add_{session}")


@st.dialog("Edit roster", width="large", on_dismiss="ignore")
def edit_roster(user, data, mid, session):
    require_permission(user, "manage_meetings")
    m = data["events"].get(mid)
    if not m or not editable(m):
        st.warning("This meeting is no longer available to edit.")
        return
    assignment_dialog(user, data, [m], f"edit_{session}")


def assignment_dialog(user, data, meetings, prefix):
    by_id = {m["meeting_id"]: m for m in meetings}

    def meeting_label(mid):
        m = by_id[mid]
        day = date.fromisoformat(m["meeting_date"])
        return f"{day:%a %d %b %Y} · {fmt(m['meeting_time'])}"

    with st.container(key="roLive"):
        fields, review = st.columns([1.08, 1], gap="medium")
        with fields:
            if prefix.startswith("add_"):
                mid = st.selectbox("Meeting", list(by_id), format_func=meeting_label, key=f"ro_meeting_{prefix}")
            else:
                mid = meetings[0]["meeting_id"]
                st.markdown(f"**{meeting_label(mid)}**")
            m = by_id[mid]
            selected = assignment_fields(user, data, m, prefix)
        with review:
            st.markdown("**Live review**")
            st.html(preview_card(data, mid, selected))
            problems = issues(data, m, selected)
            if problems:
                st.warning(friendly(" · ".join(problems)))
            elif selected == tuple(current(m)):
                st.caption("Change an assignment or note to save.")
            else:
                confirmation(user, data, {mid: selected}, "MANUAL")
                return
            dialog_actions("Save roster", key="roManualDisabled", disabled=True, icon=":material/check:")


def assignment_fields(user, data, m, prefix):
    mid = m["meeting_id"]
    values = current(m)
    base = f"ro_{prefix}_{mid}_{m['updated_at']}_"
    note = st.text_input("Planner note (optional)", values[5], key=base+"note", max_chars=1000,
                         help="Admins and editors only. Enter ‘Steph away’ to update availability.")
    pools = options(data, mid, note)
    selected = [""] * 5 + [note]
    for title, indices in GROUPS:
        i = indices[0]
        pool = pools[ROLE[i]]
        old = [values[j] for j in indices if values[j]]
        if i==1:
            old=list(dict.fromkeys("HH:"+lead_home(data,k) for k in old))
            if len(old)>1:
                st.caption("Choose one household to replace the two earlier study leads.")
                old=[]
            old=[k for k in old if k in pool]
        key = base + str(i)
        live = st.session_state.get(key, [])
        live = [live] if isinstance(live, str) else live or []
        choices = sorted(set(pool).union(old, live) - {""}, key=lambda k:label(data,i,k).casefold())

        def display(k, i=i, pool=pool):
            if not k:
                return "Unassigned"
            return label(data,i,k) + (" · unavailable" if k not in pool else "")

        if i in (0,1):
            choices.insert(0, "")
            selected[i] = st.selectbox(title, choices, index=choices.index(old[0] if old else ""),
                                       format_func=display, key=key)
        else:
            picks = st.multiselect(title, choices, default=old, format_func=display, key=key,
                                   max_selections=2, placeholder="Choose two households")
            for j, pick in zip(indices, picks):
                selected[j] = pick
    return tuple(selected)


def duty_counts(data, meetings, changes=None):
    """Host, study and snack turns per household."""
    changes = changes or {}
    counts = [Counter(), Counter(), Counter()]
    dates = 0
    for m in meetings:
        if m["status"] != "Scheduled" or pending_decision(m):
            continue
        v = changes.get(m["meeting_id"], current(m))
        dates += 1
        counts[0].update({v[0]} - {""})
        counts[1].update({lead_home(data, k) for k in (v[1], v[3]) if k})
        counts[2].update({v[2], v[4]} - {""})
    homes = {h for h, p in data["homes"].items() if p["is_active"]}.union(*counts)
    ordered = sorted(homes, key=lambda h: (-sum(c[h] for c in counts),
                                           label(data, 0, h).casefold(), h))
    return counts, ordered, dates


def duty_chart(data, meetings):
    counts, ordered, dates = duty_counts(data, meetings)
    if not ordered:
        return
    def total(h):
        return sum(c[h] for c in counts)
    peak=max(1,*(total(h) for h in ordered))
    palette=("#166653","#6562aa","#cd832b")
    legend="".join(f'<span><i style="background:{color}"></i>{name} <b>{sum(c.values())}</b></span>'
                   for name,color,c in zip(("Hosting","Study","Snacks"),palette,counts))
    lines=[]
    for h in ordered:
        bars="".join(f'<i style="background:{color};width:{100*c[h]/peak:.3f}%"></i>'
                     for c,color in zip(counts,palette))
        nums="".join(f'<span><i style="background:{color}"></i>{name} {c[h]}</span>'
                     for name,color,c in zip(("Host","Study","Snacks"),palette,counts))
        lines.append(f'<div class="hd-line"><div class="hd-name"><b>{escape(label(data,0,h))}</b>'
                     f'<strong>{total(h)}</strong></div><div class="hd-track">{bars}</div>'
                     f'<div class="hd-nums">{nums}</div></div>')
    with st.expander("Duty distribution"):
        st.html("""<style>
        .hd{color:#173f35;font-size:.9rem;line-height:1.4;font-variant-numeric:tabular-nums}
        .hd-name,.hd-nums,.hd-key{display:flex;align-items:center;gap:6px 14px;flex-wrap:wrap}
        .hd-name{justify-content:space-between;flex-wrap:nowrap;overflow-wrap:anywhere}
        .hd-name strong{color:#185c4a;font-size:1rem}
        .hd-key{background:#edf5f0;padding:10px 12px;border-radius:12px;font-size:.82rem}
        .hd-line{padding:10px 1px;border-bottom:1px solid #e5ece8}
        .hd-track{margin:5px 0;height:11px;background:#edf1ef;display:flex;overflow:hidden;border-radius:6px}
        .hd-track i+i{box-shadow:inset 1px 0 white}
        .hd-nums{font-size:.77rem;color:#435e56}
        .hd span i{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:4px}
        </style>""" + f'<div class="hd"><div class="hd-key">{legend}</div>{"".join(lines)}</div>')
        st.caption(f"Selected year · {dates} meetings · Each bar counts household duties. Two duties on one date count twice.")
        missed=[label(data,0,h) for h in ordered if h not in data["excluded"] and not counts[1][h]]
        if missed:
            st.caption("No study turn yet · "+", ".join(missed))
        missed=[label(data,0,h) for h in ordered if not counts[2][h]]
        if missed:
            st.caption("No snack turn yet · "+", ".join(missed))


def distribution(data, meetings, changes):
    """Compact chart for the Create roster preview."""
    counts, ordered, _ = duty_counts(data, meetings, changes)
    if not ordered:
        return
    peak = max(1, *(sum(c[h] for c in counts) for h in ordered))
    legend = "".join(f'<span><i style="background:{color}"></i>{name}</span>' for name, color in DUTIES)
    rows = ""
    for h in ordered:
        parts = "".join(
            f'<span style="width:{100 * c[h] / peak:.2f}%" aria-label="{name} {c[h]}">'
            f'<i style="background:{color}"></i>{c[h]}</span>'
            for (name, color), c in zip(DUTIES, counts) if c[h])
        rows += (f'<div class="rd-row"><div class="rd-name">{escape(label(data, 0, h))}'
                 f'<b>{sum(c[h] for c in counts)}</b></div><div class="rd-bar">{parts}</div></div>')
    st.html(f'<div class="rd-key">{legend}</div>{rows}')


def load_history(year, session):
    """Read rotation history once per dialog session."""
    state = st.session_state
    if state.get("ro_plan_loaded") != session:
        try:
            with st.spinner("Loading…"):
                state["ro_plan_history"] = planner.history(get_database(), year)
        except Exception:
            st.error("Could not read rotation history. Close the dialog and try again.")
            return None
        state["ro_plan_loaded"] = session
    return state["ro_plan_history"]


def flip(key, default):
    st.session_state[key] = not st.session_state.get(key, default)


def plan_settings(data, dates, prefix, saved):
    """Return (date range, households not leading, replace)."""
    homes = sorted((h for h, v in data["homes"].items() if v["is_active"]),
                   key=lambda h: label(data, 0, h).casefold())
    with st.container(horizontal=True, horizontal_alignment="distribute",
                      vertical_alignment="center"):
        summary = st.empty()
        with st.popover("Change", icon=":material/calendar_month:", width="content"):
            span = st.date_input("Meeting dates", (dates[0], dates[-1]), min_value=dates[0],
                                 max_value=dates[-1], format="DD/MM/YYYY", key=prefix + "dates")
    if len(span) == 2:
        a, b = span
        summary.markdown(f"**{a.day} {a:%b %Y} – {b.day} {b:%b %Y}**")
    else:
        summary.markdown("**Choose an end date**")
    skip = st.multiselect("Households not leading study", homes,
                          default=[h for h in homes if h in data["excluded"]],
                          format_func=lambda h: label(data, 0, h), key=prefix + "skip",
                          placeholder="Select households not leading")
    if saved.get("except") or saved.get("no_leads"):
        st.caption("This year has older exceptions. Check the list above.")
    replace = st.checkbox("Replace existing duties", key=prefix + "replace")
    return span, skip, replace


@st.dialog("Create roster", width="large", on_dismiss="ignore")
def create_roster(user, data, year, upcoming, session):
    require_permission(user, "manage_meetings")
    state = st.session_state
    prefix = f"rp_{year}_{session}_"
    history = load_history(year, session)
    if history is None:
        dialog_actions()
        return
    saved, owned, revision = history
    dates = sorted(date.fromisoformat(m["meeting_date"]) for m in upcoming)

    def in_range(span):
        if len(span) != 2:
            return []
        return sorted((m for m in upcoming
                       if span[0].isoformat() <= m["meeting_date"] <= span[1].isoformat()
                       and not pending_decision(m)), key=lambda m: m["meeting_date"])

    # Step 1: a single card
    if not state.get(prefix + "preview"):
        with st.container(border=True):
            st.caption("Share hosting, study and snacks across households.")
            span, _, _ = plan_settings(data, dates, prefix, saved)
            meetings = in_range(span)
            if len(span) == 2 and not meetings:
                st.caption("No confirmed meetings in these dates.")
            dialog_actions("Preview", key=prefix + "go", disabled=not meetings,
                           on_click=state.update, args=({prefix + "preview": True},))
        return

    # Step 2: collapsible settings | suggested roster | collapsible distribution
    left_open = state.get(prefix + "left", False)
    right_open = state.get(prefix + "right", True)
    with st.container(key="roPlan"):
        left, middle, right = st.columns(
            [3 if left_open else 1, 4, 3 if right_open else 1], gap="small")
        with left:
            with st.container(key="roOpenLeft" if left_open else "roShutLeft"):
                st.button("Settings" if left_open else "", key=prefix + "lbtn",
                          icon=":material/left_panel_close:" if left_open else ":material/left_panel_open:",
                          help="Hide settings" if left_open else "Show settings",
                          type="tertiary", on_click=flip, args=(prefix + "left", False))
                # Always rendered, so choices survive while the panel is collapsed.
                with st.container(key="roShown" if left_open else "roHidden"):
                    span, skip, replace = plan_settings(data, dates, prefix, saved)
        meetings = in_range(span)
        if meetings:
            inactive = {h for h in data["excluded"]
                        if not data["homes"].get(h, {}).get("is_active")}
            excluded = set(skip) | inactive
            rules = {"skip": sorted(excluded), "replace": replace}
            changes, ownership, warnings = planner.plan(data, meetings, rules, owned, "plan")
        with middle:
            st.markdown("**Suggested roster**")
            if not meetings:
                st.info("Choose dates with confirmed meetings in Settings.")
            else:
                st.caption(f"{len(meetings)} meeting" + ("s" if len(meetings) != 1 else ""))
                chosen = {m["meeting_id"] for m in meetings}
                outside = [m["meeting_date"] for m in data["events"].values()
                           if editable(m) and m["meeting_id"] not in chosen
                           and any(lead_home(data, k) in excluded
                                   for k in (current(m)[1], current(m)[3]) if k)]
                if outside:
                    st.warning("Also edit these dates, where an opted-out household still leads: "
                               + ", ".join(sorted(outside)))
                with st.container(height=420, border=False):
                    for m in meetings:
                        mid = m["meeting_id"]
                        st.html(preview_card(data, mid, changes.get(mid, current(m))))
                        for warning in warnings:
                            if warning.startswith(m["meeting_date"]):
                                st.warning(warning)
        with right:
            with st.container(key="roOpenRight" if right_open else "roShutRight"):
                st.button("Distribution" if right_open else "", key=prefix + "rbtn",
                          icon=":material/right_panel_close:" if right_open else ":material/right_panel_open:",
                          help="Hide distribution" if right_open else "Show distribution",
                          type="tertiary", on_click=flip, args=(prefix + "right", True))
                if right_open and meetings:
                    with st.container(height=420, border=False):
                        distribution(data, meetings, changes)

    if not meetings:
        dialog_actions()
    elif warnings or (not changes and excluded == data["excluded"]):
        st.caption("Fix the highlighted dates in Roster first." if warnings
                   else "This roster is up to date.")
        dialog_actions("Save rotation", key=prefix + "off", disabled=True)
    else:
        confirmation(user, data, changes, "ROTATION",
                     (year, rules, "plan", ownership, revision))


@st.dialog("Clear roster", width="large", on_dismiss="ignore")
def clear_roster(user, data, year, upcoming, session):
    if not clear_content(user, data, year, upcoming, session):
        dialog_actions()


def clear_content(user, data, year, upcoming, session):
    """Return True once the confirmation footer has been drawn."""
    require_permission(user, "manage_meetings")
    prefix = f"rp_{year}_{session}_"
    history = load_history(year, session)
    if history is None:
        return
    saved, owned, revision = history
    rules = dict(saved)
    dates = sorted(date.fromisoformat(m["meeting_date"]) for m in upcoming)
    a, b = st.columns(2)
    start = a.date_input("From", dates[0], min_value=dates[0], max_value=dates[-1],
                         format="DD/MM/YYYY", key=prefix+"from")
    end = b.date_input("Through", dates[-1], min_value=dates[0], max_value=dates[-1],
                       format="DD/MM/YYYY", key=prefix+"end")
    if not start or not end or end < start:
        st.warning("Choose a valid date range.")
        return
    meetings = sorted((m for m in upcoming if start.isoformat() <= m["meeting_date"] <= end.isoformat()),
                      key=lambda m:m["meeting_date"])
    scope = st.radio("Assignments to clear", ["Generated by this planner", "All assignments in range"],
                     key=prefix+"scope")
    mode = "generated" if scope.startswith("Generated") else "all"
    if mode == "all":
        st.warning("This clears hosts, study household and snacks, including manual entries and imports. "
                   "Meetings, notes and attendance stay in place.")
    else:
        st.caption("Keeps older rosters and meetings edited manually or imported after generation.")
    if not meetings:
        st.info("No eligible meetings in this range.")
        return
    try:
        changes, ownership, warnings = planner.plan(data, meetings, rules, owned, mode)
    except ValueError as exc:
        st.warning(str(exc))
        return
    if warnings:
        with st.expander(f"Open duties in {len(warnings)} meetings"):
            for warning in warnings:
                st.caption(warning)
    if not changes:
        st.info("No matching assignments to clear.")
        return
    confirmation(user, data, changes, "CLEAR", (year, rules, mode, ownership, revision))
    return True


def intro(title, description):
    st.html(f'<div class="rp-intro"><b>{escape(title)}</b><div>{escape(description)}</div></div>')


def upload(user,data,year,upcoming):
    intro("Import a roster", "Use an existing CSV or Excel file. Blank cells keep current assignments.")
    st.download_button("CSV template", csv_template(upcoming), f"Roster-{year}.csv",
                       mime="text/csv", on_click="ignore", key=f"ro_template_{year}",
                       icon=":material/download:", width="content", type="tertiary")
    with st.expander("How to fill in the template"):
        st.write("Keep the original column headings. Use household names for every duty, "
                 "including the study lead and two different snack households. Each household needs an active "
                 "adult. Hosts must have agreed to host.")
    file = st.file_uploader("Select an existing Excel or CSV plan",type=["xlsx","csv"],
                            key=f"ro_file_{year}_{st.session_state.get('ro_imported',0)}")
    if not file:
        return
    raw = file.getvalue()
    excel = file.name.lower().endswith(".xlsx")
    prefix = sha256(raw).hexdigest()[:12]
    try:
        sheet = None
        if excel:
            sheets = decode(raw,True)
            sheet = sheets[0] if len(sheets)==1 else st.selectbox("Worksheet",sheets,key=prefix+"_sheet")
        lines = decode(raw,excel,sheet)
    except ImportError:
        st.error("Install openpyxl or export your plan as CSV.")
        return
    except Exception:
        st.error("Cannot read this file. Use a plain XLSX or UTF-8 CSV under 5 MB, 1,000 rows and 80 columns.")
        return
    prefix += str(sheet)
    try:
        columns = columns_for(lines[0])
    except ValueError as exc:
        st.error(str(exc))
        return
    ignored = [str(name) for j,name in enumerate(lines[0]) if j not in columns and clean(name)]
    if ignored:
        st.warning("Columns skipped · " + ", ".join(ignored))
    overwrite = st.checkbox("Replace existing assignments where the file has a value",key=prefix+"_replace")
    changes,errors = review(data,year,lines,1,columns,overwrite)
    if errors:
        st.error("Nothing imported. Correct these items and upload again.")
        st.text("\n".join(errors))
        return
    return confirmation(user,data,changes,"IMPORT")


@st.fragment
def panel(user,data):
    years = sorted({int(m["cycle_year"]) for m in data["events"].values()})
    if not years:
        st.info("Generate a year in Meeting Schedule first.")
        return
    default = next((y for y in years if y>=today().year),years[-1])
    bar = st.empty()
    dialog = None
    with st.container(key="sc_panel",height=HEIGHT,border=True):
        year = st.selectbox("Roster year",years,index=years.index(default),key="ro_year")
        items = events(data,year)
        bar.html(heading(items))
        upcoming = [m for m in items if editable(m)]
        names = ["Roster"]
        if has_permission(user,"manage_meetings"):
            names.extend(["Assign","Rotation","Bulk upload"])
        for name,tab in zip(names,st.tabs(names,key="ro_tabs")):
            with tab:
                if name=="Roster":
                    if has_permission(user,"manage_meetings"):
                        duty_chart(data,items)
                    edit_mid = show_list(data,items,user)
                elif not upcoming:
                    st.info("No upcoming scheduled meetings. Check Meeting Schedule.")
                elif name=="Assign":
                    intro("Who’s doing what", "Choose a meeting to add or update the host, study household and snacks.")
                    if st.button("Add roster", icon=":material/add:", type="primary", key="ro_manual_open"):
                        dialog = "MANUAL"
                elif name=="Rotation":
                    intro("Create roster", "Share duties across households.")
                    if st.button("Create roster", icon=":material/add:", type="primary", key="ro_rotation_open"):
                        dialog = "ROTATION"
                    if st.button("Clear roster", icon=":material/delete_outline:", type="tertiary", key="ro_clear_open"):
                        dialog = "CLEAR"
                else:
                    upload(user,data,year,upcoming)
    if edit_mid is not None:
        st.session_state.pop("ro_review_MANUAL", None)
        session = st.session_state.get("ro_edit_session", 0) + 1
        st.session_state["ro_edit_session"] = session
        edit_roster(user, data, edit_mid, session)
    elif dialog:
        st.session_state.pop("ro_review_" + dialog, None)
        if dialog == "MANUAL":
            session = st.session_state.get("ro_add_session", 0) + 1
            st.session_state["ro_add_session"] = session
            manual(user, data, upcoming, session)
        else:
            session = st.session_state.get("ro_plan_session", 0) + 1
            st.session_state["ro_plan_session"] = session
            open_dialog = create_roster if dialog == "ROTATION" else clear_roster
            open_dialog(user, data, year, upcoming, session)


def render(user,slot):
    require_permission(user,"view_roster")
    if st.session_state.pop("_ro_dismissed", False):
        skeleton(slot)
    saved = st.session_state.pop("ro_saved", None)
    if saved:
        st.toast(saved, icon="✅")
    try:
        data = page_cache.fetch("roster",user,lambda: read(get_database(),user))
    except (ValueError,PermissionError) as exc:
        slot.error(str(exc))
        return
    except Exception:
        slot.error("Could not load roster. Check the sheet headers and refresh.")
        return
    with slot.container():
        panel(user,data)