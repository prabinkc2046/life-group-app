"""Authorised guide actions. Drafts are only loaded into the editing dialog."""
from uuid import uuid4
import streamlit as st
from modules import page_cache
from modules.reflection_format import editable_text, format_for_publish
from modules.reflections import content, can_edit, save

STYLE = """
<style>
.st-key-rfEdit button,.st-key-rfDelete button{width:fit-content!important;box-shadow:none!important;
border:0!important;padding:6px 11px!important;border-radius:10px!important;background:transparent!important;color:#195843!important}
.st-key-rfEdit button:hover{background:#e7f2eb!important}
.st-key-rfDelete button{color:#a23a32!important}
.st-key-rfDelete button:hover{background:#fce9e6!important}
.st-key-rfEdit button p,.st-key-rfDelete button p{color:inherit!important;font-size:14px!important}
[role="dialog"]:has(.st-key-rfForm){max-height:94dvh;overflow-y:auto;max-width:min(40rem,calc(100vw - 16px))}
.st-key-rfForm [data-testid="stForm"]{border:0!important;padding:0!important;box-shadow:none!important}
.st-key-rfForm [data-testid="stVerticalBlock"]{gap:.7rem}
.st-key-rfForm input,.st-key-rfForm textarea{font:16px/1.55 system-ui!important}
.st-key-rfForm input::placeholder,.st-key-rfForm textarea::placeholder{color:#76847d!important;opacity:1}
@media(max-width:580px){
.st-key-rfForm textarea{max-height:28dvh}
.st-key-rfForm button{min-height:44px!important}}
</style>"""


def actions(user, meeting, previous, label):
    if not can_edit(user, meeting):
        return
    record = previous or {}
    draft = any(content(record, draft=True))
    existing = any(content(record))
    title = "Continue draft" if draft else "Edit guide" if existing else "Add guide"
    with st.container(horizontal=True, gap="small", width="content"):
        if st.button(title, key="rfEdit", width="content",
                     icon=":material/edit_note:" if existing or draft else ":material/add:"):
            st.dialog("Bible study", dismissible=False)(_edit)(user, meeting, previous, label, uuid4().hex)
        if (existing or draft) and st.button("Remove", key="rfDelete", width="content",
                                             icon=":material/delete_outline:"):
            _remove(user, meeting, previous, label)


def _write(user, meeting, previous, values, action):
    try:
        if not can_edit(user, meeting):
            raise PermissionError("You cannot edit this meeting.")
        if action == "draft" and not any(value.strip() for value in values):
            return "Add something before saving a draft."
        if action == "publish":
            topic, passage, questions, reflections = values
            if not questions.strip() and not reflections.strip():
                return "Add a question or reflection to publish."
            previous_text = content(previous or {})[2:]
            questions, reflections = format_for_publish(
                questions, reflections, previous_text)
            values = topic, passage, questions, reflections
        save(user, meeting, previous, values, action)
    except (ValueError, PermissionError) as exc:
        return str(exc)
    except Exception:
        return "Could not confirm the change. Copy your edits and refresh before retrying."
    page_cache.invalidate()
    st.session_state["_rfNotice"] = {"publish": "Guide published.", "draft": "Shared draft saved.",
                                      "remove": "Guide removed."}[action]
    st.rerun()


def _edit(user, meeting, previous, label, key):
    if not can_edit(user, meeting):
        st.rerun()
    state = st.session_state
    draft = content(previous or {}, draft=True)
    public = content(previous or {})
    initial = draft if any(draft) else (*public[:2], editable_text(public[2]), editable_text(public[3]))
    action = state.pop(key + "_action", None)
    busy = bool(action)

    def queue(code):
        state[key + "_action"] = code

    with st.container(key="rfForm"):
        st.caption(label)
        if any(draft) and any(public):
            st.caption("Editing a draft. Members still see the published guide.")
        with st.form(key, border=False, enter_to_submit=False):
            topic = st.text_input("Topic", initial[0], max_chars=200,
                                    placeholder="Topic (optional)", label_visibility="collapsed")
            passage = st.text_input("Bible passage", initial[1], max_chars=400,
                                       placeholder="Bible passage (optional)", label_visibility="collapsed")
            questions = st.text_area("Bible study", initial[2], height=240,
                                     placeholder="Paste your Bible study questions here…",
                                     label_visibility="collapsed")
            reflections = st.text_area("Reflection", initial[3], height=100,
                                       placeholder="Reflection or weekly challenge (optional)",
                                       label_visibility="collapsed")
            st.caption("Drafts are shared with leaders and editors. Published guides are visible to the group.")
            error = st.empty()
            if key + "_error" in state:
                error.error(state.pop(key + "_error"))
            with st.empty().container(horizontal=True, horizontal_alignment="right", gap="small"):
                cancel = st.form_submit_button("Cancel", type="tertiary", disabled=busy)
                for code, name, progress in [("draft","Save draft","Saving…"),("publish","Publish","Publishing…")]:
                    st.form_submit_button(progress if action == code else name, key=key + code,
                        icon="spinner" if action == code else None, disabled=busy,
                        type="primary" if code == "publish" else "secondary", on_click=queue, args=(code,))
        if cancel:
            st.rerun()
        if action:
            state[key + "_error"] = _write(user, meeting, previous,
                                           (topic, passage, questions, reflections), action)
            st.rerun(scope="fragment")


@st.dialog("Remove guide?", dismissible=False)
def _remove(user, meeting, previous, label):
    st.caption(label)
    st.write("This removes both the published guide and the shared draft for this meeting.")
    busy = st.session_state.pop("_rfDeleting", False)
    if "_rfDeleteError" in st.session_state:
        st.error(st.session_state.pop("_rfDeleteError"))
    with st.container(horizontal=True, horizontal_alignment="right"):
        if st.button("Cancel", disabled=busy):
            st.rerun()
        st.button("Removing…" if busy else "Remove guide", type="primary", disabled=busy,
                  icon="spinner" if busy else ":material/delete_outline:",
                  on_click=st.session_state.update, args=({"_rfDeleting": True},))
    if busy:
        st.session_state["_rfDeleteError"] = _write(user, meeting, previous, ("",)*4, "remove")
        st.rerun(scope="fragment")