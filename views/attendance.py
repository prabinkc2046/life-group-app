"""Attendance page for the Life Group app."""
from datetime import date
from html import escape
import streamlit as st
from modules import page_cache, settings as features
from modules.authentication import require_permission
from modules.database import get_database
from modules.attendance_store import read, save, totals, status, YES, NO, PENDING
from views.meeting_schedule import CSS, fmt

STYLE = CSS + """
<style>
.at-over{font-size:11px;font-weight:750;letter-spacing:1.7px;color:var(--primary);margin-bottom:5px}
.at-band{background:linear-gradient(115deg,var(--primary-dark),var(--primary));border-radius:var(--radius);
 padding:22px 26px;color:white;display:grid;grid-template-columns:auto 1fr 1fr;gap:22px;align-items:center}
.at-ring{width:90px;aspect-ratio:1;border-radius:50%;padding:7px;box-sizing:border-box;
 background:conic-gradient(#92e4bc var(--yes),#ffa99d var(--yes) var(--done),#ffffff35 var(--done))}
.at-ring div{background:var(--primary-dark);height:100%;border-radius:50%;display:grid;place-content:center;text-align:center;font-size:12px}
.at-ring strong{font-size:21px;line-height:1.15}
.at-band b{display:block;font-size:23px;line-height:1.25;margin:4px 0;overflow-wrap:anywhere}
.at-band small{font-size:13px;color:#e1f1e9}
.at-band .at-label{font-size:11px;letter-spacing:1.5px;color:#ffda99;font-weight:700}
.at-breakdown{border-left:1px solid #ffffff42;padding-left:24px;display:grid;gap:6px}
.at-breakdown div{max-width:225px;display:flex;align-items:center;gap:9px;font-size:14px}
.at-breakdown i{height:9px;width:9px;border-radius:50%;background:#92e4bc}
.at-breakdown div:nth-child(2) i{background:#ffa99d}
.at-breakdown div:last-child i{background:#c2d4ce}
.at-breakdown strong{margin-left:auto;font-variant-numeric:tabular-nums}
.at-id{display:flex;align-items:center;gap:10px;min-height:46px;color:var(--text)}
.at-id i{font:700 17px system-ui;width:39px;height:39px;display:grid;place-items:center;
 border-radius:50%;background:var(--primary-light);color:var(--primary);flex-shrink:0}
.at-id b{overflow-wrap:anywhere}.at-id small,.at-help{color:#52685f;font-size:13px;display:block}
.at-pill{border-radius:22px;padding:5px 10px;font-size:12px;font-weight:650;display:inline-block}
.at-id .at-pill{margin-left:auto}
.at-wait{color:#845516;background:#fff3d8}.at-yes{color:#135741;background:#e1f4e9}
.at-no{color:#913f37;background:#fcebe8}
.at-box{padding:19px;border:1px solid var(--border);background:var(--surface);border-radius:16px;
 color:var(--text);box-shadow:var(--shadow);overflow-wrap:anywhere}
.at-box strong{display:block;font-size:24px;margin:7px 0}
.at-cloud{display:flex;flex-wrap:wrap;gap:7px;margin:12px 0}
.at-cloud span{background:var(--background);padding:5px 10px;border-radius:9px;font-size:14px}
.at-meals{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}
.at-meals .at-box:first-child{background:var(--primary-light)}
.st-key-atPage [role="tablist"]{
  display:grid!important;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);
  box-sizing:border-box;width:100%;height:auto!important;max-height:none!important;
  background:#eaf1ec!important;border-radius:15px;padding:4px!important;gap:3px!important;
  border:0!important;overflow:hidden}
.st-key-atPage [role="tablist"] [role="tab"]{
  position:relative;display:flex!important;align-items:center;justify-content:center;
  min-width:0!important;width:100%!important;max-width:none!important;min-height:44px;
  height:auto!important;padding:6px 1px!important;margin:0!important;box-sizing:border-box;
  border:0!important;border-radius:11px!important;background:transparent!important;
  color:#123a31!important;box-shadow:none!important;touch-action:manipulation;cursor:pointer}
.st-key-atPage [role="tab"] p{
  color:inherit!important;font-size:15px!important;font-weight:500!important;
  line-height:1.25!important;white-space:nowrap;margin:0!important}
.st-key-atPage [role="tablist"] [role="tab"][aria-selected="true"]{
  background:#fff!important;color:#125e4b!important;box-shadow:0 2px 8px #103f341c!important}
.st-key-atPage [role="tablist"] [role="tab"][aria-selected="true"]::after{
  content:"";position:absolute;inset:auto 0 0;height:2px;background:#17634f;
  border-radius:3px;pointer-events:none}
.st-key-atPage [role="tab"]:focus-visible{outline:2px solid #17634f!important;outline-offset:-2px}
.st-key-atPage [data-baseweb="tab-highlight"],.st-key-atPage [data-baseweb="tab-border"]{display:none!important}
@media(hover:hover){
  .st-key-atPage [role="tablist"] [role="tab"][aria-selected="false"]:hover{background:#ffffff85!important}
}
.st-key-atPage [class*="st-key-atPair"] [data-testid="stHorizontalBlock"]{flex-wrap:nowrap;gap:8px}
.st-key-atPage [class*="st-key-atPair"] [data-testid="stColumn"]{min-width:0!important;flex:1 1 0!important;width:auto!important}
.st-key-atPage [class*="st-key-atPair"] button{padding:6px;min-height:46px}
.st-key-atPage button[kind="primary"]:disabled{background:var(--primary);color:white;opacity:1}
.st-key-atPage [class*="st-key-atAway"] button[kind="primary"]:disabled{background:#95483f;border-color:#95483f}
.st-key-atPage .st-key-atBusy button::before{content:"";width:14px;height:14px;border:2px solid currentColor;
 border-right-color:transparent;border-radius:50%;margin-right:6px;animation:atSpin .7s linear infinite}
.at-shine{display:inline-block;border-radius:6px;height:15px;width:68%;background:#cfddd6;animation:atPulse 1s alternate infinite}
@keyframes atPulse{to{opacity:.45}}@keyframes atSpin{to{transform:rotate(360deg)}}
@media(max-width:700px){
.at-band{grid-template-columns:auto 1fr;padding:17px;gap:14px}.at-ring{width:77px}
.at-band b{font-size:20px}.at-breakdown{grid-column:1/-1;border:0;border-top:1px solid #ffffff40;padding:12px 0 0;grid-template-columns:repeat(3,1fr)}
.at-breakdown div{display:grid;justify-items:center;gap:1px;font-size:12px}
.at-breakdown strong{margin:0;font-size:19px}.at-breakdown i{display:none}
.st-key-atPage button[data-baseweb="tab"] p,.st-key-atPage .stButton button p{font-size:13px}
.at-meals .at-box{padding:10px;font-size:13px}}
@media(prefers-reduced-motion:reduce){.at-shine,.st-key-atPage .st-key-atBusy button::before{animation:none}}
.st-key-atPage .st-key-atChoose button{
  background:#fff!important;color:#154f41!important;border:1px solid #ccded5!important;
  border-radius:12px!important;min-height:44px;padding:7px 12px;touch-action:manipulation}
.st-key-atPage .st-key-atChoose button:hover{background:#edf5f0!important}
.st-key-atDates button{min-height:46px;border-radius:10px!important;touch-action:manipulation}
.st-key-atPage [class*="st-key-atPair"] button{touch-action:manipulation;border-radius:11px!important}
.st-key-atPage [class*="st-key-atYes"] button:disabled{
  background:#17634b!important;border-color:#17634b!important;opacity:1!important}
.st-key-atPage [class*="st-key-atAway"] button:disabled{
  background:#9b4039!important;border-color:#9b4039!important;opacity:1!important}
.st-key-atPage [class*="st-key-atPair"] button:disabled,
.st-key-atPage [class*="st-key-atPair"] button:disabled *{
  color:white!important;-webkit-text-fill-color:white!important;opacity:1!important}
.st-key-atPage [class*="st-key-atPair"] button:disabled{cursor:default}
.at-replies{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
.at-replies section{background:#fff;border:1px solid #dce8e2;border-radius:14px;padding:14px;min-width:0}
.at-replies header{display:flex;align-items:center;justify-content:space-between;gap:6px;color:#193e33}
.at-replies .at-cloud{gap:5px;margin:10px 0 0;overflow-wrap:anywhere}
.at-replies .at-cloud span{padding:4px 8px;background:#f2f6f3;font-size:14px}
.at-meals{grid-template-columns:repeat(2,minmax(0,1fr))}
.at-meals .at-box{display:flex;align-items:center;justify-content:space-between;padding:12px 16px}
.at-meals .at-box strong{margin:0}
.at-snacks{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(210px,100%),1fr));gap:9px;margin-top:12px}
.at-snacks div{display:flex;align-items:center;gap:10px;padding:12px;background:#eff6f1;
 border:1px solid #dceae1;border-radius:12px;font-weight:650;color:#154c3e;overflow-wrap:anywhere}
.at-snacks i{display:grid;place-items:center;background:#d9ece2;color:#15543f;
 flex:0 0 32px;height:32px;border-radius:50%;font:700 14px system-ui}
.at-tab-loading{display:grid;grid-template-columns:repeat(3,1fr);padding:4px;background:#eaf1ec;
 border-radius:15px;text-align:center;align-items:center;min-height:46px;margin:16px 0;font-size:13px}
@media(max-width:700px){
 .st-key-atPage [role="tablist"] [role="tab"] p{font-size:clamp(11px,3.3vw,13px)!important}
 .at-replies{grid-template-columns:1fr;gap:6px}
 .at-replies section{display:grid;grid-template-columns:104px 1fr;gap:10px;align-items:start;padding:10px}
 .at-replies .at-cloud{margin:0}
 .at-replies .at-pill{padding:5px 7px}
 .at-replies .at-cloud span{font-size:13px;padding:4px 6px}
 .st-key-atPage [class*="st-key-atPair"] button{padding:5px 2px!important;gap:4px}
 .st-key-atPage [class*="st-key-atPair"] button p{font-size:clamp(12px,3.3vw,14px)!important}
 .at-snacks{grid-template-columns:1fr}
}
</style>"""
TITLE = '<div class="sc-head"><small>MAIN MENU / ATTENDANCE</small><h1>Attendance</h1></div>'



