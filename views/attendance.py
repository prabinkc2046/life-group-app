"""Attendance page for the Life Group app."""
from datetime import date
from html import escape
import streamlit as st
from modules import page_cache
from modules.authentication import require_permission
from modules.database import get_database
from modules.attendance_store import read, save, totals, status, YES, NO, PENDING
from views.meeting_schedule import CSS, fmt

# Base rules are for phones. Larger screens are handled in the min-width block.
STYLE = CSS + """
<style>
.at-title h1{margin:0;padding:0;font-size:clamp(28px,7vw,38px);color:var(--text)}
.at-title p{margin:4px 0 0;color:#52685f;font-size:15px}
.at-hero{background:linear-gradient(135deg,var(--primary-dark),var(--primary));border-radius:22px;padding:18px;color:#fff}
.at-top{display:flex;gap:14px;align-items:center}
.at-date{flex:0 0 66px;background:#fff;color:var(--primary-dark);border-radius:15px;text-align:center;padding:8px 0;line-height:1.15}
.at-date span{display:block;font-size:13px;font-weight:650}
.at-date strong{display:block;font-size:30px;font-weight:800}
.at-host{min-width:0;overflow-wrap:anywhere}
.at-host small{display:block;font-size:13px;color:#cfe6da}
.at-host b{display:block;font-size:21px;line-height:1.25;margin:3px 0}
.at-bar{display:flex;gap:3px;height:10px;margin:18px 0 10px;border-radius:9px;overflow:hidden;background:#ffffff30}
.at-bar i{min-width:0}
.at-g{background:#92e4bc}.at-r{background:#ffa99d}.at-w{background:#ffffff45}
.at-key{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}
.at-key div{font-size:12px;color:#e1f1e9}
.at-key strong{display:block;font-size:24px;color:#fff;font-variant-numeric:tabular-nums}
.at-key div:before{content:"";display:block;width:18px;height:3px;border-radius:3px;background:#92e4bc}
.at-key div:nth-child(2):before{background:#ffa99d}.at-key div:nth-child(3):before{background:#8fafa3}

.at-id{display:flex;align-items:center;gap:11px;color:var(--text)}
.at-id>i{font:700 18px system-ui;width:44px;height:44px;display:grid;place-items:center;border-radius:50%;background:var(--primary-light);color:var(--primary);flex-shrink:0}
.at-id div{min-width:0}.at-id b{display:block;font-size:16px;overflow-wrap:anywhere}
.at-id small,.at-help{color:#52685f;font-size:13px}
.at-help{margin-top:2px}
.at-pill{border-radius:22px;padding:5px 11px;font-size:12px;font-weight:700;white-space:nowrap}
.at-id .at-pill{margin-left:auto}
.at-wait{color:#7a4c0e;background:#fff0cf}.at-yes{color:#135741;background:#dcf1e5}.at-no{color:#8c3a32;background:#fbe5e2}

.st-key-atPage .st-key-atHousehold{background:var(--primary-light);border-color:#c5dccf;border-radius:18px}
.st-key-atPage [class*="st-key-atPerson"],.st-key-atPage .st-key-atMe{background:var(--surface);border-radius:18px;box-shadow:var(--shadow)}
.st-key-atPage .st-key-atMe{border:2px solid var(--primary)}

.st-key-atPage [role="tablist"]{display:grid!important;grid-template-columns:repeat(3,minmax(0,1fr));width:100%;height:auto!important;background:#e8f0eb!important;border-radius:16px;padding:4px!important;gap:4px!important;border:0!important}
.st-key-atPage [role="tablist"] [role="tab"]{display:flex!important;justify-content:center;align-items:center;width:100%!important;min-width:0!important;min-height:46px;margin:0!important;padding:4px!important;border:0!important;border-radius:12px!important;background:transparent!important;color:var(--primary-dark)!important;touch-action:manipulation}
.st-key-atPage [role="tablist"] [role="tab"][aria-selected="true"]{background:var(--primary)!important;color:#fff!important;box-shadow:0 3px 10px #103f3433!important}
.st-key-atPage [role="tab"] p{color:inherit!important;font-size:clamp(12px,3.5vw,15px)!important;font-weight:650!important;white-space:nowrap;margin:0!important}
.st-key-atPage [role="tab"]:focus-visible{outline:3px solid var(--gold)!important;outline-offset:-3px}
.st-key-atPage [data-baseweb="tab-highlight"],.st-key-atPage [data-baseweb="tab-border"]{display:none!important}

.st-key-atPage [class*="st-key-atPair"] [data-testid="stHorizontalBlock"]{flex-wrap:nowrap;gap:14px!important}
.st-key-atPage [class*="st-key-atPair"] [data-testid="stColumn"]{min-width:0!important;flex:1 1 0!important;width:auto!important}
.st-key-atPage [class*="st-key-atPair"] button{min-height:50px;padding:6px 10px;border-radius:13px;touch-action:manipulation}
.st-key-atPage [class*="st-key-atPair"] button p{font-size:clamp(12px,3.5vw,15px)}
.st-key-atPage [class*="st-key-atYes"] button:disabled{background:#17634b!important;border-color:#17634b!important}
.st-key-atPage [class*="st-key-atAway"] button:disabled{background:#9b4039!important;border-color:#9b4039!important}
.st-key-atPage [class*="st-key-atPair"] button:disabled,.st-key-atPage [class*="st-key-atPair"] button:disabled *{color:#fff!important;-webkit-text-fill-color:#fff!important;opacity:1!important;cursor:default}
.st-key-atPage .st-key-atBusy button{background:var(--primary)!important}
.st-key-atPage .st-key-atBusy button{justify-content:center}
.st-key-atPage .st-key-atBusy button p:before{content:"";display:inline-block;box-sizing:border-box;vertical-align:-2px;width:14px;height:14px;margin-right:8px;border:2px solid;border-right-color:transparent;border-radius:50%;animation:atSpin .7s linear infinite}

.st-key-atPage .st-key-atPick [data-baseweb="select"]>div{min-height:52px;background:#fff;border:1px solid #c9ddd2;border-radius:15px;box-shadow:var(--shadow);font-weight:650;color:var(--primary-dark);cursor:pointer}

.at-group{display:grid;gap:10px}
.at-group section,.at-card{background:var(--surface);border:1px solid var(--border);border-radius:18px;padding:15px;color:var(--text);box-shadow:var(--shadow);min-width:0}
.at-group header{display:flex;justify-content:space-between;align-items:center}
.at-group header b{font-size:22px}
.at-cloud{display:flex;flex-wrap:wrap;gap:6px;margin-top:12px}
.at-cloud span{background:#f0f5f2;padding:6px 11px;border-radius:20px;font-size:14px;overflow-wrap:anywhere}

.at-card h4{margin:0;padding:0;font-size:17px;color:var(--text)}
.at-snack{display:flex;align-items:center;gap:12px;padding:12px 0;border-bottom:1px solid var(--border);font-weight:650;overflow-wrap:anywhere}
.at-snack:last-child{border:0;padding-bottom:0}
.at-snack i{flex:0 0 42px;height:42px;display:grid;place-items:center;border-radius:13px;background:#f8edda;color:#78531c;font:700 17px system-ui}
.at-plan{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:10px}
.at-plan .at-card strong{display:block;font-size:30px;color:var(--primary)}
.at-plan .at-card span{font-size:13px;color:#52685f}

.at-shine{display:block;height:150px;border-radius:22px;background:#d5e4dc;margin:12px 0;animation:atPulse 1s alternate infinite}
.at-shine.small{height:50px;border-radius:15px}
@keyframes atPulse{to{opacity:.45}}@keyframes atSpin{to{transform:rotate(360deg)}}

@media(min-width:700px){
 .at-hero{padding:26px 28px}
 .at-date{flex-basis:82px;padding:11px 0}.at-date strong{font-size:38px}
 .at-host b{font-size:26px}
 .at-group{grid-template-columns:repeat(3,minmax(0,1fr));align-items:start}
}
@media(prefers-reduced-motion:reduce){.at-shine,.st-key-atPage .st-key-atBusy button p:before{animation:none}}
</style>"""
TITLE = '<div class="at-title"><h1>Who’s coming?</h1><p>Let us know if you can make it.</p></div>'


