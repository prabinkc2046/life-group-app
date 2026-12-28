"""Authorised guide actions. Drafts are only loaded into the editing dialog."""
from html import escape
from uuid import uuid4
import streamlit as st
from modules import page_cache
from modules.reflection_format import editable_text, format_for_publish
from modules.reflections import content, can_edit, save

# Base rules are for phones. Larger screens are handled in the min-width block.
STYLE = """
<style>
.st-key-rfEdit button,.st-key-rfDelete button{min-height:44px;padding:6px 16px!important;border-radius:12px!important;box-shadow:none!important}
.st-key-rfEdit button{background:#185c4a!important;border:1px solid #185c4a!important;color:#fff!important}
.st-key-rfDelete button{background:#fff!important;border:1px solid #e8c9c5!important;color:#963e36!important}
.st-key-rfEdit button p,.st-key-rfDelete button p{color:inherit!important;font-size:14px!important;font-weight:650}

[role="dialog"]:has(.rf-marker){width:100%;max-width:min(44rem,calc(100vw - 16px));max-height:94dvh;overflow-y:auto;border-radius:22px}
[role="dialog"]:has(.rf-marker) button[aria-label="Close"]{display:none}
.rf-head{background:linear-gradient(125deg,#103f34,#206c55);color:#fff;border-radius:16px;padding:14px 16px;overflow-wrap:anywhere}
.rf-head b{display:block;font-size:17px}.rf-head small{display:block;color:#d3eadf;margin-top:3px;font-size:13px}
.rf-note{background:#fbf1dc;color:#6f4b10;border-radius:12px;padding:10px 13px;font-size:14px}
.rf-step{display:flex;align-items:center;gap:9px;color:#153d34;font-weight:750;margin-top:8px}
.rf-step i{flex:0 0 27px;height:27px;display:grid;place-items:center;border-radius:50%;background:#185c4a;color:#fff;font:700 13px system-ui}
.st-key-rfForm [data-testid="stExpander"] details{border:1.5px dashed #a9cbbb;border-radius:16px;background:#f5faf7}
.st-key-rfForm input,.st-key-rfForm textarea{font:16px/1.6 system-ui!important}
.st-key-rfForm input::placeholder,.st-key-rfForm textarea::placeholder{color:#6d7c75!important;opacity:1}
.st-key-rfForm [data-baseweb="input"],.st-key-rfForm [data-baseweb="textarea"]{border-radius:13px}
.st-key-rfForm button{min-height:46px;border-radius:12px!important;touch-action:manipulation}
.st-key-rfImport>div,.st-key-rfImport [data-testid="stButton"],.st-key-rfImport button{width:100%!important}

[data-testid="stLayoutWrapper"]:has(> .st-key-rfFooter),[data-testid="stElementContainer"]:has(.st-key-rfFooter){position:sticky;bottom:0;z-index:5}
.st-key-rfFooter,.st-key-rfRemoveFooter{flex-wrap:nowrap!important;gap:8px!important}
.st-key-rfFooter{background:#fff;border-top:1px solid #e1eae4;padding:11px 0 calc(6px + env(safe-area-inset-bottom,0px))}
.st-key-rfFooter>div,.st-key-rfRemoveFooter>div{flex:1 1 0!important;width:auto!important;min-width:0}
.st-key-rfFooter button,.st-key-rfRemoveFooter button{width:100%!important;min-height:46px;padding:5px 6px!important;border-radius:12px!important}
.st-key-rfFooter button p{font-size:14px!important;white-space:nowrap}
.rf-cancel{border:1px solid #cddad4;background:#fff;color:#253d36;font:inherit;font-size:14px;cursor:pointer}
.rf-cancel:disabled{opacity:.5;cursor:default}
@media(min-width:700px){
.st-key-rfFooter{justify-content:flex-end}
.st-key-rfFooter>div{flex:0 0 140px!important}
[role="dialog"]:has(.st-key-rfForm){max-width:min(76rem,calc(100vw - 32px));max-height:calc(100dvh - 60px);margin-bottom:0}
.st-key-rfForm [data-testid="stVerticalBlock"]{gap:.55rem}
.st-key-rfForm .rf-head{display:flex;gap:14px;align-items:baseline;padding:10px 16px}
.st-key-rfForm .rf-step{margin-top:0}
.st-key-rfForm [data-testid="stFileUploaderDropzone"]{padding:8px}
.st-key-rfForm textarea[aria-label="Study questions"]{height:calc(100dvh - 570px)!important;min-height:150px}
.st-key-rfForm textarea[aria-label="Reflections (optional)"]{height:96px!important}
.st-key-rfForm [data-testid="stCaptionContainer"] p{font-size:13px;line-height:1.4}
.st-key-rfForm [data-baseweb="textarea"],.st-key-rfForm [data-testid="stTextAreaRootElement"]{height:auto!important}
}
@media(min-width:700px) and (max-height:820px){.st-key-rfForm .rf-head{padding:6px 14px}.st-key-rfForm [data-testid="stElementContainer"]:has(.rf-head) small{display:none}}
</style>"""

