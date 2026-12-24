"""Member dashboard for the Brisbane life group."""
from datetime import date, timedelta
from html import escape

import streamlit as st
from modules import page_cache
from modules.attendance_store import read, status, totals, save, YES, NO
from modules.authentication import require_permission
from modules.database import get_database
from modules.schedule import today
from views.meeting_schedule import CSS, fmt
from views.sidebar import navigate
from views import worship, reflections
from modules import worship as songs, reflections as guides

STYLE = CSS + """
<style>
.lg-hero{background:radial-gradient(circle at 95% 0%,#357864,transparent 48%),#124b3d;
 color:white;border-radius:20px;padding:24px;margin:12px 0 16px}
.lg-hero small{display:inline-block;letter-spacing:.1em;font-weight:700;color:#103f34;
 background:#e8d4a7;border-radius:20px;padding:4px 12px}
.lg-date{font-size:clamp(22px,3vw,32px);font-weight:700;line-height:1.3;margin:10px 0 4px}
.lg-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:18px}
.lg-grid div{background:#ffffff17;border-radius:12px;padding:10px 14px}
.lg-grid b{display:block;font-size:17px;overflow-wrap:anywhere}
.lg-grid span{font-size:13px;color:#c7e6d7}
.lg-row{display:grid;grid-template-columns:80px 1fr;gap:12px;padding:12px 0;
 border-bottom:1px solid #e1ebe4;color:#164b3c;overflow-wrap:anywhere}
.lg-row small{display:block;color:#597367}
.lg-pill{display:inline-block;background:#e4f0e9;color:#103f34;border-radius:20px;
 padding:4px 12px;margin:0 6px 6px 0;font-weight:650;font-size:14px}
.sc-stats{display:grid!important;grid-template-columns:repeat(4,minmax(0,1fr))!important;gap:8px!important}
.sc-stat{min-width:0;text-align:center}
[class*="st-key-lgReply"],.st-key-lgMine,.st-key-lgNext,.st-key-lgSong,.st-key-lgGuide{
 background:#fff;border-radius:18px}
[class*="st-key-lgReply"] [data-testid="stHorizontalBlock"]{flex-wrap:nowrap;gap:8px}
[class*="st-key-lgReply"] [data-testid="stColumn"]{min-width:0;width:50%}
.st-key-lgQuick{display:grid!important;grid-template-columns:repeat(auto-fit,minmax(135px,1fr));gap:8px}
.st-key-lgQuick>div,.st-key-lgQuick button{width:100%!important}
.st-key-homeSaving button::before{content:"";width:14px;height:14px;border:2px solid currentColor;
 border-right-color:transparent;border-radius:50%;margin-right:8px;animation:homeSpin .7s linear infinite}
@keyframes homeSpin{to{transform:rotate(360deg)}}
@media(max-width:620px){.lg-hero{padding:17px}.lg-grid{grid-template-columns:1fr;gap:6px}
.lg-grid div{display:grid;grid-template-columns:72px 1fr;align-items:center;padding:8px 12px}
.sc-stat{padding:10px 2px!important;font-size:12px!important}}
@media(prefers-reduced-motion:reduce){.st-key-homeSaving button::before{animation:none}}
</style>"""

ANSWERS = (("I'm coming", ":material/check_circle:"), ("I'm not coming", ":material/cancel:"))


def cue(width):
    return (f'<span class="sc-line" role="status" aria-label="Loading" '
            f'style="display:inline-block;width:{width}%;height:.72em;vertical-align:middle"></span>')


def skeleton(slot, loading=True):
    """Create the permanent layout, reserving placeholders for cold reads."""
    fields = {}
    with slot.container():
        st.html(STYLE + '<div class="sc-head"><small>MAIN MENU / DASHBOARD</small></div>')
        fields["top"] = st.empty()
        if loading:
            fields["top"].html(overview())
        fields["attendance"] = st.empty()
        if loading:
            with fields["attendance"].container():
                with st.container():
                    st.html(counts())
                    with st.container(border=True, key="lgReply_loading"):
                        st.html('<div style="line-height:1.6"><strong>Your reply · </strong>'+cue(16)+'</div>')
                        for col, (label, icon) in zip(st.columns(2), ANSWERS):
                            col.button(label, icon=icon, disabled=True, width="stretch", key="loading_"+label)
        st.session_state.pop("dashboard_meeting", None)
        with st.container(key="lgQuick"):
            st.button("Household replies", icon=":material/groups:", on_click=open_attendance, width="stretch")
            st.button("Roster", icon=":material/assignment_ind:", on_click=navigate, args=("roster",),
                      width="stretch", key="quick_roster")
            st.button("Schedule", icon=":material/calendar_month:", on_click=navigate, args=("schedule",),
                      width="stretch", key="quick_schedule")
            st.button("Worship", icon=":material/music_note:", on_click=worship.go,
                      width="stretch", key="quick_worship")
            st.button("Discussion", icon=":material/menu_book:", on_click=reflections.go,
                      width="stretch", key="quick_guide")
        for col, key, card, title, subtitle, button, route in zip(
            st.columns(2), ("mine", "next"), ("lgMine", "lgNext"),
            ("Your responsibilities", "After this meeting"),
            ("Your leadership and your household’s hosting and food duties",
             "The next four scheduled gatherings"),
            ("View roster", "View schedule"), ("roster", "schedule")
        ):
            with col.container(border=True, key=card):
                st.subheader(title)
                st.caption(subtitle)
                with st.container(height=300, border=False):
                    fields[key] = st.empty()
                    if loading:
                        fields[key].html("".join(
                            f'<div class="lg-row"><div>{cue(60)}</div><div>{cue(w)}</div></div>'
                            for w in (75,55,68)))
                st.button(button, on_click=navigate, args=(route,), width="stretch")
        with st.container(border=True, key="lgSong"):
            st.subheader("Weekly worship")
            fields["song"] = st.empty()
            if loading:
                fields["song"].html(cue(42))
            st.button("Open weekly worship", on_click=worship.go, width="stretch")
        with st.container(border=True, key="lgGuide"):
            st.subheader("Questions & reflections")
            fields["guide"] = st.empty()
            if loading:
                fields["guide"].html(cue(45))
            st.button("Open discussion guide", on_click=reflections.go, width="stretch")
        with st.expander("My household and group totals"):
            fields["home"] = st.empty()
            if loading:
                fields["home"].html(cue(42))
    return fields