def skeleton(slot):
    line = '<span class="at-shine"></span>'
    slot.html(STYLE + TITLE + f"""<div aria-busy="true" style="margin-top:16px">
    <div style="height:56px;width:260px;max-width:100%;padding-top:12px">{line}</div>
    <div class="at-band"><div class="at-ring" style="--yes:0%;--done:0%"></div>
    <div><small>Hosted by</small><b>{line}</b></div><div>{line}</div></div>
    <div class="at-tab-loading"><span>My RSVP</span><span>Group replies</span><span>Meals</span></div>
    <div class="at-box">{line}</div></div>""")


def summary(data, mid, stats):
    yes, _, _, no, waiting = stats
    size = max(1, yes+no+waiting)
    done = 100*(yes+no)/size
    meeting = data["meetings"][mid]
    host = data["homes"].get(meeting["host_household_id"],{}).get("display_name") or "To be confirmed"
    rows = "".join(f"<div><i></i>{text}<strong>{n}</strong></div>"
                   for text,n in [(YES,yes),(NO,no),(PENDING,waiting)])
    st.html(f"""<div class="at-band"><div class="at-ring" style="--yes:{100*yes/size}%;--done:{done}%">
    <div><strong>{int(done)}%</strong>replied</div></div>
    <div><div class="at-label">HOSTED BY</div><b>{escape(host)}</b>
    <small>{date.fromisoformat(meeting["meeting_date"]):%A %d %B} · Brisbane time</small></div>
    <div class="at-breakdown">{rows}</div></div>""")


