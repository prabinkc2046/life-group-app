"""Attendance page for the Life Group app."""
from datetime import date
from html import escape
import streamlit as st
from modules import page_cache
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
.st-key-atPage [data-baseweb="tab-list"]{gap:0;justify-content:space-between}
.st-key-atPage button[data-baseweb="tab"]{flex:1;padding:9px 4px;min-height:44px}
.st-key-atPage [data-baseweb="tab-highlight"]{background:var(--primary)}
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
</style>"""
TITLE = '<div class="sc-head"><small>MAIN MENU / ATTENDANCE</small><h1>Attendance</h1></div>'



def skeleton(slot):
    line = '<span class="at-shine"></span>'
    slot.html(STYLE + TITLE + f"""<div aria-busy="true" style="margin-top:16px">
    Meeting · Brisbane time<div style="height:58px;padding-top:12px">{line}</div>
    <div class="at-band"><div class="at-ring" style="--yes:0%;--done:0%"></div>
    <div><small>Hosted by</small><b>{line}</b></div><div>{line}</div></div>
    <div style="padding:20px 0">My RSVP　 Group replies　 Meals</div>
    <div class="at-box">{line}</div></div>""")


def summary(data, mid, stats):
    yes, adults, kids, no, waiting = stats
    size = max(1, yes+no+waiting)
    done = 100*(yes+no)/size
    meeting = data["meetings"][mid]
    host = data["homes"].get(meeting["host_household_id"],{}).get("display_name") or "To be confirmed"
    rows = "".join(f"<div><i></i>{text}<strong>{n}</strong></div>"
                   for text,n in [(YES,yes),(NO,no),(PENDING,waiting)])
    st.html(f"""<div class="at-band"><div class="at-ring" style="--yes:{100*yes/size}%;--done:{done}%">
    <div><strong>{int(done)}%</strong>replied</div></div>
    <div><div class="at-label">HOSTED BY</div><b>{escape(host)}</b>
    <small>{adults} adult{'s' if adults!=1 else ''} · {kids} {'child' if kids==1 else 'children'} coming</small></div>
    <div class="at-breakdown">{rows}</div></div>""")


def pair(key, labels, selected, targets):
    job = None
    with st.container(key="atPair"+key):
        for col, label, value in zip(st.columns(2),labels,(YES,NO)):
            token = ("atYes" if value==YES else "atAway")+key
            active = selected==value
            slot = col.empty()
            if slot.button(label,key=token,type="primary" if active else "secondary",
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
        who = "You" if uid==me else "Child" if p["role"]=="Child" else "Adult"
        reply = status(data,mid,uid)
        with st.container(border=True):
            left,right = st.columns([1,1],vertical_alignment="center")
            left.html(f'<div class="at-id"><i>{escape(name[:1].upper())}</i><div><b>{escape(name)}</b><small>{who}</small></div>{badge(reply)}</div>')
            with right:
                job = pair(mid+"_"+uid,["I'm coming","I'm not coming"] if uid==me else [YES,NO],reply,{uid}) or job
    return job


def group(data,mid):
    for answer in (YES,NO,PENDING):
        rows = [p for uid,p in data["people"].items() if status(data,mid,uid)==answer]
        names = sorted(p["first_name"] for p in rows if p["role"]!="Child")
        kids = len(rows)-len(names)
        chips = "".join(f"<span>{escape(n)}</span>" for n in names)
        st.html(f'<div class="at-box">{badge(answer)}　<b>{len(rows)}</b><div class="at-cloud">{chips}</div><div class="at-help">Adults · {len(names)}　 Children · {kids}</div></div>')


def meals(data,mid,stats):
    m = data["meetings"][mid]
    names = [data["homes"].get(m.get(k),{}).get("display_name")
             for k in ("food_household_id","second_food_household_id")]
    cards = "".join(f'<div class="at-box">{label}<strong>{n}</strong></div>'
                    for label,n in zip(("Confirmed","Adults","Children"),stats[:3]))
    food = " and ".join(filter(None,names)) or "To be confirmed"
    st.html(f'<div class="at-meals">{cards}</div>')
    st.html(f'<div class="at-box"><div class="at-over">BRINGING FOOD</div><strong>{escape(food)}</strong><div class="at-help">Pending replies · {stats[4]}　 Use Refresh for the latest count.</div></div>')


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
        mid = st.selectbox("Meeting · Brisbane time",ids,format_func=title,key="attendance_date")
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