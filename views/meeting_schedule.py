"""Calendar, annual setup and one-meeting exceptions."""
from calendar import month_name
from datetime import date, time, timedelta
from html import escape
import streamlit as st
from modules import page_cache
from modules.authentication import require_permission, has_permission
from modules.database import get_database
from modules.schedule import STATES, today, read, save, events, plan

HEIGHT = 640
CSS = """
<style>
.sc-head small{color:#517667;letter-spacing:.08em;font-weight:650}
.sc-head h1{font-size:clamp(26px,4vw,35px);padding:6px 0;line-height:1.25}
.sc-head p{font-size:15px;color:#61776c;margin:0 0 18px}
.sc-stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}
.sc-stat{padding:15px 16px;border:1px solid #dae6df;border-radius:16px;background:white;
 font-size:14px;color:#526e61;height:102px;box-sizing:border-box}
.sc-stat b{font-size:29px;display:block;color:#185c4a;line-height:44px}
.sc-stat:first-child{background:#185c4a;color:#daeee5}.sc-stat:first-child b{color:white}
.sc-panel{margin-top:16px;border:1px solid #dce7df;background:white;padding:20px;
 border-radius:16px;box-sizing:border-box;overflow:hidden}
.sc-line{height:18px;border-radius:7px;background:linear-gradient(105deg,#e4ece6 25%,
 #f6faf7 44%,#e4ece6 62%);background-size:220% 100%;animation:sc-load 1.5s linear infinite}
.sc-event{display:flex;gap:14px;align-items:center;min-height:78px;
 border-bottom:1px solid #e6ede8;padding:10px 0;color:#173b32}
.sc-date{width:54px;flex:none;border-radius:12px;background:#eef5f0;text-align:center;
 font-size:11px;letter-spacing:.06em;font-weight:bold;padding:6px}
.sc-date b{display:block;font-size:21px;line-height:24px}
.sc-text{flex:1;min-width:0;overflow-wrap:anywhere}
.sc-text small{display:block;color:#62796e}
.sc-pill{font-size:12px;background:#e4f3e9;color:#196247;border-radius:18px;padding:5px 9px}
.sc-1{background:#fbf2dc;color:#76571d}.sc-2{background:#fbe9e5;color:#953b35}
.st-key-sc_panel{background:white;scrollbar-gutter:stable}
.st-key-sc_panel button:hover{transform:none}
.st-key-sc_panel button[kind*="primary" i]:disabled:before,
.st-key-sc_panel [data-testid="stFormSubmitButton"] button:disabled:before{
 content:"";display:inline-block;width:15px;height:15px;border:2px solid currentColor;
 border-right-color:transparent;border-radius:50%;margin-right:8px;animation:sc-spin .75s linear infinite}
@keyframes sc-load{to{background-position:-220% 0}}
@keyframes sc-spin{to{transform:rotate(360deg)}}
@media(max-width:650px){.sc-stat{font-size:11px;padding:12px 2px;text-align:center;height:85px}
.sc-stats{gap:4px}.sc-event{gap:7px}.sc-pill{font-size:11px;padding:4px 6px}
.sc-date{width:42px}.st-key-sc_panel button[data-baseweb=tab]{padding:5px}}
@media(prefers-reduced-motion:reduce){.sc-line,.st-key-sc_panel button:disabled:before{animation:none!important}}
</style>
"""