def pair(key, labels, selected, targets):
    job = None
    with st.container(key="atPair"+key):
        for col, label, value in zip(st.columns(2),labels,(YES,NO)):
            token = ("atYes" if value==YES else "atAway")+key
            active = selected==value
            slot = col.empty()
            if slot.button(("✓  " if active else "") + label,key=token,type="primary" if active else "secondary",
                           disabled=active,width="stretch"):
                slot.button("Saving…",key="atBusy",disabled=True,width="stretch")
                job = (targets,value)
    return job


def badge(value):
    tone = {YES:"yes",NO:"no"}.get(value,"wait")
    return f'<span class="at-pill at-{tone}">{escape(value)}</span>'


def personal(data,mid,actor):
    me = actor["user_id"]
    family = data["family"]
    job = None
    if len(family)>1:
        with st.container(border=True):
            st.html(f'<b>Whole household · {len(family)}</b><div class="at-help">This updates everyone’s reply. You can change individual answers below.</div>')
            answers = {status(data,mid,k) for k in family}
            job = pair("all_"+mid,["All coming","All away"],
                       next(iter(answers)) if len(answers)==1 else None,family)
    for uid in sorted(family,key=lambda k:(k!=me,data["people"][k]["first_name"])):
        p = data["people"][uid]
        name = p["first_name"]
        who = "You" if uid==me else "Household member"
        reply = status(data,mid,uid)
        with st.container(border=True):
            left,right = st.columns([1,1],vertical_alignment="center")
            left.html(f'<div class="at-id"><i>{escape(name[:1].upper())}</i><div><b>{escape(name)}</b><small>{who}</small></div>{badge(reply)}</div>')
            with right:
                job = pair(mid+"_"+uid,["I'm coming","I'm not coming"] if uid==me else [YES,NO],reply,{uid}) or job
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
        if not chips:
            chips = '<span>None</span>'
        sections.append(f'<section><header>{badge(answer)}<b>{len(rows)}</b></header>'
                        f'<div class="at-cloud">{chips}</div></section>')
    st.html('<div class="at-replies">' + "".join(sections) + '</div>')