def skeleton(slot):
    slot.html(STYLE + TITLE + '<div aria-busy="true" aria-label="Loading attendance">'
              '<span class="at-shine small"></span><span class="at-shine"></span>'
              '<span class="at-shine small"></span><span class="at-shine"></span></div>')


def summary(data, mid, stats):
    yes, _, _, no, waiting = stats
    meeting = data["meetings"][mid]
    host = data["homes"].get(meeting["host_household_id"], {}).get("display_name") or "To be confirmed"
    day = date.fromisoformat(meeting["meeting_date"])
    bar = "".join(f'<i class="{tone}" style="flex:{n}"></i>'
                  for tone, n in (("at-g", yes), ("at-r", no), ("at-w", waiting)) if n)
    key = "".join(f"<div><strong>{n}</strong>{text}</div>"
                  for text, n in ((YES, yes), (NO, no), (PENDING, waiting)))
    st.html(f"""<div class="at-hero"><div class="at-top">
    <div class="at-date"><span>{day:%b}</span><strong>{day.day}</strong><span>{day:%a}</span></div>
    <div class="at-host"><small>Hosted by</small><b>{escape(host)}</b>
    <small>{fmt(meeting["meeting_time"])}, Brisbane time</small></div></div>
    <div class="at-bar" aria-hidden="true">{bar}</div><div class="at-key">{key}</div></div>""")