SCHEDULE_STYLE = """
<style>
.ms-strip{display:grid;grid-template-columns:1.65fr repeat(4,1fr);border:1px solid #dae6df;
border-radius:18px;background:white;overflow:hidden;color:#183b32;box-shadow:var(--shadow)}
.ms-strip>div{padding:18px;display:flex;flex-direction:column;justify-content:center;gap:6px;min-width:0}
.ms-strip .ms-next{background:linear-gradient(115deg,#103f34,#206451);color:white}
.ms-next span{color:#ffdb9f;font-size:11px;letter-spacing:1.5px;font-weight:700}
.ms-next b{font-size:21px;line-height:1.2}
.ms-next small{font-size:13px;color:#e0f3e9}
.ms-total{border-left:1px solid #e5ede8;font-size:14px;color:#51695e}
.ms-total b{font-size:28px;line-height:1.1;color:#183b32}
.ms-total span:before{content:"";display:inline-block;background:#218765;width:8px;height:8px;
border-radius:50%;margin-right:6px}
.ms-total:nth-child(3) span:before{background:#c69b57}
.ms-total:nth-child(4) span:before{background:#c45c5c}
.ms-total:last-child span:before{background:#758c9a}
.ms-total .sc-line,.ms-next .sc-line{width:55%;height:20px}
.ms-next .sc-line{opacity:.55}
.ms-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,355px),1fr));gap:16px;align-items:start}
.ms-month{border:1px solid #dfe8e2;border-radius:16px;background:white;overflow:hidden;color:#183b32}
.ms-month-title{display:flex;align-items:center;justify-content:space-between;padding:13px 16px;background:#edf4ef}
.ms-month-title b{font-size:17px}.ms-month-title small{color:#51695e;font-size:13px}
.ms-entry{display:grid;grid-template-columns:40px minmax(0,1fr) auto;gap:12px;align-items:center;
border-top:1px solid #e6ede8;padding:15px 14px;overflow-wrap:anywhere}
.ms-entry time{font-size:21px;font-weight:700;line-height:42px;text-align:center;background:#f2f5f2;border-radius:12px}
.ms-entry.ms-soon{background:#f4fbf6;box-shadow:inset 3px 0 #218765}
.ms-soon time{background:#185c4a;color:white}
.ms-entry strong{display:block;font-size:15px;line-height:1.35}
.ms-entry small{display:block;font-size:13px;line-height:1.5;color:#52685f;margin-top:3px}
.ms-tag{border-radius:30px;padding:5px 9px;font-weight:650;font-size:12px;white-space:nowrap}
.ms-s0{background:#e1f4e9;color:#135741}.ms-s1{background:#fff3d8;color:#805214}
.ms-s2{background:#fcebe8;color:#913f37}
.ms-entry em{font-style:normal;font-size:11px;font-weight:750;color:#185c4a;letter-spacing:1px}
.st-key-sc_panel:has(.ms-year) [role="tablist"]{gap:5px;overflow-x:auto}
.st-key-sc_panel:has(.ms-year) [role="tab"]{padding:8px 12px;min-height:44px}
.st-key-sc_panel:has(.ms-year) [data-baseweb="tab-highlight"]{background:#185c4a}
.ms-year{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;
font-size:13px;color:#51695e;margin:4px 0}
@media(max-width:850px){
.ms-strip{grid-template-columns:repeat(4,minmax(0,1fr))}
.ms-strip .ms-next{grid-column:1/-1;display:flex;flex-flow:row wrap;justify-content:space-between;align-items:center;padding:15px}
.ms-next b{font-size:18px}.ms-strip .ms-total{padding:14px 4px;text-align:center;font-size:clamp(10px,2.8vw,13px)}
.ms-total b{font-size:22px}.ms-total span:before{display:none}
.ms-entry{padding:13px 9px;gap:8px;grid-template-columns:35px minmax(0,1fr) auto}
.ms-entry strong{font-size:14px}.ms-tag{font-size:11px;padding:5px 7px}
.st-key-sc_panel:has(.ms-year) [role="tablist"]{display:grid!important;grid-template-columns:repeat(2,1fr);height:auto}
.st-key-sc_panel:has(.ms-year) [role="tab"]{width:100%;padding:4px;border-radius:10px}
.st-key-sc_panel:has(.ms-year) [role="tab"] p{font-size:13px}
.st-key-sc_panel:has(.ms-year) [role="tab"][aria-selected="true"]{background:#e4f0e9}
.st-key-sc_panel:has(.ms-year) [data-baseweb="tab-highlight"]{display:none}}
</style>"""


def next_id(items):
    now = today().isoformat()
    return next((m["meeting_id"] for m in items
                 if m["status"]=="Scheduled" and m["meeting_date"]>=now), None)


