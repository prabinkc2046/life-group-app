"""Member dashboard for the Brisbane life group."""
from modules.roster import lead_home
from datetime import date, timedelta
from html import escape
from urllib.parse import urlencode

import streamlit as st
from modules import page_cache, settings as features
from modules.attendance_store import read, status, totals, save, YES, NO
from modules.authentication import require_permission
from modules.database import get_database
from modules.schedule import today
from views.meeting_schedule import CSS, fmt
from views import weekly_worship, reflections
from modules import worship as songs, reflections as guides

STYLE = CSS + """
<style>
.lg-grid a.lg-directions,.lg-row a.lg-directions{grid-column:1/-1;display:flex;
 flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px 12px;
 min-height:44px;margin-top:8px;padding-top:8px;text-decoration:none!important}
.lg-grid a.lg-directions{color:#fff!important;border-top:1px solid #ffffff2b}
.lg-row a.lg-directions{color:#355e50!important;border-top:1px solid #e1ebe4}
.lg-grid a.lg-directions span.lg-address,.lg-row a.lg-directions span.lg-address{
 flex:1 1 150px;min-width:0;font-size:14px;line-height:1.45;color:inherit;
 overflow-wrap:anywhere}
.lg-grid a.lg-directions span.lg-go,.lg-row a.lg-directions span.lg-go{
 flex:none;font-size:13px;font-weight:700;line-height:1;padding:9px 14px;
 border-radius:20px;color:#103f34}
.lg-grid a.lg-directions span.lg-go{background:#e8d4a7}
.lg-row a.lg-directions span.lg-go{background:#e4f0e9}
.lg-directions:focus-visible{outline:2px solid currentColor;outline-offset:3px;border-radius:4px}
.lg-hero{background:radial-gradient(circle at 95% 0%,#357864,transparent 48%),#124b3d;
 color:white;border-radius:20px;padding:24px;margin:12px 0 16px}
.lg-hero small{display:inline-block;letter-spacing:.1em;font-weight:700;color:#103f34;
 background:#e8d4a7;border-radius:20px;padding:4px 12px}
.lg-date{font-size:clamp(22px,3vw,32px);font-weight:700;line-height:1.3;margin:10px 0 4px}
.lg-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:18px}
.lg-grid div{background:#ffffff17;border-radius:12px;padding:10px 14px}
.lg-grid b{display:block;font-size:17px;line-height:1.5;overflow-wrap:anywhere}
.lg-grid span{font-size:13px;color:#c7e6d7}
.lg-row{display:grid;grid-template-columns:80px 1fr;gap:12px;padding:12px 0;
 border-bottom:1px solid #e1ebe4;color:#164b3c;overflow-wrap:anywhere}
.lg-row small{display:block;color:#597367}
.lg-pill{display:inline-block;background:#e4f0e9;color:#103f34;border-radius:20px;
 padding:4px 12px;margin:0 6px 6px 0;font-weight:650;font-size:14px}
.sc-stats{display:grid!important;grid-template-columns:repeat(2,minmax(0,1fr))!important;gap:8px!important}
.sc-stat{min-width:0;text-align:center}
[class*="st-key-lgReply"],.st-key-lgMine,.st-key-lgNext,.st-key-lgSong,.st-key-lgGuide{
 background:#fff;border-radius:18px}
[class*="st-key-lgReply"] [data-testid="stHorizontalBlock"]{flex-wrap:nowrap;gap:8px}
[class*="st-key-lgReply"] [data-testid="stColumn"]{min-width:0;width:50%}
.lg-tabs{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.lg-tabs a{display:block;text-align:center;padding:11px 8px;border-radius:12px;
 background:#e4f0e9;color:#103f34!important;font-weight:700;text-decoration:none!important}
.lg-tabs a:hover{background:#d3e7dc}
.lg-tabs a:focus-visible{outline:3px solid #357864;outline-offset:2px}
#weekly-worship,#discussion{scroll-margin-top:72px}
[data-testid="stMain"]{scroll-behavior:smooth}
.st-key-homeSaving button::before{content:"";width:14px;height:14px;border:2px solid currentColor;
 border-right-color:transparent;border-radius:50%;margin-right:8px;animation:homeSpin .7s linear infinite}
@keyframes homeSpin{to{transform:rotate(360deg)}}
@media(max-width:620px){.lg-hero{padding:17px}.lg-grid{grid-template-columns:1fr;gap:6px}
.lg-grid div{display:grid;grid-template-columns:72px 1fr;align-items:center;padding:8px 12px}
.sc-stat{padding:10px 2px!important;font-size:12px!important}}
@media(prefers-reduced-motion:reduce){.st-key-homeSaving button::before{animation:none}
[data-testid="stMain"]{scroll-behavior:auto}}
</style>"""

