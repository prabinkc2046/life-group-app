"""Song editing and removal controls for authorised worship editors."""
from html import escape
from uuid import uuid4
import streamlit as st
from modules.ai_client import call_ai

from modules import page_cache
from modules.authentication import require_permission, has_permission
from modules.lyrics_format import editable_text, prepare_update
from modules.worship import publish

# Base rules are for phones. Larger screens are handled in the min-width block.
STYLE = """
<style>
.st-key-wwActions button,.st-key-wwEditor button{min-height:48px;border-radius:13px!important;touch-action:manipulation}
.st-key-wwActions>div,.st-key-wwActions button{width:100%!important}
.st-key-wwActions .st-key-wwRemove button{background:#fff!important;border:1px solid #e8c9c5!important;color:#963e36!important}
.ww-ask{width:100%;color:#7e342d;font-weight:650}

[role="dialog"]:has(.st-key-wwEditor){border-radius:22px;width:100%;max-height:92dvh;overflow-y:auto}
.st-key-wwFind>div,.st-key-wwFind [data-testid="stFormSubmitButton"]{width:100%!important}
[role="dialog"]:has(.st-key-wwEditor) button[aria-label="Close"]{display:none}
.ww-meet{background:linear-gradient(125deg,#103f34,#206c55);color:#fff;border-radius:15px;padding:13px 15px;font-weight:650;overflow-wrap:anywhere}
.ww-meet small{display:block;color:#cfe6da;font-weight:400;font-size:12px}
.ww-step{display:flex;align-items:center;gap:9px;color:#153d34;font-weight:750;margin-top:6px}
.ww-step i{width:27px;height:27px;display:grid;place-items:center;border-radius:50%;background:#185c4a;color:#fff;font:700 13px system-ui}
.st-key-wwEditor input,.st-key-wwEditor textarea{font-size:16px!important}
.st-key-wwEditor textarea{min-height:300px;line-height:1.65}
.st-key-wwEditor [data-baseweb="input"],.st-key-wwEditor [data-baseweb="textarea"]{border-radius:13px}
.st-key-wwFind button{width:100%!important;background:#e4f0e9!important;border:1px solid #bdd8ca!important;color:#145744!important}
[data-testid="stLayoutWrapper"]:has(> .st-key-wwFooter){position:sticky;bottom:0;z-index:5}
.st-key-wwFooter{background:#fff;border-top:1px solid #e1eae4;padding:12px 0 calc(8px + env(safe-area-inset-bottom,0px));flex-wrap:nowrap!important}
.st-key-wwFooter>div{flex:1 1 0!important;width:auto!important;min-width:0}
.st-key-wwFooter button{width:100%!important}
.ww-cancel{min-height:48px;border:1px solid #cddad4;background:#fff;color:#253d36;font:inherit;font-size:14px;cursor:pointer}
.ww-cancel:disabled{opacity:.5}
@media(min-width:700px){
 .st-key-wwActions>div,.st-key-wwActions button{width:auto!important}
 .ww-ask{width:auto}
 .st-key-wwFind button{width:auto!important}
 .st-key-wwFooter{justify-content:flex-end}
 .st-key-wwFooter>div{flex:0 0 150px!important}
}
</style>
"""

# Stops an accidental outside tap or Escape from closing the editor and losing the draft.
# Cancel presses the hidden close button, which closes the dialog without reloading the page.
SCRIPT = """
<script>
(function () {
  document.querySelectorAll(".ww-cancel").forEach(function (b) {
    b.onclick = function () {
      b.closest('[role="dialog"]').querySelector('button[aria-label="Close"]').click();
    };
  });
  if (window.wwGuard) return;
  window.wwGuard = true;
  function guard(e) {
    var editor = document.querySelector('[role="dialog"] .st-key-wwEditor');
    if (!editor) return;
    var escape = e.key === "Escape";
    var outside = !e.key && e.target.closest && !e.target.closest('[role="dialog"],[data-baseweb="popover"]');
    if (escape || outside) { e.stopImmediatePropagation(); e.preventDefault(); }
  }
  ["keydown","keyup","pointerdown","pointerup","mousedown","mouseup","click"].forEach(function (t) {
    window.addEventListener(t, guard, true);
  });
})();
</script>
"""


def render(user, meeting, previous, meeting_label):
    if not has_permission(user, "manage_worship"):
        return
    mid = meeting["meeting_id"]
    song = previous or {}
    confirm, removing = "ww_confirm_" + mid, "ww_removing_" + mid
    busy = st.session_state.pop(removing, False)
    asking = st.session_state.get(confirm, False)
    editing = bool((song.get("lyrics") or "").strip())
    label = "Edit lyrics" if editing else "Add lyrics"
    icon = ":material/edit:" if editing else ":material/add:"
    st.html(STYLE)
    with st.container(key="wwActions", horizontal=True, vertical_alignment="center", gap="small"):
        if st.button(label, icon=icon, key="wwAdd", type="primary",
                     width="content", disabled=busy):
            st.session_state.pop(confirm, None)
            open_dialog = st.dialog(label, on_dismiss="ignore")(edit_song)
            open_dialog(user, meeting, previous, meeting_label, "ww_" + uuid4().hex)
        if not song.get("title"):
            return
        if not (asking or busy):
            st.button("Remove song", icon=":material/delete:", key="wwRemove", width="content",
                      on_click=st.session_state.update, args=({confirm: True},))
            return
        st.html('<div class="ww-ask">Remove this song?</div>', width="content")
        st.button("Removing…" if busy else "Yes, remove",
                  icon="spinner" if busy else ":material/delete:",
                  key="wwRemove", width="content", disabled=busy,
                  on_click=st.session_state.update, args=({removing: True, confirm: False},))
        st.button("Keep song", key="wwKeep", width="content", disabled=busy,
                  on_click=st.session_state.update, args=({confirm: False},))
    if busy:
        remove_song(user, meeting, song)