def header(items=None):
    line = '<div class="sc-line"></div>'
    next_text, clock = line, "Brisbane time"
    if items is not None:
        key = next_id(items)
        meeting = next((m for m in items if m["meeting_id"]==key), None)
        if meeting:
            next_text = date.fromisoformat(meeting["meeting_date"]).strftime("%a, %d %b")
            clock = fmt(meeting["meeting_time"])+" · Brisbane"
        else:
            next_text, clock = "None upcoming", "In the selected year"
    cards = ""
    for label,state in zip(["Meetings","Weeks off","Cancelled","Saturdays"],[*STATES,None]):
        count = line
        if items is not None:
            n = sum(m["status"]==state if state else m["meeting_id"].startswith("SAT_") for m in items)
            count = f"<b>{n}</b>"
        cards += f'<div class="ms-total"><span>{label}</span>{count}</div>'
    return CSS + SCHEDULE_STYLE + f"""<div class="sc-head"><small>MAIN MENU / MEETING SCHEDULE</small>
    <h1>Meeting Schedule</h1><p>Brisbane time · Cancelling a meeting keeps the rest of the cycle in place.</p>
    </div><div class="ms-strip"><div class="ms-next"><span>NEXT MEETING</span>
    <b>{next_text}</b><small>{clock}</small></div>{cards}</div>"""


def skeleton(slot):
    row = '<div class="ms-entry"><div class="sc-line"></div><div class="sc-line" style="width:65%"></div></div>'
    month = '<div class="ms-month"><div class="ms-month-title"><div class="sc-line" style="width:35%"></div></div>'+row*4+'</div>'
    slot.html(header()+f"""<div class="sc-panel" role="status" aria-label="Loading schedule">
    Calendar year<div class="sc-line" style="margin:10px 0 20px;width:18%"></div>
    <strong>Calendar</strong><div class="ms-year">Month · Show</div>
    <div class="ms-grid">{month*2}</div></div>""")


def fmt(value):
    return time.fromisoformat(value or "16:00").strftime("%I:%M %p").lstrip("0")