ANSWERS = (("I'm coming", ":material/check_circle:"), ("I'm not coming", ":material/cancel:"))

# In-page links: they scroll down the dashboard instead of changing page.
TABS = ('<nav class="lg-tabs" aria-label="Jump to">'
        '<a href="#weekly-worship">🎵 Worship</a>'
        '<a href="#discussion">📖 Discussion</a></nav>')

ROLE_TEXT = {"Lead": "Your household leads", "Co-lead": "You’re co-leading",
             "Host": "You’re hosting", "Bring food": "Your household brings snacks"}


def cue(width):
    return (f'<span class="sc-line" role="status" aria-label="Loading" '
            f'style="display:inline-block;width:{width}%;height:.72em;vertical-align:middle"></span>')


def skeleton(slot, loading=True, *, flags=None):
    """Create the permanent layout, reserving placeholders for cold reads."""
    flags = flags or {}
    fields = {}
    with slot.container():
        st.html(STYLE + '<div class="sc-head"><small>MAIN MENU / DASHBOARD</small></div>')
        fields["top"] = st.empty()
        if loading:
            fields["top"].html(overview(flags=flags))
        if flags.get("dashboard_attendance"):
            fields["attendance"] = st.empty()
            if loading:
                with fields["attendance"].container():
                    with st.container():
                        st.html(counts())
                        with st.container(border=True, key="lgReply_loading"):
                            st.html('<div style="line-height:1.6"><strong>Your reply · </strong>'+cue(16)+'</div>')
                            for col, (label, icon) in zip(st.columns(2), ANSWERS):
                                col.button(label, icon=icon, disabled=True, width="stretch", key="loading_"+label)
        links = []
        if flags.get("dashboard_worship"):
            links.append('<a href="#weekly-worship">🎵 Worship</a>')
        if flags.get("dashboard_reflections"):
            links.append('<a href="#discussion">📖 Discussion</a>')
        if links:
            st.html('<nav class="lg-tabs" aria-label="Jump to">'+"".join(links)+'</nav>')
        panels = []
        if flags.get("dashboard_duties"):
            panels.append(("mine","lgMine","Your turn"))
        if flags.get("dashboard_upcoming"):
            panels.append(("next","lgNext","Coming up"))
        columns = st.columns(len(panels)) if panels else []
        for col, (key,card,title) in zip(columns,panels):
            with col.container(border=True, key=card):
                st.subheader(title)
                with st.container(border=False):
                    fields[key] = st.empty()
                    if loading:
                        fields[key].html("".join(
                            f'<div class="lg-row"><div>{cue(60)}</div><div>{cue(w)}</div></div>'
                            for w in (75,55,68)))
        if flags.get("dashboard_worship"):
            fields["song"] = weekly_worship.skeleton(placeholder=cue(42) if loading else None)
        if flags.get("dashboard_reflections"):
            with st.container(border=True, key="lgGuide"):
                st.subheader("Questions & reflections", anchor="discussion")
                fields["guide"] = st.empty()
                if loading:
                    fields["guide"].html(cue(45))
    return fields


def duties(m, uid, hid, data):
    roles = []
    if hid and any(lead_home(data,m[k])==hid for k in ("leader_user_id","co_leader_user_id") if m.get(k)):
        roles.append("Lead")
    if hid and hid == m["host_household_id"]:
        roles.append("Host")
    if hid and hid in (m["food_household_id"], m.get("second_food_household_id")):
        roles.append("Bring food")
    return roles


def names(data, m):
    """Return host, leaders and a list of food households (all escaped)."""
    def labels(table, field, keys):
        values = [data[table].get(m[k], {}).get(field) or "To confirm"
                  for k in keys if m.get(k)]
        return [escape(v) for v in values] or ["To confirm"]
    return (labels("homes","display_name",["host_household_id"])[0],
            " · ".join(dict.fromkeys(escape(data["homes"].get(lead_home(data,m[k]),{}).get("display_name") or "To confirm")
                 for k in ("leader_user_id","co_leader_user_id") if m.get(k))) or "To confirm",
            labels("homes","display_name",["food_household_id","second_food_household_id"]))


def _directions(data, meeting):
    address = data.get("host_addresses", {}).get(meeting.get("host_household_id"))
    if not address:
        return ""
    url = "https://www.google.com/maps/dir/?" + urlencode({"api": 1, "destination": address})
    return (f'<a class="lg-directions" href="{escape(url)}" target="_blank" '
            'rel="noopener noreferrer" '
            f'aria-label="Get directions to {escape(address)} in Google Maps">'
            f'<span class="lg-address">{escape(address)}</span>'
            '<span class="lg-go">Directions</span></a>')