def remove_song(user, meeting, previous):
    """Remove the song, then redraw the page with fresh data."""
    try:
        require_permission(user, "manage_worship")
        publish(user, meeting, previous, previous.get("title", ""), previous.get("artist", ""),
                previous.get("link", ""), previous.get("lyrics", ""), True)
    except (PermissionError, ValueError) as exc:
        st.session_state["_ww_notice"] = (str(exc), "⚠️")
    except Exception:
        st.session_state["_ww_notice"] = ("Removal unconfirmed. Refresh to check the song.", "⚠️")
    else:
        page_cache.invalidate()
        st.session_state["_ww_notice"] = ("Song removed.", "✅")
    st.rerun()


def find_lyrics(title, artist):
    system_prompt = """
You are a worship song lyrics assistant helping Christian life
groups prepare songs for congregational worship.

Your task is to identify the requested song using its title
and artist, when provided.

Follow these instructions:

1. Identify the correct song and version.
2. Preserve the original wording, language and song structure.
3. Do not invent missing lyrics or rewrite existing lyrics.
4. Organise lyrics into their appropriate sections, such as
   Verse, Chorus, Pre-Chorus, Bridge, Refrain and Outro.
5. Identify sections naturally based on the song itself.
6. Place each lyrical line on a separate line.
7. Keep lines easy to read and follow while singing.
8. Separate sections with a blank line.
9. Preserve repeated verses, choruses and other repetitions.
10. Use square brackets for section headings, for example
    [Verse 1], [Chorus] and [Bridge].
11. Exclude advertisements, website recommendations, unrelated
    content, annotations, chords and promotional material.
12. Return plain text only, without Markdown, JSON or HTML.
13. Do not include introductions, explanations or commentary.

If the song cannot be reliably identified, briefly explain
what additional information is required.

Prioritise accuracy, readability and suitability for group worship.
"""

    return call_ai(
        system_prompt,
        f"Song title: {title}\nArtist or source: {artist}",
        max_tokens=8192,
        timeout=90,
    )


def step(number, text):
    st.html(f'<div class="ww-step"><i>{number}</i>{text}</div>')


def edit_song(user, meeting, previous, meeting_label, key):
    require_permission(user, "manage_worship")
    song = previous or {}
    state = st.session_state
    action = state.pop(key + "_action", "")
    busy = bool(action)
    body = key + "_lyrics"
    if body not in state:
        state[body] = editable_text(song.get("lyrics") or "")
    pending = state.pop(key + "_draft", None)
    if pending is not None:
        state[body] = pending
    with st.container(key="wwEditor"):
        st.html(f'<div class="ww-meet"><small>Song for</small>{escape(meeting_label)}</div>')
        with st.form(key, border=False, enter_to_submit=False):
            step(1, "Choose the song")
            left, right = st.columns(2)
            title = left.text_input("Song title", song.get("title", ""), max_chars=180, key=key+"_title")
            artist = right.text_input("Artist or source", song.get("artist", ""), max_chars=180, key=key+"_artist")
            with st.container(key="wwFind"):
                st.form_submit_button("Finding lyrics…" if action == "find" else "Find lyrics",
                    icon="spinner" if action == "find" else ":material/search:",
                    disabled=busy, on_click=state.update, args=({key+"_action": "find"},))
            step(2, "Check the lyrics")
            st.caption("Find lyrics replaces the text below. You can also paste your own.")
            lyrics = st.text_area("Lyrics", key=body, height=300, label_visibility="collapsed",
                                  placeholder="Find lyrics above or paste your own here.")
            link = st.text_input("Practice link (optional)", song.get("link", ""),
                                 placeholder="https://…", max_chars=2048, key=key+"_link")
            message = state.pop(key + "_error", None)
            if message:
                st.error(message)
            with st.container(key="wwFooter", horizontal=True, gap="small"):
                off = "disabled" if busy else ""
                st.html(f'<button type="button" class="ww-cancel" data-k="{key}" {off} '
                        'style="width:100%;border-radius:13px">Cancel</button>' + SCRIPT,
                        unsafe_allow_javascript=True)
                st.form_submit_button("Saving…" if action == "save" else "Save song", type="primary",
                    icon="spinner" if action == "save" else None, disabled=busy,
                    on_click=state.update, args=({key+"_action": "save"},))
        if not busy:
            return
        if action == "find":
            try:
                state[key+"_draft"] = find_lyrics(title, artist)
            except ValueError as exc:
                state[key+"_error"] = str(exc)
            except Exception:
                state[key+"_error"] = "Could not reach the lyrics service. Retry or paste the words."
            st.rerun(scope="fragment")
        if action == "save":
            try:
                if not title.strip():
                    raise ValueError("Enter a song title before saving.")
                formatted = prepare_update(song.get("lyrics") or "", lyrics, reformat=False)
                publish(user, meeting, previous, title, artist, link, formatted, False)
            except (PermissionError, ValueError) as exc:
                state[key+"_error"] = str(exc)
            except Exception:
                state[key+"_error"] = "Save unconfirmed. Refresh to check the song before retrying."
            else:
                page_cache.invalidate()
                state["_ww_notice"] = ("Lyrics saved.", "✅")
                st.rerun()
            st.rerun(scope="fragment")