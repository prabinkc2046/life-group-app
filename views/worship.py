"""Weekly worship page, meeting selection and dashboard card."""
from views import lyrics_editor, lyrics_reader
from datetime import date
from html import escape
import streamlit as st
from modules import page_cache
from modules.authentication import require_permission, has_permission
from modules.database import get_database
from modules.database import weekly_read
from modules.worship import TAB, parse
from modules.worship import load, valid_link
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
.ww-sheet{max-width:34rem;margin:8px auto 16px;color:#173d32;
font:500 clamp(18px,1rem + .4vw,20px)/1.75 system-ui}
.ww-sheet.ww-large{font-size:clamp(22px,3vw,29px);line-height:1.6}
.ww-part{margin-bottom:1.2em;padding:0 14px;border-left:4px solid transparent}
.ww-chorus{background:#edf5f0;border-left-color:#357864;border-radius:0 12px 12px 0;
padding-top:10px;padding-bottom:10px;font-weight:650}
.ww-part-label{font-size:.75em;font-weight:700;color:#357864}
.ww-lines{white-space:pre-wrap;overflow-wrap:anywhere}
.ww-practice,.ww-practice:visited,.st-key-wwAdd button,.st-key-wwRemove button,.st-key-wwKeep button{
 display:inline-flex!important;align-items:center;justify-content:center;gap:7px;
 min-height:38px!important;width:fit-content!important;padding:6px 11px!important;
 color:#185c4a!important;background:transparent!important;border:0!important;
 border-radius:9px!important;box-shadow:none!important;text-decoration:none!important;
 font:600 14px/1.35 system-ui!important;transition:background .15s}
.st-key-wwAdd button p,.st-key-wwRemove button p,.st-key-wwKeep button p{font:inherit!important;color:inherit!important}
.st-key-wwAdd button{background:#edf5ef!important}
.st-key-wwRemove button{color:#a23b32!important}
.ww-practice:hover,.ww-practice:active,.st-key-wwAdd button:hover,.st-key-wwKeep button:hover{background:#dfeee5!important}
.st-key-wwRemove button:hover{background:#fbeceb!important}
.ww-practice:focus-visible,.st-key-wwAdd button:focus-visible,.st-key-wwRemove button:focus-visible{outline:2px solid #20735c;outline-offset:2px}
[role="dialog"]:has(.st-key-wwEditor){max-width:min(38rem,calc(100vw - 20px));max-height:94dvh;overflow-y:auto}
.st-key-wwEditor [data-testid="stForm"]{border:0!important;padding:clamp(12px,3vw,20px)!important;box-sizing:border-box;box-shadow:none!important}
.st-key-wwEditor textarea{font:16px/1.55 system-ui!important}
.st-key-wwEditor [data-testid="stVerticalBlock"]{gap:.65rem}
@media(max-width:550px){
.ww-practice,.st-key-wwAdd button,.st-key-wwRemove button,.st-key-wwKeep button{min-height:44px!important;padding-inline:9px!important}
.st-key-wwEditor input{font-size:16px!important}
.st-key-wwEditor textarea{max-height:26dvh}
}
.st-key-wwReader [data-testid="stExpander"] details{padding:clamp(6px,1vw,12px) clamp(8px,1.4vw,16px)!important;box-sizing:border-box;background:white;border:1px solid #dce7df;border-radius:16px}
.st-key-wwReader summary{min-height:48px;padding-inline:16px}
.st-key-wwReader summary p{font-weight:650;color:#174738}
@media(max-width:550px){
.ww-title,.ww-artist{max-width:73%}
.ww-artist{font-size:14px}
.ww-part{padding-left:8px;padding-right:4px}
}
.st-key-wwPlanner{background:#fff;border:1px solid #d8e7df!important;border-radius:18px!important;
padding:clamp(14px,2vw,24px)!important;box-shadow:0 3px 14px #123f3206}
.wwPrompt{color:#16493b;font-size:1.06rem;font-weight:650;line-height:1.45;margin-bottom:3px}
.st-key-wwPlanner [data-testid="stSelectbox"] label p{font-weight:650!important;color:#285246}
.st-key-wwPlanner [data-baseweb="select"]>div{min-height:48px;background:#f3f8f5!important;
border:1px solid #b5cfc2!important;border-radius:12px!important}
.st-key-wwPlanner [data-baseweb="select"]:focus-within>div{box-shadow:0 0 0 3px #22715424}
.st-key-wwPlanner .st-key-wwAdd button{background:#155d49!important;color:#fff!important;
min-height:48px!important;padding:10px 22px!important;font:700 16px/1.3 system-ui!important;
border-radius:12px!important;box-shadow:0 2px 5px #14554020!important}
.st-key-wwPlanner .st-key-wwAdd button:hover{background:#0d4939!important}
.st-key-wwPlanner .st-key-wwAdd button *{color:white!important}
.st-key-wwPlanner .st-key-wwRemove button,.st-key-wwPlanner .st-key-wwKeep button{min-height:44px!important}
.wwBlank{display:flex;align-items:center;gap:16px;background:#eff6f1;border-radius:16px;
padding:clamp(14px,2vw,22px);color:#194839;line-height:1.45}
.wwBlank>div:last-child>div{font-size:.92rem;color:#506c61;margin-top:3px}
.wwDay{flex:0 0 54px;text-align:center;background:white;border:1px solid #d9e7df;
border-radius:12px;overflow:hidden}
.wwDay span{display:block;background:#195a48;color:white;text-transform:uppercase;
font-size:.71rem;letter-spacing:.09em;font-weight:700;padding:3px}
.wwDay strong{font-size:1.25rem;line-height:1.7}
@media(max-width:760px){
.st-key-wwPlanner [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]){flex-wrap:wrap!important;gap:4px!important}
.st-key-wwPlanner [data-testid="stColumn"]{flex:1 1 100%!important;width:100%!important;min-width:0!important}
.st-key-wwTools .st-key-wwAdd,.st-key-wwTools .st-key-wwAdd button,
.st-key-wwTools [data-testid="stHorizontalBlock"]>div:has(.st-key-wwAdd){width:100%!important;flex-basis:100%!important}
.st-key-wwPlanner [data-baseweb="select"]>div{font-size:.92rem!important}
.wwBlank{gap:10px}
}
</style>"""

def skeleton(slot, loading=True):
    with slot.container():
        st.html(STYLE + """<div class="sc-head"><small>MAIN MENU / WORSHIP</small>
        <h1>Weekly worship</h1></div>""")
        field = st.empty()
        if not loading:
            return field
        field.html("""<div class="sc-panel" aria-busy="true">Meeting date
        <div class="sc-line" style="width:100%;height:48px;margin:14px 0"></div>
        <div class="sc-line" style="width:45%;height:15px;margin:10px 0"></div></div>""")
    return field


def show(song, compact=False, *, editor=None):
    if not song.get("title"):
        st.html('<div class="ww-empty"><div class="ww-label">WEEKLY WORSHIP</div>'
                'No song has been selected for this gathering yet.</div>')
        if editor:
            editor()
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
        link = ""
        st.caption("An editor needs to update the practice link.")
    if link or editor:
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            if link:
                st.html(f'<a class="ww-practice" href="{escape(link, quote=True)}" '
                        'target="_blank" rel="noopener noreferrer">Practice '
                        '<span aria-hidden="true">↗</span></a>', width="content")
            if editor:
                editor()
    lyrics_reader.render(song.get("lyrics"), compact=compact)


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
    can_edit = has_permission(user, "manage_worship")
    ids = sorted(meetings, key=lambda k: (meetings[k]["meeting_date"], meetings[k]["meeting_time"]))

    def day(mid):
        return date.fromisoformat(meetings[mid]["meeting_date"])

    def label(mid):
        return f"{day(mid):%A, %d %B %Y} · {fmt(meetings[mid]['meeting_time'])}"

    def has_lyrics(mid):
        return bool(str((songs.get(mid) or {}).get("lyrics") or "").strip())

    def option(mid):
        short = f"{day(mid):%a %d %b %Y}"
        status = "Lyrics ready" if has_lyrics(mid) else "No lyrics"
        return f"{short} · {status}"

    # Keep the meeting stable when a save changes the dropdown's status text.
    if st.session_state.get("song_meeting") not in ids:
        st.session_state.song_meeting = ids[0]
    def choose():
        st.session_state.song_meeting = st.session_state.wwDatePicker

    notice = st.session_state.pop("_ww_notice", None)
    if notice:
        st.toast(notice[0], icon=notice[1])

    with st.container(key="wwPlanner", border=True, gap="small"):
        st.html('<div class="wwPrompt">' + (
            "Choose a date, then add or edit the lyrics." if can_edit
            else "Choose a date to see the song and lyrics."
        ) + '</div>')
        if can_edit:
            picker, tools = st.columns([1.25, 1], gap="small", vertical_alignment="center")
        else:
            picker = st.container()

        with picker:
            st.session_state.wwDatePicker = st.session_state.song_meeting
            mid = st.selectbox("Meeting date", ids, key="wwDatePicker", on_change=choose,
                               format_func=option)
            st.caption(f"{fmt(meetings[mid]['meeting_time'])} · Brisbane time")

        song = songs.get(mid) or {}
        ready = has_lyrics(mid)
        if can_edit:
            with tools:
                with st.container(key="wwTools", horizontal=True, vertical_alignment="center", gap="small"):
                    lyrics_editor.render(user, meetings[mid], songs.get(mid), label(mid))
        else:
            st.caption("To add or change lyrics, ask your group admin for worship editing access.")

    if not song.get("title"):
        if ready:
            lyrics_reader.render(song.get("lyrics"), compact=False)
        else:
            message = ("Add lyrics to enter the song title, lyrics and an optional practice link."
                       if can_edit else "The song will appear here when your group adds it.")
            st.html(f'<div class="wwBlank"><div class="wwDay"><span>{day(mid):%b}</span>'
                    f'<strong>{day(mid).day}</strong></div><div><strong>No song yet for {day(mid):%A, %d %B}</strong>'
                    f'<div>{message}</div></div></div>')
        return
    show(song)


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
        field.info("No upcoming meetings. Ask an admin to schedule a meeting before adding lyrics.")
        return
    with field.container(key="wwReader"):
        panel(user,meetings,songs)