# Cancel presses the hidden close button, so the dialog closes without reloading the page.
# The guard keeps outside taps and Escape from closing the dialog and losing text.
SCRIPT = """
<script>
(function () {
  document.querySelectorAll(".rf-cancel").forEach(function (b) {
    b.onclick = function () {
      b.closest('[role="dialog"]').querySelector('button[aria-label="Close"]').click();
    };
  });
  if (window.rfGuard) return;
  window.rfGuard = true;
  function guard(e) {
    if (!document.querySelector('[role="dialog"] .rf-cancel')) return;
    var escapeKey = e.key === "Escape";
    var outside = !e.key && e.target.closest && !e.target.closest('[role="dialog"],[data-baseweb="popover"]');
    if (escapeKey || outside) { e.stopImmediatePropagation(); e.preventDefault(); }
  }
  ["keydown","keyup","pointerdown","pointerup","mousedown","mouseup","click"].forEach(function (t) {
    window.addEventListener(t, guard, true);
  });
})();
</script>
"""


def _cancel(token, disabled):
    off = "disabled" if disabled else ""
    st.html(f'<button type="button" class="rf-cancel" data-token="{token}" {off} '
            'style="width:100%;min-height:46px;border-radius:12px">Cancel</button>' + SCRIPT,
            unsafe_allow_javascript=True)


def _step(number, text):
    st.html(f'<div class="rf-step"><i>{number}</i>{text}</div>')


