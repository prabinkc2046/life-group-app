"""Read published guides and prepare shared drafts for scheduled meetings."""
from datetime import date
from html import escape

import streamlit as st
from modules.authentication import require_permission
from modules.attendance_store import read
from modules.database import get_database
from modules.reflections import load, save, can_edit, content
from views.meeting_schedule import CSS, fmt
from views.sidebar import navigate

STYLE = CSS + """
<style>
.guide-copy{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.75;font-size:1.06rem;color:#173d32}
.guide-topic{font-size:1.35rem;font-weight:700;color:#185c4a;overflow-wrap:anywhere}
.st-key-guideBusy button::before{content:"";width:14px;height:14px;border:2px solid currentColor;
border-right-color:transparent;border-radius:50%;margin-right:8px;animation:guideSpin .7s linear infinite}
@keyframes guideSpin{to{transform:rotate(360deg)}}
@media(prefers-reduced-motion:reduce){.st-key-guideBusy button::before{animation:none}}
</style>"""


def skeleton(slot):
    with slot.container():
        st.html(STYLE + """<div class="sc-head"><small>MAIN MENU / DISCUSSION</small>
        <h1>Questions &amp; reflections</h1><p>Read ahead or follow along at your gathering.</p></div>""")
        field = st.empty()
        field.html("""<div aria-busy="true">Meeting · Brisbane time
        <div class="sc-line" style="width:52%;height:32px;margin:8px 0"></div>
        <div class="sc-panel"><strong>Discussion questions</strong>
        <div class="sc-line" style="width:70%;margin:14px 0"></div>
        <strong>Reflections</strong>
        <div class="sc-line" style="width:62%;margin:14px 0"></div></div></div>""")
    return field


def show(record, compact=False):
    topic, passage, questions, reflections = content(record)
    if not questions and not reflections:
        st.caption("No discussion guide has been published for this meeting yet.")
        return
    if topic:
        st.html(f'<div class="guide-topic">{escape(topic)}</div>')
    if passage:
        st.text(passage)
    for heading, text in (("Discussion questions", questions), ("Reflections", reflections)):
        if text:
            with st.expander(heading, expanded=not compact):
                st.html(f'<div class="guide-copy">{escape(text)}</div>')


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


def editor(user, meeting, guides):
    mid = meeting["meeting_id"]
    previous = guides.get(mid)
    record = previous or {}
    draft = content(record, draft=True)
    initial = draft if any(draft) else content(record)
    key = f"guide_{mid}_{record.get('updated_at', 'new')}"
    with st.expander("Prepare discussion guide", expanded=not any(content(record)) or any(draft)):
        if any(draft):
            st.info("You’re editing the shared draft. Members see the last published version.")
        st.caption("Admins, editors and this meeting’s leaders can read drafts. Save before changing meetings.")
        with st.form(key, enter_to_submit=False):
            topic = st.text_input("Topic (optional)", initial[0], max_chars=200)
            passage = st.text_input("Bible passage (optional)", initial[1], max_chars=400)
            questions = st.text_area("Discussion questions", initial[2], height=190,
                                     placeholder="Paste your questions here, including any numbering.")
            reflections = st.text_area("Reflections", initial[3], height=190,
                                       placeholder="Paste the reflection or prompts for this meeting.")
            actions = [("draft", "Save draft"), ("publish", "Publish to group")]
            if any(initial):
                confirm = st.checkbox("Allow removal of both the published guide and shared draft")
                actions.append(("remove", "Remove guide"))
            action = None
            for col, (code, label) in zip(st.columns(len(actions)), actions):
                place = col.empty()
                with place.container():
                    clicked = st.form_submit_button(label, width="stretch",
                                type="primary" if code == "publish" else "secondary")
                if clicked:
                    action, busy = code, place
            if action:
                if action == "remove" and not confirm:
                    st.toast("Tick the removal confirmation first.")
                    return
                with busy.container(key="guideBusy"):
                    st.form_submit_button("Saving…", disabled=True, width="stretch")
                try:
                    guides[mid] = save(user, meeting, previous,
                                       (topic, passage, questions, reflections), action)
                except (PermissionError, ValueError) as exc:
                    st.toast(str(exc), icon="⚠️")
                except Exception:
                    st.toast("Save unconfirmed. Copy your edits and refresh to check.", icon="⚠️")
                else:
                    st.toast({"draft":"Draft saved.", "publish":"Published to the group.",
                              "remove":"Guide removed."}[action], icon="✅")
                st.rerun(scope="fragment")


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
    with st.container(border=True):
        show(guides.get(mid, {}))
    if can_edit(user, meetings[mid]):
        editor(user, meetings[mid], guides)


def render(user, slot, field):
    require_permission(user, "view_reflections")
    try:
        db = get_database()
        meetings = read(db, user)["meetings"]
        guides = load(db)[2]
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
