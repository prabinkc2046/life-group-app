"""Read-only lyrics display for the worship page and compact cards."""
from html import escape

import streamlit as st

from modules.lyrics_format import read_sections


def lyric_sheet(lyrics, large=False):
    blocks = []
    for part in read_sections(lyrics)["sections"]:
        heading, lines = part["label"], part["lines"]
        chorus = part["type"] in ("chorus", "refrain")
        label = f'<div class="ww-part-label">{escape(heading)}</div>' if heading else ""
        text = escape("\n".join(lines))
        blocks.append(f'<div class="ww-part{" ww-chorus" if chorus else ""}">'
                      f'{label}<div class="ww-lines">{text}</div></div>')
    size = " ww-large" if large else ""
    return f'<div class="ww-sheet{size}">{"".join(blocks)}</div>'


def render(lyrics, *, compact=False):
    if not lyrics:
        return
    with st.expander("Lyrics", expanded=not compact):
        if compact:
            _dashboard_lyrics(lyrics)
        else:
            large = st.toggle("Large text", key="wwLargeLyrics")
            st.html(lyric_sheet(lyrics, large))


@st.fragment
def _dashboard_lyrics(lyrics):
    """Resize only the dashboard lyrics, keeping the expander open."""
    large = st.toggle("Large text", key="wwDashboardLargeLyrics")
    st.html(lyric_sheet(lyrics, large))
