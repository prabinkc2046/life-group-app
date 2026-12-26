"""Dashboard worship card."""
from html import escape

import streamlit as st

from modules.worship import valid_link
from views import lyrics_reader


STYLE = """
<style>

.st-key-lgSong .song-name {
    color: #185c4a;
    font-size: 1.35rem;
    font-weight: 700;
    overflow-wrap: anywhere;
}

.ww-sheet {
    max-width: 34rem;
    margin: 8px auto 16px;
    color: #173d32;
    font: 500 clamp(18px, 1rem + .4vw, 20px)/1.75 system-ui;
}

.ww-sheet.ww-large {
    font-size: clamp(22px, 3vw, 29px);
    line-height: 1.6;
}

.ww-part {
    margin-bottom: 1.2em;
    padding: 0 14px;
    border-left: 4px solid transparent;
}

.ww-chorus {
    background: #edf5f0;
    border-left-color: #357864;
    border-radius: 0 12px 12px 0;
    padding-top: 10px;
    padding-bottom: 10px;
    font-weight: 650;
}

.ww-part-label {
    font-size: .75em;
    font-weight: 700;
    color: #357864;
    margin-bottom: 4px;
}

.ww-lines {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    word-break: normal;
}


/* ==========================================
   MOBILE LYRICS OPTIMISATION
   ========================================== */

@media (max-width: 640px) {

    .st-key-lgSong {
        padding-inline: 10px !important;
    }

    .st-key-lgSong [data-testid="stExpander"] details {
        padding: 0 !important;
    }

    .st-key-lgSong [data-testid="stExpanderDetails"] {
        padding: 10px 6px !important;
    }

    .st-key-lgSong .ww-sheet {
        width: 100%;
        max-width: none;
        box-sizing: border-box;
        margin: 6px 0 12px;
        padding: 0;
        font-size: 16px;
        line-height: 1.75;
        letter-spacing: -0.2px;
    }

    .st-key-lgSong .ww-sheet.ww-large {
        font-size: 20px;
        line-height: 1.65;
        letter-spacing: -0.25px;
    }

    .st-key-lgSong .ww-part {
        width: 100%;
        box-sizing: border-box;
        margin-bottom: 22px;
        padding: 0 2px;
        border-left: none;
    }

    .st-key-lgSong .ww-chorus {
        padding: 10px 6px;
        border-left: 3px solid #357864;
        border-radius: 0 10px 10px 0;
        background: #edf5f0;
        font-weight: 600;
    }

    .st-key-lgSong .ww-part-label {
        font-size: 13px;
        margin-bottom: 5px;
        letter-spacing: 0.3px;
    }

    .st-key-lgSong .ww-lines {
        width: 100%;
        padding: 0;
        margin: 0;
        white-space: pre-line;
        overflow-wrap: anywhere;
        word-break: normal;
        hyphens: none;
    }

    .st-key-lgSong .ww-part:last-child {
        margin-bottom: 4px;
    }
}


/* Smaller phones */

@media (max-width: 375px) {

    .st-key-lgSong {
        padding-inline: 8px !important;
    }

    .st-key-lgSong .ww-sheet {
        font-size: 15px;
        line-height: 1.75;
    }

    .st-key-lgSong .ww-sheet.ww-large {
        font-size: 19px;
    }

    .st-key-lgSong .ww-chorus {
        padding: 9px 4px;
    }

}

</style>
"""


def skeleton(*, placeholder=None):
    """Reserve the card in the dashboard."""

    with st.container(border=True, key="lgSong"):
        st.subheader(
            "Weekly worship",
            anchor="weekly-worship",
        )

        field = st.empty()

        if placeholder:
            field.html(placeholder)

        return field


def show(song, compact=True):

    if not song.get("title"):
        st.caption(
            "No song selected for this gathering yet."
        )
        return

    st.html(
        f'<div class="song-name">'
        f'{escape(song["title"])}'
        f'</div>'
    )

    if song.get("artist"):
        st.text(song["artist"])

    try:
        link = valid_link(song.get("link", ""))

    except ValueError:
        st.caption(
            "An editor needs to update the practice link."
        )

    else:
        if link:
            st.link_button(
                "Open practice link ↗",
                link,
                width="stretch",
            )

    lyrics_reader.render(
        song.get("lyrics"),
        compact=compact,
    )