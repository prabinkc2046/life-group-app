"""Read-only lyrics display for the worship page and compact cards."""
from html import escape

import streamlit as st

from modules.lyrics_format import read_sections


# Phone layout: give the width to the words. Kept here so both pages share it.
MOBILE = """
<style>
@media(max-width:620px){
.st-key-lgSong{padding:12px 10px!important}
.st-key-wwReader [data-testid="stExpander"] details{padding:2px!important}
.st-key-lgSong [data-testid="stExpanderDetails"],
.st-key-wwReader [data-testid="stExpanderDetails"]{padding-left:6px!important;padding-right:6px!important}
div.ww-sheet{max-width:100%;margin:4px 0 8px;font-size:clamp(15px,4.3vw,19px);line-height:1.7}
div.ww-sheet.ww-large{font-size:clamp(19px,5.6vw,25px);line-height:1.55}
div.ww-sheet .ww-part{padding-left:0;padding-right:0;border-left-width:0}
div.ww-sheet .ww-part.ww-chorus{padding:8px 4px 8px 7px;border-left-width:3px}
div.ww-sheet .ww-lines{text-wrap:pretty}
}
</style>"""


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
    return f'{MOBILE}<div class="ww-sheet{size}">{"".join(blocks)}</div>'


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