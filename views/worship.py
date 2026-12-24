"""Worship reader, dashboard card and editor."""
from datetime import date
from html import escape
import streamlit as st
from modules import page_cache
from modules.authentication import require_permission, has_permission
from modules.database import get_database
from modules.database import weekly_read
from modules.worship import TAB, parse
from modules.worship import load, publish, valid_link
from views.meeting_schedule import CSS, fmt
from views.sidebar import navigate

STYLE = CSS + """
<style>
.ww-cover{position:relative;isolation:isolate;overflow:hidden;border-radius:19px;
background:
radial-gradient(ellipse 36% 47% at 101% 109%,#144838 98%,#e6c582 99%,transparent 100%),
radial-gradient(ellipse 30% 45% at 91% 110%,#337762 99%,transparent 100%),
radial-gradient(ellipse 24% 55% at 101% 102%,#649783 99%,transparent 100%),
radial-gradient(circle at 87% 50%,#ffdb91 0 20px,transparent 21px 28px,#efda9455 29px,transparent 30px 38px,#efda9420 39px,transparent 40px),
linear-gradient(112deg,#103d35,#196050 68%,#367962);
padding:clamp(21px,3vw,36px);box-shadow:0 5px 16px #143e3010}
.ww-label{font:700 11px/1.5 system-ui;letter-spacing:.14em;color:#ffdfa0}
.ww-title{font:700 clamp(25px,3vw,38px)/1.18 system-ui;letter-spacing:-.035em;
color:#fff;margin:11px 0 0;max-width:71%;overflow-wrap:anywhere}
.ww-artist{font:500 16px/1.5 system-ui;color:#d6eee3;margin-top:8px;max-width:70%;overflow-wrap:anywhere}
.ww-mini{padding:17px;border-radius:14px}
.ww-mini .ww-title{font-size:21px;margin-top:6px}
.ww-mini .ww-artist{font-size:14px;margin-top:4px}
.ww-empty{padding:23px;background:#f1f6f0;border:1px dashed #b3cfc1;border-radius:16px;color:#355e50}
.ww-empty .ww-label{color:#487164;margin-bottom:7px}
.ww-lines{white-space:pre-wrap;font:500 18px/1.75 system-ui;color:#173d32;
overflow-wrap:anywhere;border-left:3px solid #e4c17c;padding:0 0 0 clamp(12px,2vw,24px);margin:8px 0 16px}
.ww-lines.ww-large{font-size:clamp(22px,3vw,29px);line-height:1.6}
.st-key-wwReader .stLinkButton a{background:#f0f6ef!important;color:#154f40!important;border:1px solid #cddfd3!important;border-radius:13px}
.st-key-wwReader .stLinkButton a:hover{background:#dfede3!important}
.st-key-wwReader [data-testid="stExpander"] details{background:white;border:1px solid #dce7df;border-radius:16px}
.st-key-wwReader summary{min-height:48px;padding-inline:16px}
.st-key-wwReader summary p{font-weight:650;color:#174738}
.st-key-wwReader [data-testid="stForm"]{border:none;padding:0}
@media(max-width:550px){
.ww-title,.ww-artist{max-width:73%}
.ww-artist{font-size:14px}
.ww-lines{font-size:17px}
}
.st-key-worshipBusy button:before{content:"";display:inline-block;width:14px;height:14px;
border:2px solid currentColor;border-right-color:transparent;border-radius:50%;margin-right:8px;
animation:sc-spin .7s linear infinite}
@media(prefers-reduced-motion:reduce){.st-key-worshipBusy button:before{animation:none}}
</style>"""


def skeleton(slot, loading=True):
    with slot.container():
        st.html(STYLE + """<div class="sc-head"><small>MAIN MENU / WORSHIP</small>
        <h1>Weekly worship</h1><p>Choose a gathering to see the song and practise together.</p></div>""")
        field = st.empty()
        if not loading:
            return field
        field.html("""<div class="sc-panel" aria-busy="true">Meeting · Brisbane time
        <div class="sc-line" style="width:45%;margin:16px 0 32px"></div>Song
        <div class="sc-line" style="width:100%;height:145px;margin:16px 0"></div></div>""")
    return field