def calendar(items, cycle, year):
    if not cycle:
        st.info(f"No schedule published for {year} yet.")
        return
    left,right = st.columns(2)
    month = left.selectbox("Month",range(13),format_func=lambda i:month_name[i] if i else "All months",
                           key=f"sc_month{year}")
    state = right.selectbox("Show",["All dates","Upcoming",*STATES],key=f"sc_status{year}")
    rows = {}
    upcoming = next_id(items)
    for m in items:
        d = date.fromisoformat(m["meeting_date"])
        status = m["status"]
        if month and d.month!=month or state in STATES and status!=state or state=="Upcoming" and d<today():
            continue
        mid = m["meeting_id"]
        detail = "Special gathering"
        if mid.startswith("SAT_"):
            original = date.fromisoformat(mid[4:])
            period = int(cycle["weeks_on"])+int(cycle["weeks_off"])
            wk = ((original-date.fromisoformat(cycle["start_date"])).days//7)%period+1
            detail = f"Week {wk}"
            if original!=d:
                detail += original.strftime(" · Moved from %d %b")
        if m["notes"]:
            detail += " · "+escape(str(m["notes"]))
        title = d.strftime("%A")
        if status=="Scheduled":
            title += " · "+fmt(m["meeting_time"])
        if d.month not in rows:
            rows[d.month] = []
        soon = mid == upcoming
        flag = '<em>UP NEXT</em>' if soon else ''
        rows[d.month].append(f"""<div class="ms-entry{' ms-soon' if soon else ''}">
        <time datetime="{d.isoformat()}">{d:%d}</time><div>{flag}<strong>{title}</strong>
        <small>{detail}</small></div><span class="ms-tag ms-s{STATES.index(status)}">{status}</span></div>""")
    if rows:
        cards = []
        for number, entries in rows.items():
            count = len(entries)
            cards.append(f'<section class="ms-month"><div class="ms-month-title"><b>{month_name[number]} {year}</b>'
                         f'<small>{count} date{"s" if count!=1 else ""}</small></div>{"".join(entries)}</section>')
        st.html('<div class="ms-grid">'+"".join(cards)+'</div>')
    else:
        st.caption("No dates match these filters.")


def submit(key, label):
    slot = st.empty()
    with slot:
        clicked = st.form_submit_button(label,type="primary",key="sc_btn_"+key,width="stretch")
    if clicked:
        with slot:
            st.form_submit_button("Saving…",disabled=True,key="sc_busy_"+key,type="primary",width="stretch")
    return clicked


def annual(data, year, cycle):
    jan,dec = date(year,1,1),date(year,12,31)
    first = jan+timedelta(days=(5-jan.weekday())%7)
    last = dec-timedelta(days=(dec.weekday()-5)%7)
    token = str(year)+(cycle or {}).get("updated_at","")
    if cycle:
        first = date.fromisoformat(cycle["start_date"])
        last = date.fromisoformat(cycle["end_date"])
        st.caption("Published cycle. You can extend or shorten the season. The default time applies to new dates only.")
    with st.container(key="sc_plan"+token):
        a,b,c = st.columns(3)
        start = a.date_input("First Saturday",first,min_value=jan,max_value=dec,
                             disabled=bool(cycle),format="DD/MM/YYYY")
        end = b.date_input("Last Saturday",last,min_value=jan,max_value=dec,format="DD/MM/YYYY")
        clock = c.time_input("Default time",time.fromisoformat((cycle or {}).get("meeting_time","16:00")))
        a,b = st.columns(2)
        on = a.number_input("Weeks on",1,52,int((cycle or {}).get("weeks_on",3)),disabled=bool(cycle))
        off = b.number_input("Weeks off",0,52,int((cycle or {}).get("weeks_off",1)),disabled=bool(cycle))
        preview = st.button("Preview schedule",width="stretch",key="preview"+token)
    if preview:
        try:
            args = (start,end,clock,on,off)
            additions,removed,table = plan(data,year,*args)
        except ValueError as error:
            st.warning(str(error))
            return
        st.session_state.sc_preview = (token,args)
    saved = st.session_state.get("sc_preview")
    if not saved or saved != (token,(start,end,clock,on,off)):
        return
    args = saved[1]
    additions,removed,table = plan(data,year,*args)
    first,end,clock,on,off = args
    st.write(f"**Preview · {first:%d %b} – {end:%d %b %Y} · {fmt(clock.isoformat())}**")
    st.caption(f"{on} on / {off} off · {len(additions)} new dates · {len(removed)} cancellations. "
               "After changing the fields, preview again before saving.")
    st.dataframe(table,hide_index=True,width="stretch",height=240)
    if removed:
        st.warning("Shortening cancels the listed dates and preserves their records. Extending later keeps them cancelled until restored individually.")
    with st.form("sc_publish"+token+str(args),border=False):
        ok = st.checkbox("I reviewed these dates and want to publish this preview.")
        if submit("publish"+token,"Save annual settings" if cycle else "Generate schedule"):
            return dict(kind="annual",year=year,args=args) if ok else "Confirm the preview before publishing."


def editor(items,year):
    choices = {m["meeting_id"]:m for m in items if m["meeting_date"]>=today().isoformat()}
    if not choices:
        st.info("No upcoming dates to edit in this year.")
        return
    def label(mid):
        m = choices[mid]
        return date.fromisoformat(m["meeting_date"]).strftime("%a %d %b %Y")+" · "+m["status"]
    mid = st.selectbox("Choose a date", list(choices),format_func=label,key=f"sc_choose{year}")
    m = choices[mid]
    token = mid+m["updated_at"]
    state = st.radio("Status",STATES,index=STATES.index(m["status"]),horizontal=True,key="sc_state"+token)
    with st.form("sc_edit"+token+state,border=False):
        if state=="Cancelled":
            st.info("Only this meeting will be cancelled. Its date, time, notes and assignments will be retained.")
            ok = st.checkbox("Confirm cancellation of "+label(mid))
            if submit("cancel"+token,"Cancel this meeting"):
                if not ok:
                    return "Please confirm the selected cancellation."
                return dict(kind="edit",year=year,id=mid,status=state)
        else:
            a,b = st.columns(2)
            day = a.date_input("Meeting date",date.fromisoformat(m["meeting_date"]),
                               min_value=max(today(),date(year,1,1)),max_value=date(year,12,31),
                               format="DD/MM/YYYY")
            clock = b.time_input("Time",time.fromisoformat(m["meeting_time"] or "16:00"))
            note = st.text_input("Notes visible to the group",m["notes"])
            if submit("update"+token,"Save this date"):
                return dict(kind="edit",year=year,id=mid,status=state,day=day,clock=clock,note=note)


def special(year, cycle):
    token = str(year)+str(st.session_state.get("sc_special_n",0))
    with st.form("sc_special"+token,border=False):
        st.caption("Add a gathering on a free date. For an existing week off, use Manage meetings.")
        day = st.date_input("Gathering date",None,min_value=max(today(),date(year,1,1)),
                            max_value=date(year,12,31),format="DD/MM/YYYY")
        clock = st.time_input("Start time",time.fromisoformat(cycle["meeting_time"]))
        note = st.text_input("Gathering name",placeholder="Christmas dinner")
        if submit("extra"+token,"Add gathering"):
            if not day:
                return "Select a gathering date."
            return dict(kind="special",year=year,day=day,clock=clock,note=note)


@st.fragment
def panel(user,data):
    now = today().year
    years = sorted({int(k) for k in data["years"]}|set(range(now,now+6)))
    bar = st.empty()
    job = None
    with st.container(height=HEIGHT,border=True,key="sc_panel"):
        year = st.selectbox("Calendar year",years,index=years.index(now),key="sc_year")
        items = events(data,year)
        cycle = data["years"].get(str(year))
        bar.html(header(items))
        pattern = (f'{int(cycle["weeks_on"])} on · {int(cycle["weeks_off"])} off' if cycle else "No cycle yet")
        st.html(f'<div class="ms-year"><b>{year} calendar</b><span>{pattern}</span></div>')
        tabs = ["Calendar"]
        if year>=now and has_permission(user,"manage_annual_cycles"):
            tabs.append("Annual settings" if cycle else "Generate schedule")
        if year>=now and cycle and has_permission(user,"manage_meetings"):
            tabs.extend(["Manage meetings","Special gathering"])
        for name,tab in zip(tabs,st.tabs(tabs,key=f"sc_tabs{year}_{bool(cycle)}")):
            with tab:
                if name=="Calendar":
                    calendar(items,cycle,year)
                elif name=="Manage meetings":
                    job = editor(items,year) or job
                elif name=="Special gathering":
                    job = special(year,cycle) or job
                else:
                    job = annual(data,year,cycle) or job
    if not job:
        return
    try:
        if isinstance(job,str):
            raise ValueError(job)
        save(user,data,job)
    except PermissionError:
        st.rerun()
    except ValueError as exc:
        st.toast(str(exc),icon="⚠️")
    except Exception:
        st.toast("Save unconfirmed. Refresh and check before trying again.",icon="⚠️")
    else:
        st.session_state.pop("sc_preview",None)
        st.session_state.sc_special_n = st.session_state.get("sc_special_n",0)+1
        try:
            data.update(read(get_database(),user))
            st.toast("Meeting cancelled. Other dates are unchanged." if job.get("status")=="Cancelled"
                     else "Schedule saved.",icon="✅")
        except Exception:
            st.rerun()
    st.rerun(scope="fragment")


def render(user,slot):
    require_permission(user,"view_roster")
    try:
        data = page_cache.fetch("schedule",user,lambda: read(get_database(),user))
    except (ValueError,PermissionError) as exc:
        slot.error(str(exc))
        return
    except Exception:
        slot.error("Could not load the schedule. Check the worksheets and select Refresh.")
        return
    with slot.container():
        panel(user,data)