def meals(data, mid, stats):
    meeting = data["meetings"][mid]
    cards = "".join(f'<div class="at-box">{title}<strong>{count}</strong></div>'
                    for title, count in (("Coming", stats[0]), ("Pending", stats[4])))
    households = []
    for field in ("food_household_id", "second_food_household_id"):
        hid = meeting.get(field)
        if hid and hid not in households:
            households.append(hid)
    names = []
    for hid in households:
        name = data["homes"].get(hid, {}).get("display_name") or "To be confirmed"
        names.append(f'<div><i aria-hidden="true">{escape(name[:1].upper())}</i>'
                     f'<span>{escape(name)}</span></div>')
    content = "".join(names) or '<div>To be confirmed</div>'
    st.html(f'<div class="at-meals">{cards}</div>')
    st.html(f'<div class="at-box"><div class="at-over">BRINGING SNACKS</div>'
            f'<div class="at-snacks">{content}</div></div>')


@st.dialog("Choose a meeting", on_dismiss="ignore")
def choose_meeting(meetings, ids, selected):
    st.caption("Select a scheduled date · Brisbane time")
    with st.container(key="atDates", height=340 if len(ids)>6 else "content", border=False):
        previous = None
        for key in ids:
            m = meetings[key]
            day = date.fromisoformat(m["meeting_date"])
            month = day.strftime("%B %Y")
            if month != previous:
                st.caption(month)
                previous = month
            active = key == selected
            text = f"{day:%a %d %b} · {fmt(m['meeting_time'])}"
            if st.button(text, key=f"atDate_{key}", width="stretch",
                         icon=":material/check:" if active else ":material/calendar_today:",
                         type="primary" if active else "secondary"):
                st.session_state["attendance_date"] = key
                st.rerun()
    if st.button("Cancel", key="atCancelDate"):
        st.rerun()


@st.fragment
def panel(actor,data):
    meetings = data["meetings"]
    if not meetings:
        st.info("No upcoming gatherings are scheduled.")
        return
    def title(k):
        m = meetings[k]
        return date.fromisoformat(m["meeting_date"]).strftime("%a %d %b %Y")+" · "+fmt(m["meeting_time"])
    with st.container(key="atPage"):
        ids = sorted(meetings,key=lambda k:meetings[k]["meeting_date"])
        if st.session_state.get("attendance_date") not in ids:
            st.session_state.attendance_date = ids[0]
        mid = st.session_state["attendance_date"]
        if st.button(title(mid) + "  ▾", icon=":material/calendar_month:", key="atChoose",
                     width="content", help="Change meeting · Brisbane time"):
            choose_meeting(meetings, ids, mid)
        stats = totals(data,mid)
        summary(data,mid,stats)
        mine,replies,food = st.tabs(["My RSVP","Group replies","Meals"],key="attendance_tabs")
        with mine:
            job = personal(data,mid,actor)
        with replies:
            group(data,mid)
        with food:
            meals(data,mid,stats)
    if job:
        require_permission(actor,"update_attendance")
        try:
            features.require_attendance(actor)
            save(actor,data,mid,*job)
        except PermissionError:
            st.rerun()
        except ValueError as exc:
            st.toast(str(exc),icon="⚠️")
        except Exception:
            st.toast("Save unconfirmed. Refresh and check your response.",icon="⚠️")

        try:
            data.update(read(get_database(),actor))
        except Exception:
            st.rerun()
        st.rerun(scope="fragment")


def render(user,slot):
    require_permission(user,"view_attendance")
    try:
        data = page_cache.fetch("attendance",user,lambda: read(get_database(),user))
    except (PermissionError,ValueError) as exc:
        slot.error(str(exc))
        return
    except Exception:
        slot.error("Could not load attendance. Check your connection and select Refresh.")
        return
    with slot.container():
        st.html(STYLE + TITLE)
        panel(user,data)