def show(song, compact=False):
    if not song.get("title"):
        st.html('<div class="ww-empty"><div class="ww-label">WEEKLY WORSHIP</div>'
                'No song has been selected for this gathering yet.</div>')
        return
    artist = escape(song.get("artist") or "")
    credit = f'<div class="ww-artist">{artist}</div>' if artist else ""
    st.html(f"""
    <div class="ww-cover {'ww-mini' if compact else ''}">
      <div class="ww-label">WORSHIP SONG</div>
      <div class="ww-title" role="heading" aria-level="2">{escape(song["title"])}</div>
      {credit}
    </div>""")
    try:
        link = valid_link(song.get("link", ""))
    except ValueError:
        st.caption("An editor needs to update the practice link.")
    else:
        if link:
            st.link_button("Open practice link ↗", link, width="stretch")
    if song.get("lyrics"):
        with st.expander("Lyrics", expanded=not compact):
            large = not compact and st.toggle("Large text", key="wwLargeLyrics")
            size = " ww-large" if large else ""
            st.html(f'<div class="ww-lines{size}">{escape(song["lyrics"])}</div>')


def go():
    if st.session_state.get("dashboard_meeting"):
        st.session_state.song_meeting = st.session_state.dashboard_meeting
    navigate("worship")


def dashboard_card(field, mid):
    if not mid:
        field.caption("No upcoming meeting scheduled.")
        return
    try:
        song = load(get_database())[2].get(mid,{})
    except Exception:
        field.caption("Song unavailable. Open Weekly worship to retry.")
        return
    with field.container():
        st.html(STYLE)
        show(song, compact=True)


@st.fragment
def panel(user, meetings, songs):
    def label(mid):
        m = meetings[mid]
        return date.fromisoformat(m["meeting_date"]).strftime("%A, %d %B %Y")+" · "+fmt(m["meeting_time"])
    ids = sorted(meetings, key=lambda k: meetings[k]["meeting_date"])
    if st.session_state.get("song_meeting") not in ids:
        st.session_state.song_meeting = ids[0]
    mid = st.selectbox("Meeting · Brisbane time", ids, format_func=label, key="song_meeting")
    song = songs.get(mid,{})
    show(song)
    if not has_permission(user,"manage_worship"):
        return
    key = "song_"+mid+"_"+song.get("updated_at","new")
    with st.expander("Edit weekly song", expanded=not song.get("title")):
        st.caption(label(mid))
        with st.form(key, enter_to_submit=False):
            title = st.text_input("Song title",song.get("title",""),max_chars=180)
            artist = st.text_input("Artist or source",song.get("artist",""),max_chars=180)
            link = st.text_input("Practice link",song.get("link",""),placeholder="https://…",max_chars=2048)
            lyrics = st.text_area("Lyrics",song.get("lyrics",""),height=220,
                                  help="Paste text you have permission to share. Line breaks are preserved.")
            remove = bool(song.get("title")) and st.checkbox("Remove this song and its lyrics from this meeting")
            button = st.empty()
            with button.container():
                clicked = st.form_submit_button("Save changes",type="primary",width="stretch")
            if clicked:
                with button.container(key="worshipBusy"):
                    st.form_submit_button("Saving…",disabled=True,width="stretch")
                try:
                    updated = publish(user,meetings[mid],songs.get(mid),title,artist,link,lyrics,remove)
                except (PermissionError,ValueError) as exc:
                    st.toast(str(exc),icon="⚠️")
                except Exception:
                    st.toast("Save unconfirmed. Refresh to check the song.",icon="⚠️")
                else:
                    songs.clear()
                    songs.update(updated)
                    st.toast("Song removed." if remove else "Song saved.",icon="✅")
                st.rerun(scope="fragment")


def render(user,slot,field):
    require_permission(user,"view_worship")
    try:
        def load_page():
            db = get_database()
            return weekly_read(db, user, TAB, parse)[:2]
        meetings, songs = page_cache.fetch("worship",user,load_page)
    except (PermissionError,ValueError) as exc:
        field.error(str(exc))
        return
    except Exception:
        field.error("Could not load worship. Check Google Sheets and select Refresh.")
        return
    if not meetings:
        field.info("No upcoming gatherings scheduled.")
        return
    with field.container(key="wwReader"):
        panel(user,meetings,songs)