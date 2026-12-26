"""Dashboard worship card. The dashboard supplies the selected meeting's public song."""
from html import escape

import streamlit as st

from modules.worship import valid_link
from views import lyrics_reader


STYLE = """
<style>
.st-key-lgSong .song-name{color:#185c4a;font-size:1.35rem;font-weight:700;overflow-wrap:anywhere}
.ww-sheet{max-width:34rem;margin:8px auto 16px;color:#173d32;
font:500 clamp(18px,1rem + .4vw,20px)/1.75 system-ui}
.ww-sheet.ww-large{font-size:clamp(22px,3vw,29px);line-height:1.6}
.ww-part{margin-bottom:1.2em;padding:0 14px;border-left:4px solid transparent}
.ww-chorus{background:#edf5f0;border-left-color:#357864;border-radius:0 12px 12px 0;
padding-top:10px;padding-bottom:10px;font-weight:650}
.ww-part-label{font-size:.75em;font-weight:700;color:#357864}
.ww-lines{white-space:pre-wrap;overflow-wrap:anywhere}
</style>"""


def skeleton(*, placeholder=None):
    """Reserve the card in the dashboard and return its content slot."""
    with st.container(border=True, key="lgSong"):
        st.subheader("Weekly worship", anchor="weekly-worship")
        field = st.empty()
        if placeholder:
            field.html(placeholder)
        return field


def show(song, compact=True):
    if not song.get("title"):
        st.caption("No song selected for this gathering yet.")
        return
    st.html(f'<div class="song-name">{escape(song["title"])}</div>')
    if song.get("artist"):
        st.text(song["artist"])
    try:
        link = valid_link(song.get("link", ""))
    except ValueError:
        st.caption("An editor needs to update the practice link.")
    else:
        if link:
            st.link_button("Open practice link ↗", link, width="stretch")
    lyrics_reader.render(song.get("lyrics"), compact=compact)