def pair(key, labels, selected, targets):
    job = None
    with st.container(key="atPair"+key):
        for col, label, value in zip(st.columns(2), labels, (YES, NO)):
            token = ("atYes" if value == YES else "atAway")+key
            active = selected == value
            slot = col.empty()
            if slot.button(("✓  " if active else "") + label, key=token, type="primary" if active else "secondary",
                           disabled=active, width="stretch"):
                slot.button("Saving…", key="atBusy", disabled=True, width="stretch")
                job = (targets, value)
    return job


def badge(value):
    tone = {YES: "yes", NO: "no"}.get(value, "wait")
    return f'<span class="at-pill at-{tone}">{escape(value)}</span>'


def personal(data, mid, actor):
    me = actor["user_id"]
    family = data["family"]
    job = None
    if len(family) > 1:
        with st.container(border=True, key="atHousehold"):
            st.html(f'<div class="at-id"><div><b>Reply for all {len(family)} of you</b>'
                    '<div class="at-help">Updates everyone at once. You can still change each person below.</div></div></div>')
            answers = {status(data, mid, k) for k in family}
            job = pair("all_"+mid, ["All coming", "All away"],
                       next(iter(answers)) if len(answers) == 1 else None, family)
    for uid in sorted(family, key=lambda k: (k != me, data["people"][k]["first_name"])):
        name = data["people"][uid]["first_name"]
        who = "You" if uid == me else "Household member"
        reply = status(data, mid, uid)
        with st.container(border=True, key="atMe" if uid == me else f"atPerson{uid}"):
            left, right = st.columns([1, 1], vertical_alignment="center")
            left.html(f'<div class="at-id"><i>{escape(name[:1].upper())}</i><div><b>{escape(name)}</b><small>{who}</small></div>{badge(reply)}</div>')
            with right:
                job = pair(mid+"_"+uid, ["I'm coming", "I'm not coming"] if uid == me else [YES, NO], reply, {uid}) or job
    return job