def overview(data=None, user=None, items=None, saturday=None, flags=None):
    directions = ""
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
            elif day < saturday:
                label = "TODAY" if day == today() else "NEXT MEETING"
            day_text = day.strftime("%A, %d %B %Y")
            clock = fmt(m["meeting_time"])
            host, lead, food = names(data, m)
            if flags.get("dashboard_responsibilities"):
                directions = _directions(data, m)
            values = [host, lead, "<br>".join(food)]  # one household per line
        else:
            day_text, clock = "No upcoming meetings", "Check back later"
            values = ["—"] * 3
    cards = "".join(f'<div><span>{title}</span><b>{value}</b>{directions if title == "Hosting" else ""}</div>'
                    for title,value in zip(("Hosting","Study led by","Snacks"),values))
    if not flags.get("dashboard_responsibilities"):
        cards = ""
    grid = f'<div class="lg-grid">{cards}</div>' if cards else ""
    return f"""<div class="sc-head"><h1>Welcome, {name}</h1></div>
    <div class="lg-hero"><small>{label}</small>
    <div class="lg-date">{day_text}</div>{clock} · Brisbane
    {grid}</div>"""


def counts(data=None, mid=None):
    if data is None:
        numbers = [cue(35)] * 2
    else:
        yes, _, _, _, pending = totals(data,mid)
        numbers = (yes, pending)
    stats = "".join(f'<div class="sc-stat">{title}<b>{n}</b></div>'
                    for title,n in zip(("Coming","Pending"),numbers))
    return '<div class="sc-stats">'+stats+'</div>'


@st.fragment
def reply(data, user, mid):
    uid = user["user_id"]
    current = status(data, mid, uid)
    pending = f"dashboard_pending_{mid}_{uid}"
    action = st.session_state.pop(pending, None)
    region = st.empty()
    if action:
        with region.container():
            _reply_controls(data, mid, current, pending, action)
        require_permission(user, "update_attendance")
        try:
            features.require_attendance(user, dashboard=True)
            save(user, data, mid, {uid}, action)
            page_cache.clear()
            fresh = read(get_database(), user)
            if fresh["meetings"].get(mid) != data["meetings"][mid]:
                raise ValueError("Meeting changed. Refresh to see the latest schedule.")
            data.update(fresh)
        except PermissionError:
            st.rerun()
        except ValueError as exc:
            st.toast(str(exc), icon="⚠️")
        except Exception:
            st.toast("Reply unconfirmed. Refresh to check before retrying.", icon="⚠️")
    with region.container():
        _reply_controls(data, mid, status(data, mid, uid), pending, None)


def _reply_controls(data, mid, current, pending, action):
    st.html(counts(data, mid))
    with st.container(border=True, key="lgReply" if not action else "lgReplyBusy"):
        st.markdown(f"**Your reply · {current}**")
        for col, (label, icon), value in zip(st.columns(2), ANSWERS, [YES, NO]):
            saving = action == value
            col.button(
                "Saving…" if saving else label,
                icon=None if saving else icon,
                key=("homeSaving" if saving else "homeWaiting") if action else f"home_{mid}_{value}",
                width="stretch",
                type="primary" if current == value or saving else "secondary",
                disabled=bool(action) or current == value,
                on_click=st.session_state.update, args=({pending: value},),
            )


def plans(data,user,items,saturday,flags):
    uid = user["user_id"]
    hid = data["people"][uid]["household_id"]
    now = today()
    monday = now - timedelta(days=now.weekday())
    mine, upcoming = [], []
    for mid,m in items:
        day = date.fromisoformat(m["meeting_date"])
        weeks = (day - monday).days // 7
        when = "This week" if weeks==0 else "Next week" if weeks==1 else f"In {weeks} weeks"
        stamp = f'<div><b>{day:%d %b}</b><small>{when}</small></div>'
        roles = duties(m,uid,hid,data)
        if roles:
            pills = "".join(f'<span class="lg-pill">{ROLE_TEXT[role]}</span>' for role in roles)
            mine.append(f'<div class="lg-row">{stamp}<div>{pills}</div></div>')
        if mid != items[0][0] and len(upcoming)<4:
            if not flags.get("dashboard_responsibilities"):
                upcoming.append(f'<div class="lg-row">{stamp}<div>{fmt(m["meeting_time"])}</div></div>')
                continue
            host, lead, food = names(data,m)
            food_lines = "".join(f'<small>Snacks · {home}</small>' for home in food)
            upcoming.append(f'<div class="lg-row">{stamp}<div><b>{host} · {fmt(m["meeting_time"])}</b>'
                            f'<small>Study led by · {lead}</small>{food_lines}</div>'
                            f'{_directions(data, m)}</div>')
    return ("".join(mine) or "Nothing for you to do yet.",
            "".join(upcoming) or "No later meetings scheduled.")


