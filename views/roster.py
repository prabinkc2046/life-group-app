"""views/roster.py — Streamlit interface for the shared roster."""
from datetime import date
from html import escape
from hashlib import sha256
import streamlit as st
from secrets import randbits
from modules import page_cache, roster_rotation as planner
from modules.authentication import require_permission, has_permission
from modules.database import get_database
from modules.schedule import events, today
from modules.roster import (pending_decision, ROLE, read, current, editable, label, options, issues,
                            household, overlap, suggest, commit)
from modules.roster_import import COLUMNS, columns_for, clean, decode, review, csv_template
from views.meeting_schedule import CSS, fmt

HEIGHT = 680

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

.st-key-roPlanGrid .rp-review{background:#f5faf7;border-color:#dcece3}
.st-key-roPlanGrid .rp-review>div{grid-template-columns:6rem minmax(0,1fr)}
.st-key-roPlanGrid [role="radiogroup"]{gap:.65rem}
@media(min-width:801px){
.st-key-roPlanGrid [data-testid="stColumn"]:nth-child(2){position:sticky;top:0;align-self:flex-start}
}
@media(max-width:800px){
.st-key-roPlanGrid [data-testid="stHorizontalBlock"]{flex-direction:column!important}
.st-key-roPlanGrid [data-testid="stColumn"]{width:100%!important;min-width:0!important;flex:0 0 auto!important}
.st-key-roPlanGrid .rp-review>div{grid-template-columns:1fr;gap:3px}
}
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
    counts = [len(active),sum(all(current(m)[:3]) for m in active),
              sum(not m["host_household_id"] for m in active),
              sum(sum(not k for k in current(m)[:3]) for m in active)]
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
        mine = [bool(k and k==(user["user_id"] if ROLE[i]==1 else data["people"][user["user_id"]]["household_id"]))
                for i,k in enumerate(values[:5])]
        if view!="All dates" and not editable(m):
            continue
        if view=="My duties" and not any(mine) or view=="Open duties" and all(values[:3]):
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
                names = "<br>".join(escape(label(data, i, values[i])) for i in assigned)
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
    return " · ".join(label(data, i, values[i]) for i in indices if values[i]) or "Unassigned"


def friendly(message):
    for old, new in (("Second food household", "Snack household"), ("Co-leader", "Study lead"),
                     ("Leader", "Study lead"), ("Food", "Snack household")):
        message = message.replace(old, new)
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
            st.caption("Only the yearly rules will change. No assignments will be replaced.")
        elif source == "CLEAR":
            st.warning("Review the crossed-out assignments below. Clearing them cannot be undone here.")
        with st.container(height=300 if n > 2 else "content", border=False):
            if changes:
                st.html("".join(preview_card(data, mid, v) for mid, v in changes.items()))
    shared = [data["events"][k]["meeting_date"] for k, v in changes.items() if overlap(data, v)]
    if shared and not context:
        st.warning("One household has multiple duties on " + ", ".join(shared))
    if any(v[5] for v in changes.values()):
        st.caption("Planner notes are visible to admins and editors and included in their exports.")
    # Keep the same widget and layout position throughout the save.
    if source == "CLEAR" and not st.checkbox(f"Clear the reviewed assignments for {count}", key="clear_"+token):
        dialog_actions("Clear roster", key="roClearDisabled", disabled=True)
        return
    title = {"CLEAR":"Clear roster", "MANUAL":"Save roster", "ROTATION":"Save rotation", "IMPORT":"Import roster"}[source]
    if not changes:
        title = "Save rules"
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
        key = base + str(i)
        live = st.session_state.get(key, [])
        live = [live] if isinstance(live, str) else live or []
        choices = sorted(set(pool).union(old, live) - {""}, key=lambda k:label(data,i,k).casefold())

        def display(k, i=i, pool=pool):
            if not k:
                return "Unassigned"
            return label(data,i,k) + (" · unavailable" if k not in pool else "")

        if i == 0:
            choices.insert(0, "")
            selected[0] = st.selectbox(title, choices, index=choices.index(values[0]),
                                       format_func=display, key=key)
        else:
            picks = st.multiselect(title, choices, default=old, format_func=display, key=key,
                                   max_selections=2, placeholder="Choose up to two adults" if i==1
                                   else "Choose up to two households")
            for j, pick in zip(indices, picks):
                selected[j] = pick
    return tuple(selected)


def switch_rule(prefix, changed):
    state = st.session_state
    keys = [prefix + name for name in ("hosts", "lead", "snacks")]
    random_key = prefix + "random"
    if changed == "random" and state[random_key]:
        for key in keys:
            state[key] = False
    state[random_key] = not any(state.get(k) for k in keys)


def live_rotation(user, data, upcoming, prefix, saved, owned, revision, year):
    state = st.session_state
    rules = dict(saved)
    dates = sorted(date.fromisoformat(m["meeting_date"]) for m in upcoming)
    homes = sorted((h for h,v in data["homes"].items() if v["is_active"]),
                   key=lambda h: label(data,0,h).casefold())
    volunteers = [h for h in homes if data["homes"][h]["can_host"]]

    def families(question, key, choices):
        return st.multiselect(question, choices, format_func=lambda h:label(data,0,h),
            default=[h for h in saved.get(key,[]) if h in choices],
            placeholder="Choose households", key=prefix+key)

    def switch(key, question):
        rules[key] = st.toggle(question, value=saved.get(key,key!="random"),
            key=prefix+key, on_change=switch_rule, args=(prefix,key))

    with st.container(key="roPlanGrid"):
        left, right = st.columns([1,1], gap="medium")
        with right:
            st.markdown("**Live preview**")
            result = st.empty()
            result.caption("No preview yet. Choose your dates and rules.")
        with left:
            st.markdown(f"**Plan meetings · {year}**")
            span = st.date_input("Meeting dates", (dates[0],dates[-1]), min_value=dates[0],
                                 max_value=dates[-1], format="DD/MM/YYYY", key=prefix+"range")
            switch("random", "Randomise all duties?")
            if rules["random"]:
                st.caption("Turn on any rule below to leave random mode. Pairing and host exclusions still apply.")
            else:
                st.caption("Duties with a rule switched off are drawn at random.")
            st.markdown("**Hosting**")
            switch("hosts", "Should available volunteer households take turns hosting?")
            switch("lead", "Should the host family lead the study?")
            omit = st.toggle("Do any families prefer to host without leading?",
                             value=bool(saved.get("except")), key=prefix+"omit")
            rules["except"] = families("Skip these families when they host", "except", volunteers) if omit else []
            st.markdown("**Bible study**")
            rules["two_leads"] = st.radio("How many adults will lead the study?",
                ["1 adult","2 adults"], index=int(bool(saved.get("two_leads"))),
                horizontal=True,key=prefix+"pair") == "2 adults"
            if rules["two_leads"]:
                modes = {"either":"Either is fine", "same":"Same household only",
                         "different":"Different households only", "mixed":"Set preferences by household"}
                rules["pairing"] = st.radio("Which households should the two adults come from?",
                    list(modes), format_func=modes.get,
                    index=list(modes).index(saved.get("pairing","either")), key=prefix+"mode")
                if rules["pairing"] == "mixed":
                    rules["together"] = families("Only lead with someone from their own household","together",homes)
                    rules["separate"] = families("Only lead with someone from another household","separate",
                                                [h for h in homes if h not in rules["together"]])
                    st.caption("Other households can lead together or with another household.")
            st.markdown("**Snacks**")
            switch("snacks","Should every household take a turn bringing snacks, including hosts?")
            rules["two_snacks"] = st.radio("How many households will bring snacks?",
                ["1 household","2 households"], index=int(saved.get("two_snacks",True)),
                horizontal=True,key=prefix+"double") == "2 households"
            if prefix+"seed" not in state:
                state[prefix+"seed"] = saved.get("seed",randbits(48))
            if st.button("Shuffle",icon=":material/shuffle:",type="tertiary",key=prefix+"shuffle"):
                state[prefix+"seed"] = randbits(48)
            rules["seed"] = state[prefix+"seed"]
        if not span or len(span) != 2:
            result.caption("No preview yet. Select the end date.")
            return
        if omit and not rules["except"]:
            result.caption("Select a household to exclude or turn off the exception.")
            return
        meetings = sorted((m for m in upcoming if span[0].isoformat() <= m["meeting_date"] <= span[1].isoformat()
                           and not pending_decision(m)),key=lambda m:m["meeting_date"])
        if not meetings:
            result.info("No confirmed meetings in this range.")
            return
        with right:
            try:
                with st.spinner("Updating preview…"):
                    changes, ownership, warnings = planner.plan(data,meetings,rules,owned,"plan")
            except ValueError as exc:
                result.warning(str(exc))
                return
            result.caption(f"{len(meetings)} meetings · {len(changes)} changing")
            st.caption("Manual and imported assignments stay in place. Pending dates are skipped.")
            with st.container(height=440,border=False):
                for m in meetings:
                    mid = m["meeting_id"]
                    st.html(preview_card(data,mid,changes.get(mid,current(m))))
                    for warning in warnings:
                        if warning.startswith(m["meeting_date"]):
                            st.caption("⚠ " + warning.split(" · ",1)[-1])
            if warnings:
                st.caption("Check highlighted dates for open duties or exceptions before saving.")
    if not changes and rules == saved:
        st.caption("The roster already matches these rules.")
        return
    if not changes:
        st.caption("Only your yearly rules will change.")
    confirmation(user,data,changes,"ROTATION",(year,rules,"plan",ownership,revision))
    return True


@st.dialog("Roster rotation", width="large", on_dismiss="ignore")
def rotation(user, data, year, upcoming, session, deleting):
    if not rotation_content(user, data, year, upcoming, session, deleting):
        dialog_actions()


def rotation_content(user, data, year, upcoming, session, deleting):
    require_permission(user, "manage_meetings")
    prefix = f"rp_{year}_{session}_"
    state = st.session_state
    if state.get("ro_plan_loaded") != session:
        try:
            with st.spinner("Loading rotation rules…"):
                state["ro_plan_history"] = planner.history(get_database(), year)
        except Exception:
            st.error("Could not read rotation history. Close the dialog and try again.")
            return
        state["ro_plan_loaded"] = session
    saved, owned, revision = state["ro_plan_history"]
    if not deleting:
        return live_rotation(user,data,upcoming,prefix,saved,owned,revision,year)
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
    mode = "plan"
    if deleting:
        scope = st.radio("Assignments to clear", ["Generated by this planner", "All assignments in range"],
                         key=prefix+"scope")
        mode = "generated" if scope.startswith("Generated") else "all"
        if mode == "all":
            st.warning("This clears hosts, study leads and snacks, including manual entries and imports. "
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
    if not changes and (deleting or rules == saved):
        st.info("No matching assignments to clear." if deleting else "The roster already matches these rules.")
        return
    context = (year, rules, mode, ownership, revision)
    confirmation(user, data, changes, "CLEAR" if deleting else "ROTATION", context)
    return True


def intro(title, description):
    st.html(f'<div class="rp-intro"><b>{escape(title)}</b><div>{escape(description)}</div></div>')


def upload(user,data,year,upcoming):
    intro("Import a roster", "Use an existing CSV or Excel file. Blank cells keep current assignments.")
    st.download_button("CSV template", csv_template(upcoming), f"Roster-{year}.csv",
                       mime="text/csv", on_click="ignore", key=f"ro_template_{year}",
                       icon=":material/download:", width="content", type="tertiary")
    with st.expander("How to fill in the template"):
        st.write("Keep the original column headings. Use adult first names for study leads "
                 "and household names for hosts and snacks. Each household needs an active "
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
                    edit_mid = show_list(data,items,user)
                elif not upcoming:
                    st.info("No upcoming scheduled meetings. Check Meeting Schedule.")
                elif name=="Assign":
                    intro("Who’s doing what", "Choose a meeting to add or update the host, study leads and snacks.")
                    if st.button("Add roster", icon=":material/add:", type="primary", key="ro_manual_open"):
                        dialog = "MANUAL"
                elif name=="Rotation":
                    intro("Roster rotation", "Set yearly rules, preview changes or clear upcoming assignments.")
                    if st.button("Plan or edit rotation", icon=":material/tune:", type="primary", key="ro_rotation_open"):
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
            rotation(user, data, year, upcoming, session, dialog == "CLEAR")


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