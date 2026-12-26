"""Read-only lyrics display for the worship page and compact cards."""
from html import escape

import streamlit as st

from modules.lyrics_format import read_sections


STYLE = """
<style>
.ww-sheet .ww-part.ww-warm,.ww-sheet .ww-part.ww-quiet {
    border-radius:10px;padding:12px 14px; margin-block:1em;
}
.ww-sheet .ww-warm {background:#fcf5e6;border-left:3px solid #c19044;color:#584325}
.ww-sheet .ww-warm .ww-part-label {color:#835c21}
.ww-sheet .ww-quiet {background:#f0f4f7;color:#324958}
.ww-sheet .ww-quiet .ww-part-label {color:#426072}
.ww-sheet .ww-part-label {overflow-wrap:anywhere;margin-bottom:.25em}
.ww-sheet .ww-lines {white-space:pre-wrap;overflow-wrap:anywhere}
@media(max-width:640px){
.ww-sheet .ww-part.ww-warm,.ww-sheet .ww-part.ww-quiet {padding:10px 7px}
}
</style>"""


def lyric_sheet(lyrics, large=False):
    blocks = []
    for part in read_sections(lyrics)["sections"]:
        title = escape(part["label"])
        text = escape("\n".join(part["lines"]))
        style = part.get("style", "plain")
        extra = {"accent": " ww-chorus", "warm": " ww-warm", "quiet": " ww-quiet"}.get(style, "")
        label = f'<div class="ww-part-label">{title}</div>' if title else ""
        blocks.append(f'<div class="ww-part{extra}">{label}<div class="ww-lines">{text}</div></div>')
    size = " ww-large" if large else ""
    return STYLE + f'<div class="ww-sheet{size}">{"".join(blocks)}</div>'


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