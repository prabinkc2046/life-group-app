"""Weekly Bible studies, meeting selection and published dashboard card."""
from datetime import date

import streamlit as st
from modules.authentication import require_permission
from modules.database import get_database, weekly_read
from modules.reflections import TAB, parse, load, can_edit, content
from views.meeting_schedule import CSS, fmt
from views.sidebar import navigate
from views import reflection_reader, reflection_editor

show = reflection_reader.show
STYLE = CSS + reflection_reader.STYLE + reflection_editor.STYLE + """
<style>
.st-key-rfPlanner{background:#fff;border:1px solid #d8e7df!important;border-radius:18px!important;
padding:clamp(14px,2vw,24px)!important;box-shadow:0 3px 14px #123f3206}
.rfPrompt{color:#16493b;font-size:1.06rem;font-weight:650;line-height:1.45;margin-bottom:3px}
.st-key-rfPlanner [data-testid="stSelectbox"] label p{font-weight:650!important;color:#285246}
.st-key-rfPlanner [data-baseweb="select"]>div{min-height:48px;background:#f3f8f5!important;
border:1px solid #b5cfc2!important;border-radius:12px!important}
.st-key-rfPlanner [data-baseweb="select"]:focus-within>div{box-shadow:0 0 0 3px #22715424}
.st-key-rfPlanner .st-key-rfEdit button{background:#155d49!important;color:#fff!important;
min-height:48px!important;padding:10px 22px!important;font:700 16px/1.3 system-ui!important;
border-radius:12px!important;box-shadow:0 2px 5px #14554020!important}
.st-key-rfPlanner .st-key-rfEdit button:hover{background:#0d4939!important}
.st-key-rfPlanner .st-key-rfEdit button *{color:white!important}
.st-key-rfPlanner .st-key-rfDelete button,.st-key-rfPlanner .st-key-rfKeep button{min-height:44px!important}
.rfBlank{display:flex;align-items:center;gap:16px;background:#eff6f1;border-radius:16px;
padding:clamp(14px,2vw,22px);color:#194839;line-height:1.45}
.rfBlank>div:last-child>div{font-size:.92rem;color:#506c61;margin-top:3px}
.rfDay{flex:0 0 54px;text-align:center;background:white;border:1px solid #d9e7df;
border-radius:12px;overflow:hidden}
.rfDay span{display:block;background:#195a48;color:white;text-transform:uppercase;
font-size:.71rem;letter-spacing:.09em;font-weight:700;padding:3px}
.rfDay strong{font-size:1.25rem;line-height:1.7}
@media(max-width:760px){
.st-key-rfPlanner [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]){flex-wrap:wrap!important;gap:4px!important}
.st-key-rfPlanner [data-testid="stColumn"]{flex:1 1 100%!important;width:100%!important;min-width:0!important}
.st-key-rfPlanner .st-key-rfEdit,.st-key-rfPlanner .st-key-rfEdit button,
.st-key-rfPlanner [data-testid="stHorizontalBlock"]>div:has(.st-key-rfEdit){width:100%!important;flex-basis:100%!important}
.st-key-rfPlanner [data-baseweb="select"]>div{font-size:.92rem!important}
.rfBlank{gap:10px}
}
</style>"""


def skeleton(slot, loading=True):
    with slot.container():
        st.html(STYLE + """<div class="sc-head"><small>MAIN MENU / DISCUSSION</small>
        <h1>Questions &amp; reflections</h1></div>""")
        field = st.empty()
        if loading:
            field.html("""<div class="sc-panel" aria-busy="true">Meeting date
            <div class="sc-line" style="height:48px;margin:14px 0"></div>
            <div class="sc-line" style="width:38%;height:15px"></div></div>
            <div class="sc-line" style="height:96px;margin-top:16px"></div>""")
    return field


def go():
    mid = st.session_state.get("dashboard_meeting")
    if mid:
        st.session_state.guide_meeting = mid
    navigate("reflections")


def dashboard_card(field, mid):
    if not mid:
        field.caption("No upcoming meeting scheduled.")
        return
    try:
        record = load(get_database())[2].get(mid, {})
    except Exception:
        field.caption("Study unavailable. Open Questions & reflections to retry.")
        return
    with field.container():
        st.html(STYLE)
        show(record, compact=True)


@st.fragment
def panel(user, meetings, guides):
    ids = sorted(meetings, key=lambda k: (meetings[k]["meeting_date"], meetings[k]["meeting_time"]))
    if st.session_state.get("guide_meeting") not in ids:
        st.session_state.guide_meeting = ids[0]

    def choose():
        st.session_state.guide_meeting = st.session_state.rfDatePicker

    def day(key):
        return date.fromisoformat(meetings[key]["meeting_date"])

    def status(key):
        record = guides.get(key) or {}
        if can_edit(user, meetings[key]) and any(content(record, draft=True)):
            return "Draft"
        return "Published" if any(content(record)[2:]) else "No study"

    def option(key):
        return f"{day(key):%a %d %b %Y} · {status(key)}"

    if "_rfNotice" in st.session_state:
        st.toast(st.session_state.pop("_rfNotice"), icon="✅")

    mid = st.session_state.guide_meeting
    editable = can_edit(user, meetings[mid])
    with st.container(key="rfPlanner", border=True, gap="small"):
        prompt = ("Choose a date to add or edit a study." if editable
                  else "Choose a date to read the Bible study.")
        st.html(f'<div class="rfPrompt">{prompt}</div>')
        if editable:
            picker, tools = st.columns([1.25, 1], gap="small", vertical_alignment="center")
        else:
            picker = st.container()
        with picker:
            st.session_state.rfDatePicker = mid
            st.selectbox("Meeting date", ids, format_func=option,
                         key="rfDatePicker", on_change=choose)
            time = fmt(meetings[mid]["meeting_time"])
            st.caption(f"{time} · Brisbane time")
        if editable:
            with tools:
                label = f"{day(mid):%A, %d %B %Y} · {time}"
                reflection_editor.actions(user, meetings[mid], guides.get(mid), label)

    record = guides.get(mid) or {}
    draft = status(mid) == "Draft"
    if any(content(record)[2:]):
        if draft:
            st.caption("Members see the published study below. Choose Continue draft to finish your changes.")
        show(record)
        return

    if draft:
        title, hint = "Draft saved", "Choose Continue draft to finish and publish this study."
    elif editable:
        title, hint = "No study yet", "Choose Add study to paste questions or upload a PDF or screenshot."
    else:
        title, hint = "No study published yet", "Questions and reflections will appear here once published."
    selected = day(mid)
    st.html(f'<div class="rfBlank"><div class="rfDay"><span>{selected:%b}</span>'
            f'<strong>{selected.day}</strong></div><div><strong>{title} · {selected:%A, %d %B}</strong>'
            f'<div>{hint}</div></div></div>')


def render(user, slot, field=None):
    if field is None:
        field = skeleton(slot, loading=False)
    require_permission(user, "view_reflections")
    try:
        meetings, guides, _ = weekly_read(get_database(), user, TAB, parse)
    except (PermissionError, ValueError) as exc:
        field.error(str(exc))
        return
    except Exception:
        field.error("Could not load Bible studies. Check Google Sheets and select Refresh.")
        return
    if not meetings:
        field.info("No upcoming meetings scheduled.")
        return
    with field.container():
        panel(user, meetings, guides)
