"""Song editing and removal controls for authorised worship editors."""
import streamlit as st

from modules import page_cache
from modules.authentication import require_permission, has_permission
from modules.lyrics_format import editable_text, prepare_update
from modules.worship import publish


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
    if st.button(label, icon=icon, key="wwAdd",
                 width="content", disabled=busy):
        st.session_state.pop(confirm, None)
        open_dialog = st.dialog(label, dismissible=False)(edit_song)
        open_dialog(user, meeting, previous, meeting_label)
    if not song.get("title"):
        return
    if not (asking or busy):
        st.button("Remove song", icon=":material/delete:", key="wwRemove", width="content",
                  on_click=st.session_state.update, args=({confirm: True},))
        return
    st.button("Removing…" if busy else "Confirm remove",
              icon="spinner" if busy else ":material/delete:",
              key="wwRemove", width="content", disabled=busy,
              on_click=st.session_state.update, args=({removing: True, confirm: False},))
    st.button("Keep", key="wwKeep", width="content", disabled=busy,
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


def edit_song(user, meeting, previous, meeting_label):
    require_permission(user, "manage_worship")
    song = previous or {}
    key = "ww_" + meeting["meeting_id"] + "_" + song.get("updated_at", "new")
    busy = key + "_saving"
    saving = st.session_state.pop(busy, False)
    with st.container(key="wwEditor"):
        st.caption(meeting_label)
        with st.form(key, border=False, enter_to_submit=False):
            title = st.text_input("Song title", song.get("title", ""), max_chars=180)
            artist = st.text_input("Artist or source", song.get("artist", ""), max_chars=180)
            link = st.text_input("Practice link", song.get("link", ""),
                                 placeholder="https://…", max_chars=2048)
            lyrics = st.text_area("Lyrics", editable_text(song.get("lyrics") or ""), height=200,
                placeholder="Verse 1\n…\n\nChorus\n…",
                help="Paste lyrics you have permission to share. Sections are formatted automatically on save.")
            reformat = False
            if song.get("lyrics"):
                reformat = st.checkbox("Clean and format again with AI",
                    help="Use this to clean an existing song without editing its words.")
            error = st.empty()
            message = st.session_state.pop(key + "_error", None)
            if message:
                error.error(message)
            # One slot with the same two buttons in both states, so none is left behind.
            with st.empty().container(horizontal=True, horizontal_alignment="right"):
                cancel = st.form_submit_button("Cancel", disabled=saving, type="tertiary")
                st.form_submit_button("Saving…" if saving else "Save", type="primary",
                    icon="spinner" if saving else None, disabled=saving,
                    on_click=st.session_state.update, args=({busy: True},))
        if cancel:
            st.rerun()
        if not saving:
            return
        try:
            original = song.get("lyrics", "")
            formatted = prepare_update(original or "", lyrics, reformat=reformat)
            publish(user, meeting, previous, title, artist, link, formatted, False)
        except (PermissionError, ValueError) as exc:
            st.session_state[key + "_error"] = str(exc)
        except Exception:
            st.session_state[key + "_error"] = "Save unconfirmed. Refresh to check the song before retrying."
        else:
            page_cache.invalidate()
            st.session_state["_ww_notice"] = ("Lyrics saved.", "✅")
            st.rerun()
        st.rerun(scope="fragment")