def duties(m, uid, hid):
    roles = []
    if uid == m["leader_user_id"]:
        roles.append("Lead")
    if uid == m.get("co_leader_user_id"):
        roles.append("Co-lead")
    if hid and hid == m["host_household_id"]:
        roles.append("Host")
    if hid and hid in (m["food_household_id"], m.get("second_food_household_id")):
        roles.append("Bring food")
    return roles


def names(data, m):
    def labels(table, field, keys):
        values = [data[table].get(m[k], {}).get(field) or "To confirm"
                  for k in keys if m.get(k)]
        return escape(" & ".join(values) or "To confirm")
    return (labels("homes","display_name",["host_household_id"]),
            labels("people","first_name",["leader_user_id","co_leader_user_id"]),
            labels("homes","display_name",["food_household_id","second_food_household_id"]))


def overview(data=None, user=None, items=None, saturday=None):
    loading = data is None
    name = cue(25) if loading else escape(data["people"][user["user_id"]]["first_name"])
    label = "NEXT MEETING"
    day_text, clock = cue(54), cue(13)
    values = [cue(w) for w in (66,48,72)]
    if not loading:
        state = data["states"].get(saturday.isoformat())
        notice = {"Week Off":"Week off", "Cancelled":"Meeting cancelled",
                  None:"No meeting listed"}.get(state)
        if notice:
            label = f"{saturday:%d %b} · {notice}  /  NEXT MEETING"
        if items:
            _, m = items[0]
            day = date.fromisoformat(m["meeting_date"])
            if day == saturday:
                label = "THIS SATURDAY"
            day_text = day.strftime("%A, %d %B %Y")
            clock = fmt(m["meeting_time"])
            values = names(data, m)
        else:
            day_text, clock = "No upcoming meetings", "Check back later"
            values = ["—"] * 3
    cards = "".join(f'<div><span>{title}</span><b>{value}</b></div>'
                    for title,value in zip(("Hosting","Leading","Food"),values))
    return f"""<div class="sc-head"><h1>Welcome, {name}</h1></div>
    <div class="lg-hero"><small>{label}</small>
    <div class="lg-date">{day_text}</div>{clock} · Brisbane
    <div class="lg-grid">{cards}</div></div>"""


def counts(data=None, mid=None):
    if data is None:
        numbers = [cue(35)] * 4
    else:
        yes, adults, kids, _, pending = totals(data,mid)
        numbers = (yes, adults, kids, pending)
    stats = "".join(f'<div class="sc-stat">{title}<b>{n}</b></div>'
                    for title,n in zip(("Coming","Adults","Children","Pending"),numbers))
    return '<div class="sc-stats">'+stats+'</div>'


def open_attendance():
    if st.session_state.get("dashboard_meeting"):
        st.session_state.attendance_date = st.session_state.dashboard_meeting
    navigate("attendance")


@st.fragment
def reply(data, user, mid):
    uid = user["user_id"]
    current = status(data, mid, uid)
    pending = f"dashboard_pending_{mid}_{uid}"
    action = st.session_state.pop(pending, None)
    st.html(counts(data, mid))
    with st.container(border=True, key="lgReply"):
        st.markdown(f"**Your reply · {current}**")
        for col, (label, icon), value in zip(st.columns(2), ANSWERS, [YES, NO]):
            saving = action == value
            col.button(
                "Saving…" if saving else label,
                icon=None if saving else icon,
                key="homeSaving" if saving else f"home_{mid}_{value}",
                width="stretch",
                type="primary" if current == value or saving else "secondary",
                disabled=bool(action) or current == value,
                on_click=st.session_state.update, args=({pending: value},),
            )
    if action:
        require_permission(user, "update_attendance")
        try:
            save(user, data, mid, {uid}, action)
            fresh = read(get_database(), user)
            if fresh["meetings"].get(mid) != data["meetings"][mid]:
                raise ValueError("Meeting changed. Refresh to see the latest schedule.")
            data.update(fresh)
        except (PermissionError, ValueError) as exc:
            st.toast(str(exc), icon="⚠️")
        except Exception:
            st.toast("Reply unconfirmed. Refresh to check before retrying.", icon="⚠️")
        st.rerun(scope="fragment")