def actions(user, meeting, previous, label):
    if not can_edit(user, meeting):
        return
    record = previous or {}
    draft = any(content(record, draft=True))
    existing = any(content(record))
    title = "Continue draft" if draft else "Edit study" if existing else "Add study"
    st.html(STYLE)
    with st.container(horizontal=True, gap="small", width="content"):
        if st.button(title, key="rfEdit", width="content",
                     icon=":material/edit_note:" if existing or draft else ":material/add:"):
            st.dialog("Bible study", width="large", on_dismiss="ignore")(_edit)(user, meeting, previous, label, uuid4().hex)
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
    st.session_state["_rfNotice"] = {"publish": "Study published.", "draft": "Shared draft saved.",
                                      "remove": "Study removed."}[action]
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
    imported = state.pop(key + "_imported", None)
    fields = [key + suffix for suffix in ("_topic", "_passage", "_questions", "_reflections")]
    for field, value in zip(fields, imported or initial):
        if imported or field not in state:
            state[field] = value
    if imported:
        state[key + "_upload_id"] = uuid4().hex

    def queue_import(selected):
        # Capture the exact selection attached to the enabled button before rerender.
        state[key + "_pending_files"] = tuple(item.getvalue() for item in selected)
        state[key + "_action"] = "import"

    pending_files = state.pop(key + "_pending_files", ())

    def queue(code):
        state[key + "_action"] = code

    with st.container(key="rfForm"):
        note = "Write it yourself, or import a PDF or screenshots."
        st.html(f'<div class="rf-head rf-marker"><b>{escape(label)}</b><small>{note}</small></div>')
        if any(draft) and any(public):
            st.html('<div class="rf-note">Editing a draft. Members still see the published study.</div>')
        with st.container():
            if imported:
                st.success("Study imported. Check the wording and Bible references before saving.")
            # Side by side on desktop. Phones stack these in the same order.
            study_col, text_col = st.columns([2,3], gap="medium")
            with study_col:
                _step(1, "Import a study (optional)")
                with st.expander("Upload a PDF or screenshots", expanded=True):
                    upload_id = key + state.get(key + "_upload_id", "_first")
                    files = st.file_uploader("Select files in reading order",
                        type=["pdf", "png", "jpg", "jpeg"], accept_multiple_files=True,
                        key=upload_id + "_files", disabled=busy)
                    st.caption("Up to 10 pages and 20 MB. Import sends the pages to DeepSeek and fills the fields below.")
                    replace = st.checkbox("Replace existing text in this editor",
                                          key=upload_id + "_replace", disabled=busy)
                    too_large = sum(item.size for item in files) > 20 * 1024 * 1024
                    if too_large:
                        st.error("Choose files totalling 20 MB or less.")
                    elif files:
                        st.caption(f"{len(files)} file{'s' if len(files) != 1 else ''} ready to import")
                    with st.container(key="rfImport"):
                        st.button("Importing…" if action == "import" else "Import study",
                            icon="spinner" if action == "import" else ":material/upload_file:",
                            key=upload_id + "_import", disabled=busy or not files or too_large,
                            on_click=queue_import, args=(tuple(files),))
                    status = st.empty()
                _step(2, "Study details")
                left, right = st.columns(2)
                topic = left.text_input("Topic", key=fields[0], max_chars=200, disabled=busy)
                passage = right.text_input("Bible passage", key=fields[1], max_chars=400, disabled=busy)
            with text_col:
                _step(3, "Questions and reflections")
                questions = st.text_area("Study questions", key=fields[2], height=240,
                                         placeholder="Write or paste your study here", disabled=busy)
                reflections = st.text_area("Reflections (optional)", key=fields[3],
                                           height=130, disabled=busy)
            st.caption("Drafts are shared with leaders and editors. Published studies are visible to the group.")
            error = st.empty()
            if key + "_error" in state:
                message = state.pop(key + "_error")
                if message:
                    error.error(message)
            with st.empty().container(key="rfFooter", horizontal=True, gap="small"):
                _cancel(key, busy)
                for code, name, progress in [("draft","Save draft","Saving…"),("publish","Publish","Publishing…")]:
                    st.button(progress if action == code else name, key=key + code,
                        icon="spinner" if action == code else None, disabled=busy,
                        type="primary" if code == "publish" else "secondary", on_click=queue, args=(code,))
        if action == "import":
            from modules.ai_client import AIError
            try:
                if not pending_files:
                    raise ValueError("Upload interrupted. Select the file again.")
                if not replace and any(v.strip() for v in (topic, passage, questions, reflections)):
                    raise ValueError("To replace your current text, tick the box under Upload and import again.")
                from modules.study_import import import_study
                state[key + "_imported"] = import_study(pending_files, status.caption)
            except (ValueError, AIError) as exc:
                state[key + "_error"] = str(exc)
            except ImportError:
                state[key + "_error"] = "Check modules/study_import.py, modules/document_reader.py, Pillow and pypdfium2."
            except Exception:
                state[key + "_error"] = "Import failed. Your text is unchanged. Retry or paste your study."
            st.rerun(scope="fragment")
        if action in ("publish", "draft"):
            state[key + "_error"] = _write(user, meeting, previous,
                                           (topic, passage, questions, reflections), action)
            st.rerun(scope="fragment")


@st.dialog("Remove study?", on_dismiss="ignore")
def _remove(user, meeting, previous, label):
    st.html(f'<div class="rf-head rf-marker"><b>{escape(label)}</b><small>This cannot be undone here.</small></div>')
    st.write("This removes both the published study and the shared draft for this meeting.")
    busy = st.session_state.pop("_rfDeleting", False)
    if "_rfDeleteError" in st.session_state:
        message = st.session_state.pop("_rfDeleteError")
        if message:
            st.error(message)
    with st.container(key="rfRemoveFooter", horizontal=True, gap="small"):
        _cancel("remove", busy)
        st.button("Removing…" if busy else "Remove study", type="primary", disabled=busy,
                  icon="spinner" if busy else ":material/delete_outline:",
                  on_click=st.session_state.update, args=({"_rfDeleting": True},))
    if busy:
        st.session_state["_rfDeleteError"] = _write(user, meeting, previous, ("",)*4, "remove")
        st.rerun(scope="fragment")