"""Read published guides and prepare shared drafts for scheduled meetings."""
from datetime import date

import streamlit as st
from modules.authentication import require_permission
from modules.database import weekly_read
from modules.reflections import TAB, parse
from modules.database import get_database
from modules.reflections import load, can_edit
from views.meeting_schedule import CSS, fmt
from views.sidebar import navigate

from views import reflection_reader, reflection_editor

STYLE = CSS + reflection_reader.STYLE + reflection_editor.STYLE
show = reflection_reader.show


def skeleton(slot, loading=True):
    def bar(width, height=14):
        return f'<div class="sc-line" style="width:{width};height:{height}px;margin:10px 0"></div>'

    with slot.container():
        st.html(STYLE + """<div class="sc-head"><small>MAIN MENU / DISCUSSION</small>
        <h1>Questions &amp; reflections</h1></div>""")
        field = st.empty()
        if not loading:
            return field
        sections = "".join(f'<div class="sc-panel" style="margin-top:12px"><strong>{title}</strong>'
                           + bar("85%") + bar("70%") + bar("55%") + '</div>'
                           for title in ("Discussion questions", "Reflections"))
        field.html('<div aria-busy="true">Meeting · Brisbane time' + bar("100%", 40)
                   + bar("100%", 96) + sections + '</div>')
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
        field.caption("Guide unavailable. Open Questions & reflections to retry.")
        return
    with field.container():
        st.html(STYLE)
        show(record, compact=True)


@st.fragment
def panel(user, meetings, guides):
    def label(mid):
        meeting = meetings[mid]
        day = date.fromisoformat(meeting["meeting_date"])
        return f"{day:%A, %d %B %Y} · {fmt(meeting['meeting_time'])}"

    ids = sorted(meetings, key=lambda k: meetings[k]["meeting_date"])
    if st.session_state.get("guide_meeting") not in ids:
        st.session_state.guide_meeting = ids[0]
    mid = st.selectbox("Meeting · Brisbane time", ids, format_func=label, key="guide_meeting")
    if "_rfNotice" in st.session_state:
        st.toast(st.session_state.pop("_rfNotice"), icon="✅")

    def actions():
        reflection_editor.actions(user, meetings[mid], guides.get(mid), label(mid))

    show(guides.get(mid, {}), actions=actions if can_edit(user, meetings[mid]) else None)


def render(user, slot, field=None):
    if field is None:
        field = skeleton(slot, loading=False)
    require_permission(user, "view_reflections")
    try:
        db = get_database()
        meetings, guides, _ = weekly_read(db, user, TAB, parse)
    except (PermissionError, ValueError) as exc:
        field.error(str(exc))
        return
    except Exception:
        field.error("Could not load discussion guides. Check Google Sheets and select Refresh.")
        return
    if not meetings:
        field.info("No upcoming meetings scheduled.")
        return
    with field.container():
        panel(user, meetings, guides)