def group(data, mid):
    sections = []
    for answer in (YES, NO, PENDING):
        rows = [p for uid, p in data["people"].items() if status(data, mid, uid) == answer]
        names = sorted((p["first_name"] for p in rows if p["role"] != "Child"), key=str.casefold)
        chips = "".join(f"<span>{escape(name)}</span>" for name in names)
        hidden = len(rows) - len(names)
        if hidden:
            chips += f"<span>+{hidden} private</span>"
        chips = chips or "<span>None</span>"
        sections.append(f'<section><header>{badge(answer)}<b>{len(rows)}</b></header>'
                        f'<div class="at-cloud">{chips}</div></section>')
    st.html('<div class="at-group">' + "".join(sections) + '</div>')


def snacks(data, mid, stats):
    meeting = data["meetings"][mid]
    households = []
    for field in ("food_household_id", "second_food_household_id"):
        hid = meeting.get(field)
        if hid and hid not in households:
            households.append(hid)
    rows = ""
    for hid in households:
        name = data["homes"].get(hid, {}).get("display_name") or "To be confirmed"
        rows += (f'<div class="at-snack"><i aria-hidden="true">{escape(name[:1].upper())}</i>'
                 f'<span>{escape(name)}</span></div>')
    rows = rows or '<div class="at-snack">To be confirmed</div>'
    counts = "".join(f'<div class="at-card"><strong>{n}</strong><span>{text}</span></div>'
                     for text, n in (("Coming", stats[0]), ("Still to reply", stats[4])))
    st.html(f'<div class="at-card"><h4>Bringing snacks</h4>{rows}</div>'
            f'<div class="at-plan">{counts}</div>')


def pick_meeting():
    st.session_state["attendance_date"] = st.session_state["atPick"]


@st.fragment
def panel(actor, data):
    meetings = data["meetings"]
    if not meetings:
        st.html(TITLE)
        st.info("No upcoming gatherings are scheduled.")
        return

    def title(k):
        m = meetings[k]
        return "📅  " + date.fromisoformat(m["meeting_date"]).strftime("%a %d %b %Y")+" · "+fmt(m["meeting_time"])

    with st.container(key="atPage"):
        ids = sorted(meetings, key=lambda k: meetings[k]["meeting_date"])
        if st.session_state.get("attendance_date") not in ids:
            st.session_state["attendance_date"] = ids[0]
        mid = st.session_state["attendance_date"]
        if st.session_state.get("atPick") != mid:
            st.session_state["atPick"] = mid
        heading, picker = st.columns([2, 1], vertical_alignment="center")
        heading.html(TITLE)
        picker.selectbox("Choose a gathering", ids, format_func=title, key="atPick",
                         on_change=pick_meeting, label_visibility="collapsed")
        stats = totals(data, mid)
        summary(data, mid, stats)
        mine, replies, food = st.tabs(["My RSVP", "Group replies", "Snacks"], key="attendance_tabs")
        with mine:
            job = personal(data, mid, actor)
        with replies:
            group(data, mid)
        with food:
            snacks(data, mid, stats)
    if job:
        require_permission(actor, "update_attendance")
        try:
            save(actor, data, mid, *job)
        except PermissionError:
            st.rerun()
        except ValueError as exc:
            st.toast(str(exc), icon="⚠️")
        except Exception:
            st.toast("Save unconfirmed. Refresh and check your response.", icon="⚠️")

        try:
            data.update(read(get_database(), actor))
        except Exception:
            st.rerun()
        st.rerun(scope="fragment")


def render(user, slot):
    require_permission(user, "view_attendance")
    try:
        data = page_cache.fetch("attendance", user, lambda: read(get_database(), user))
    except (PermissionError, ValueError) as exc:
        slot.error(str(exc))
        return
    except Exception:
        slot.error("Could not load attendance. Check your connection and select Refresh.")
        return
    with slot.container():
        st.html(STYLE)
        panel(user, data)