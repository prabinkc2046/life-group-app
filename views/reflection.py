"""Read published guides and prepare shared drafts for scheduled meetings."""
from datetime import date
from html import escape

import streamlit as st
from modules.authentication import require_permission
from modules.database import weekly_read
from modules.reflections import TAB, parse
from modules.database import get_database
from modules.reflections import load, save, can_edit, content
from views.meeting_schedule import CSS, fmt
from views.sidebar import navigate

STYLE = CSS + """
<style>
.guide-head{background:linear-gradient(135deg,#185c4a,#10392e);color:#fff;border-radius:14px;
padding:20px 22px;border-bottom:4px solid #c69b57;overflow-wrap:anywhere}
.guide-topic{font:700 clamp(1.35rem,4vw,1.8rem)/1.3 Georgia,"Times New Roman",serif}
.guide-passage{display:inline-block;margin-top:10px;background:#ffffff1f;border-radius:20px;
padding:4px 14px;font:.95rem/1.5 system-ui;white-space:pre-wrap}
.guide-copy{white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.8;font-size:1.1rem;color:#173d32;
background:#f6f9f7;border-left:4px solid #185c4a;border-radius:8px;padding:16px 18px}
.guide-empty{text-align:center;padding:30px 16px;border:2px dashed #8bb3a5;border-radius:14px;
font:1rem/1.6 system-ui}
.st-key-guideBusy button::before{content:"";width:14px;height:14px;border:2px solid currentColor;
border-right-color:transparent;border-radius:50%;margin-right:8px;animation:guideSpin .7s linear infinite}
@keyframes guideSpin{to{transform:rotate(360deg)}}
@media(max-width:620px){.guide-head{padding:16px}.guide-copy{font-size:1.05rem;padding:14px}}
@media(prefers-reduced-motion:reduce){.st-key-guideBusy button::before{animation:none}}
</style>"""


def skeleton(slot):
    def bar(width, height=14):
        return f'<div class="sc-line" style="width:{width};height:{height}px;margin:10px 0"></div>'

    with slot.container():
        st.html(STYLE + """<div class="sc-head"><small>MAIN MENU / DISCUSSION</small>
        <h1>Questions &amp; reflections</h1><p>Read ahead or follow along at your gathering.</p></div>""")
        field = st.empty()
        sections = "".join(f'<div class="sc-panel" style="margin-top:12px"><strong>{title}</strong>'
                           + bar("85%") + bar("70%") + bar("55%") + '</div>'
                           for title in ("Discussion questions", "Reflections"))
        field.html('<div aria-busy="true">Meeting · Brisbane time' + bar("100%", 40)
                   + bar("100%", 96) + sections + '</div>')
    return field


def show(record, compact=False):
    topic, passage, questions, reflections = content(record)
    if not questions and not reflections:
        st.html('<div class="guide-empty">No discussion guide has been published for this meeting yet.</div>')
        return
    if topic or passage:
        title = f'<div class="guide-topic">{escape(topic)}</div>' if topic else ""
        verse = f'<div class="guide-passage">📖 {escape(passage)}</div>' if passage else ""
        st.html(f'<div class="guide-head">{title}{verse}</div>')
    for heading, text, icon in (("Discussion questions", questions, ":material/forum:"),
                                ("Reflections", reflections, ":material/lightbulb:")):
        if text:
            with st.expander(heading, expanded=not compact, icon=icon):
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
    with st.expander("Prepare discussion guide", expanded=not any(content(record)) or any(draft),
                     icon=":material/edit_note:"):
        if any(draft):
            st.info("You’re editing the shared draft. Members see the last published version.",
                    icon=":material/draft:")
        st.caption("Admins, editors and this meeting’s leaders can read drafts. Save before changing meetings.")
        with st.form(key, enter_to_submit=False, border=False):
            left, right = st.columns(2)
            topic = left.text_input("Topic (optional)", initial[0], max_chars=200,
                                    placeholder="e.g. Hope in waiting")
            passage = right.text_input("Bible passage (optional)", initial[1], max_chars=400,
                                       placeholder="e.g. Luke 2:1–20")
            questions = st.text_area("Discussion questions", initial[2], height=220,
                                     placeholder="Paste your questions here, including any numbering.")
            reflections = st.text_area("Reflections", initial[3], height=220,
                                       placeholder="Paste the reflection or prompts for this meeting.")
            actions = [("draft", "Save draft"), ("publish", "Publish to group")]
            icons = {"draft": ":material/save:", "publish": ":material/send:",
                     "remove": ":material/delete:"}
            if any(initial):
                confirm = st.checkbox("Allow removal of both the published guide and shared draft")
                actions.append(("remove", "Remove guide"))
            action = None
            for col, (code, label) in zip(st.columns(len(actions)), actions):
                place = col.empty()
                with place.container():
                    clicked = st.form_submit_button(label, width="stretch", icon=icons[code],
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
    show(guides.get(mid, {}))
    if can_edit(user, meetings[mid]):
        st.divider()
        editor(user, meetings[mid], guides)


def render(user, slot, field):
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