def plans(data,user,items,saturday):
    uid = user["user_id"]
    hid = data["people"][uid]["household_id"]
    mine, upcoming = [], []
    for mid,m in items:
        day = date.fromisoformat(m["meeting_date"])
        weeks = (day-saturday).days//7
        when = "This week" if weeks==0 else "Next week" if weeks==1 else f"In {weeks} weeks"
        stamp = f'<div><b>{day:%d %b}</b><small>{when}</small></div>'
        roles = duties(m,uid,hid)
        if roles:
            pills = "".join(f'<span class="lg-pill">{role}</span>' for role in roles)
            mine.append(f'<div class="lg-row">{stamp}<div>{pills}</div></div>')
        if mid != items[0][0] and len(upcoming)<4:
            host, lead, food = names(data,m)
            upcoming.append(f'<div class="lg-row">{stamp}<div><b>{host} · {fmt(m["meeting_time"])}</b>'
                            f'<small>Leading · {lead}<br>Food · {food}</small></div></div>')
    return ("".join(mine) or "No upcoming duties assigned.",
            "".join(upcoming) or "No later meetings scheduled.")


class DashboardRead:
    """Extend the attendance reader's single request with public material only."""

    def __init__(self, db):
        self.db = db
        self.cards = {}
        self.tabs = (songs.TAB, guides.TAB)

    def values_batch_get(self, ranges):
        def fetch(tabs):
            # Both sheets start with meeting ID and four published fields.
            # Exclude draft columns and editor identifiers.
            response = self.db.values_batch_get(list(ranges) + [t+"!A:E" for t in tabs])
            results = response["valueRanges"]
            if len(results) != len(ranges)+len(tabs):
                raise ValueError("Incomplete dashboard response.")
            for tab, result in zip(tabs, results[len(ranges):]):
                self.cards[tab] = result.get("values", [])
            return {"valueRanges": results[:len(ranges)]}

        try:
            return fetch(self.tabs)
        except Exception as exc:
            # Sheets rejects an entire batch if a first-use tab is missing.
            # Do not retry rate limits or authentication failures.
            if getattr(getattr(exc, "response", None), "status_code", None) != 400:
                raise
            existing = {sheet.title for sheet in self.db.worksheets()}
            available = [tab for tab in self.tabs if tab in existing]
            for tab in self.tabs:
                if tab not in existing:
                    self.cards[tab] = []
            return fetch(available)


def material(field, mid, grid, schema, view):
    if not mid:
        field.caption("No upcoming meeting scheduled.")
        return
    headers = schema.HEADER[:5]
    if grid and grid[0] != headers:
        field.caption("Check the column headings in " + schema.TAB + ".")
        return
    rows = [row for row in grid[1:] if row and row[0] == mid]
    if len(rows)>1:
        field.caption("Duplicate meeting in " + schema.TAB + ".")
        return
    record = dict(zip(headers,list(rows[0])+[""]*5)) if rows else {}
    with field.container():
        st.html(view.STYLE)
        view.show(record, compact=True)


def render(user, slot, fields=None):
    require_permission(user, "view_dashboard")
    if fields is None:
        fields = skeleton(slot)
    try:
        def load_page():
            source = DashboardRead(get_database())
            return read(source, user), source.cards
        data, cards = page_cache.fetch("dashboard",user,load_page)
        now = today()
        saturday = now + timedelta(days=(5-now.weekday())%7)
        items = sorted(data["meetings"].items(), key=lambda pair: pair[1]["meeting_date"])
        top = overview(data, user, items, saturday)
        mine, upcoming = plans(data, user, items, saturday)
    except (PermissionError, ValueError) as exc:
        slot.error(str(exc))
        return
    except Exception:
        slot.error("Could not load the dashboard. Check Google Sheets and select Refresh.")
        return
    fields["top"].html(top)
    fields["mine"].html(mine)
    fields["next"].html(upcoming)
    with fields["home"].container():
        hid = data["people"][user["user_id"]]["household_id"]
        if hid:
            st.text(", ".join(p["first_name"] for p in data["people"].values()
                              if p["household_id"]==hid))
        homes = [h for h in data["homes"].values() if h["is_active"]]
        st.caption(f'{len(data["people"])} members · {len(homes)} households · '
                   f'{sum(bool(h["can_host"]) for h in homes)} volunteer hosts')
    with fields["attendance"].container():
        if items:
            mid = items[0][0]
            reply(data, user, mid)
            st.session_state.dashboard_meeting = mid
        else:
            st.caption("Attendance will open when a meeting is scheduled.")
    mid = items[0][0] if items else None
    material(fields["song"], mid, cards[songs.TAB], songs, worship)
    material(fields["guide"], mid, cards[guides.TAB], guides, reflections)