class DashboardRead:
    """Batch published material and optional host address data."""

    def __init__(self, db, flags):
        self.include_addresses = bool(flags.get("dashboard_responsibilities"))
        self.addresses = {}
        self.db = db
        self.cards = {songs.TAB: [], guides.TAB: []}
        self.tabs = [tab for tab, flag in ((songs.TAB, "dashboard_worship"),
                                           (guides.TAB, "dashboard_reflections"))
                     if flags.get(flag)]

    def values_batch_get(self, ranges):
        def fetch(tabs):
            query = list(ranges)
            index = None
            if self.include_addresses:
                for i, key in enumerate(ranges):
                    if key.replace("'", "") == "Households!A:G":
                        index = i
                        query[i] = "Households!A:H"
                        break
            query.extend(tab + "!A:E" for tab in tabs)
            results = list(self.db.values_batch_get(query)["valueRanges"])
            if len(results) != len(query):
                raise ValueError("Incomplete dashboard response.")
            if index is not None:
                rows = results[index].get("values", [])
                if rows and rows[0][7:] == ["home_address"]:
                    self.addresses = {r[0]: str(r[7]).strip() for r in rows[1:]
                                      if len(r) > 7 and r[0] and r[7]}
                # Keep the attendance reader's original seven-column contract.
                results[index] = dict(results[index], values=[r[:7] for r in rows])
            for tab, result in zip(tabs, results[len(ranges):]):
                self.cards[tab] = result.get("values", [])
            return {"valueRanges": results[:len(ranges)]}

        try:
            return fetch(self.tabs)
        except Exception as exc:
            if getattr(getattr(exc, "response", None), "status_code", None) != 400:
                raise
            existing = {sheet.title for sheet in self.db.worksheets()}
            available = [tab for tab in self.tabs if tab in existing]
            if available == self.tabs:
                raise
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


def render(user, slot, fields=None, *, flags=None):
    require_permission(user, "view_dashboard")
    if flags is None:
        flags = features.for_user(features.load(),user)
    expected = {"top"} | {key for key, flag in (
        ("mine", "duties"), ("next", "upcoming"), ("attendance", "attendance"),
        ("song", "worship"), ("guide", "reflections")
    ) if flags.get("dashboard_" + flag)}
    if fields is None or set(fields) != expected:
        fields = skeleton(slot, flags=flags)
    try:
        # A cached snapshot may have been built with a different set of ranges.
        choices = tuple(sorted(k for k, v in flags.items() if k.startswith("dashboard_") and v))
        if st.session_state.get("_dashboard_choices_households_v1") != choices:
            page_cache.clear()
            st.session_state["_dashboard_choices_households_v1"] = choices

        def load_page():
            source = DashboardRead(get_database(), flags)
            snapshot = read(source, user)
            hosts = {m.get("host_household_id") for m in snapshot["meetings"].values()}
            snapshot["host_addresses"] = {
                hid: address for hid, address in source.addresses.items()
                if hid in hosts and snapshot["homes"].get(hid, {}).get("is_active")
            }
            return snapshot, source.cards
        data, cards = page_cache.fetch("dashboard",user,load_page)
        now = today()
        saturday = now + timedelta(days=(5-now.weekday())%7)
        items = sorted(data["meetings"].items(), key=lambda pair: pair[1]["meeting_date"])
        top = overview(data, user, items, saturday, flags)
        mine, upcoming = plans(data, user, items, saturday, flags)
    except (PermissionError, ValueError) as exc:
        slot.error(str(exc))
        return
    except Exception:
        slot.error("Could not load the dashboard. Check Google Sheets and select Refresh.")
        return
    fields["top"].html(top)
    if "mine" in fields:
        fields["mine"].html(mine)
    if "next" in fields:
        fields["next"].html(upcoming)
    if "attendance" in fields:
        with fields["attendance"].container():
            if items:
                reply(data, user, items[0][0])
            else:
                st.caption("Attendance will open when a meeting is scheduled.")
    mid = items[0][0] if items else None
    if "song" in fields and flags.get("dashboard_worship"):
        material(fields["song"], mid, cards[songs.TAB], songs, weekly_worship)
    if "guide" in fields and flags.get("dashboard_reflections"):
        material(fields["guide"], mid, cards[guides.TAB], guides, reflections)