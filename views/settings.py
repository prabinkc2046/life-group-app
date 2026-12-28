"""Admin settings. The router may pass preloaded feature flags via flags=."""
from uuid import uuid4
import streamlit as st
from modules import settings as store

GROUP = {
    "attendance_enabled": ("Attendance & RSVP", "Open Attendance and reply to meetings."),
    "schedule_enabled": ("Meeting schedule", "Show scheduled gatherings and weeks off."),
    "roster_enabled": ("Roster", "Show hosting, study and snack assignments."),
    "worship_enabled": ("Weekly worship", "Share songs, lyrics and practice links."),
    "reflections_enabled": ("Questions & reflections", "Share published study guides with members."),
}
DASH = {
    "dashboard_responsibilities": ("Meeting responsibilities", "Show hosts, study leads and snack households for the next and upcoming meetings."),
    "dashboard_attendance": ("Attendance & RSVP", "Show Coming, Pending and reply buttons."),
    "dashboard_upcoming": ("Upcoming meetings", "Show the next gatherings."),
    "dashboard_duties": ("My duties", "Show personal and household assignments."),
    "dashboard_worship": ("Weekly worship", "Show the song and lyrics on the dashboard."),
    "dashboard_reflections": ("Discussion", "Show published questions and reflections."),
}
ICONS = {"attendance_enabled": "✅", "schedule_enabled": "📅", "roster_enabled": "📋",
         "worship_enabled": "🎵", "reflections_enabled": "💬"}

HEADER = """
<style>
.lgs-head{background:radial-gradient(circle at 100% 0,#2f7a63,transparent 55%),linear-gradient(125deg,#0f3b31,#1b604c);border-radius:22px;padding:20px 22px;color:#fff}
.lgs-head h1{margin:0;padding:0;color:#fff;font-size:clamp(26px,6vw,34px)}
.lgs-head p{margin:5px 0 0;color:#d3eadf;font-size:.95rem}
.lgs-note{color:#50665e;font-size:.9rem;margin:6px 0 2px}
.lgs-title{display:flex;gap:11px;align-items:center;color:#153d34}
.lgs-title i{flex:0 0 40px;height:40px;display:grid;place-items:center;border-radius:13px;background:#e6f2eb;font-style:normal;font-size:19px}
.lgs-title b{display:block;line-height:1.3}.lgs-title small{display:block;color:#59716a;font-size:.82rem;line-height:1.4}

/* Settings tabs */
.st-key-lgSettings [role="tablist"]{
 display:flex!important;width:100%;box-sizing:border-box;gap:4px!important;
 background:#eaf2ed;padding:5px!important;border-radius:17px;align-items:stretch}
.st-key-lgSettings [role="tab"]{
 flex:1 1 0!important;min-width:0!important;min-height:50px;height:auto!important;
 display:flex;align-items:center;justify-content:center;border:0!important;
 border-radius:12px!important;padding:9px 5px!important;background:transparent;
 cursor:pointer;touch-action:manipulation;color:#153d34!important}
.st-key-lgSettings [role="tab"] p{
 color:inherit!important;font-size:1rem;font-weight:600;line-height:1.35;
 white-space:normal;text-align:center;margin:0}
.st-key-lgSettings [role="tab"][aria-selected="true"]{
 background:#fff!important;color:#145c49!important;
 box-shadow:inset 0 -3px #185c4a,0 2px 8px #103f341a!important}
.st-key-lgSettings [role="tab"]:focus-visible{outline:2px solid #185c4a!important;outline-offset:1px}
.st-key-lgSettings [data-baseweb="tab-highlight"],
.st-key-lgSettings [data-baseweb="tab-border"]{display:none!important}
@media(hover:hover){
 .st-key-lgSettings [role="tab"][aria-selected="false"]:hover{background:#ffffffa6!important}}
.st-key-lgSettings [role="tab"]:active{background:#d8e9df!important}
@media(max-width:640px){
 .st-key-lgSettings [role="tablist"]{padding:4px!important}
 .st-key-lgSettings [role="tab"]{min-height:48px;padding:8px 2px!important}
 .st-key-lgSettings [role="tab"] p{font-size:.9rem}}
@media(max-width:380px){
 .st-key-lgSettings [role="tab"] [data-testid="stIconMaterial"]{display:none}}
.st-key-lgAccess,.st-key-lgDash{display:grid!important;grid-template-columns:repeat(auto-fill,minmax(min(100%,400px),1fr));gap:12px}
.st-key-lgSettings [class*="st-key-lgCard_"]{background:#fff;border:1px solid #dce8e1;border-radius:18px;box-shadow:0 5px 16px #1441300d;height:100%}
.st-key-lgSettings [class*="st-key-lgRoles_"]{display:grid!important;grid-template-columns:1fr 1fr;gap:8px}
.st-key-lgSettings [class*="st-key-lgRoles_"]>div{background:#f2f7f4;border-radius:12px;padding:0 12px;width:100%!important}
.st-key-lgSettings [data-testid="stCheckbox"] label{min-height:46px;cursor:pointer;align-items:center}
.st-key-lgSettings [data-testid="stCheckbox"] p{font-weight:650}

[data-testid="stLayoutWrapper"]:has(> .st-key-lgSettingsFooter){position:sticky;bottom:0;z-index:4}
.st-key-lgSettingsFooter{background:var(--background-color,#f8faf8);border-top:1px solid #dce8e1;padding:10px 0 calc(10px + env(safe-area-inset-bottom,0px));display:flex!important;flex-direction:row!important;align-items:center;justify-content:space-between;flex-wrap:wrap}
.st-key-lgSettingsFooter>div{width:auto!important;max-width:100%}
.lgs-status{color:#185c4a;font-size:.9rem;font-weight:600;line-height:1.4}
.st-key-lgSettingsFooter button{min-height:46px;border-radius:12px!important;touch-action:manipulation}
.st-key-lgSettingsCancel button{background:#fff!important;color:#253d36!important;border:1px solid #cddad4!important}
.st-key-lgSettingsSave button{min-width:150px}
.lgs-skel{height:130px;border-radius:18px;background:#e2ede7;margin:12px 0;animation:lgsPulse 1s alternate infinite}
@keyframes lgsPulse{to{opacity:.45}}@keyframes lgsSpin{to{transform:rotate(360deg)}}
@media(max-width:640px){
.lgs-head{padding:17px}
.st-key-lgSettingsFooter>div{width:100%!important}
.lgs-status{text-align:center}
.st-key-lgSettingsFooter .st-key-lgButtons>div{flex:1 1 0!important;min-width:0}
.st-key-lgSettingsFooter button{width:100%!important;min-width:0!important}
}
@media(prefers-reduced-motion:reduce){.lgs-skel{animation:none}}
</style>
<div class="lgs-head"><h1>Settings</h1>
<p>Choose what your group can see. Admins can always open every page.</p></div>
"""

BUSY = """
<style>
.st-key-lgSettingsFooter button{pointer-events:none}
.st-key-lgSettingsSave button{justify-content:center;gap:8px}
.st-key-lgSettingsSave button>*{display:none}
.st-key-lgSettingsSave button::before{content:"";box-sizing:border-box;width:15px;height:15px;border:2px solid white;border-right-color:transparent;border-radius:50%;animation:lgsSpin .7s linear infinite}
.st-key-lgSettingsSave button::after{content:"Saving…";color:white}
</style><span role="status" style="position:absolute;clip-path:inset(50%)">Saving settings</span>
"""


def skeleton(slot):
    with slot.container():
        st.html(HEADER)
        field = st.empty()
        field.html('<div aria-busy="true" aria-label="Loading settings">' +
                   '<div class="lgs-skel"></div>' * 3 + '</div>')
        return field


def _title(icon, title, detail):
    st.html(f'<div class="lgs-title"><i aria-hidden="true">{icon}</i>'
            f'<div><b>{title}</b><small>{detail}</small></div></div>')


def _reset(prefix, original):
    for key, value in original.items():
        st.session_state[prefix+key] = value


@st.fragment
def _editor(user, original, prefix):
    if st.session_state.pop("_lg_settings_saved", False):
        st.toast("Group settings saved.", icon="✅")
    draft = {}

    def toggle(label, key):
        draft[key] = st.toggle(label, value=original[key], key=prefix+key)

    with st.container(key="lgSettings"):
        access, dash = st.tabs([":material/lock_open: Page access", ":material/dashboard: Dashboard"])
        with access:
            with st.container(key="lgAccess"):
                for key, (title, detail) in GROUP.items():
                    with st.container(border=True, key="lgCard_"+key):
                        _title(ICONS[key], title, detail)
                        with st.container(key="lgRoles_"+key):
                            toggle("Members", key)
                            toggle("Editors", "editor_"+key)
        with dash:
            st.html('<div class="lgs-note">These apply to everyone, including admins, even if the page '
                    'itself is switched off.</div>')
            with st.container(key="lgDash"):
                for key, (title, detail) in DASH.items():
                    with st.container(border=True, key="lgCard_"+key):
                        toggle(title, key)
                        st.caption(detail)

        changes = {k: v for k, v in draft.items() if original[k] != v}
        n = len(changes)
        busy = st.empty()
        with st.container(key="lgSettingsFooter", gap="small"):
            count = f"{n} unsaved change{'s' if n != 1 else ''}" if n else ""
            st.html(f'<div class="lgs-status" role="status" aria-live="polite">{count}</div>')
            with st.container(horizontal=True, horizontal_alignment="right", gap="small", key="lgButtons"):
                st.button("Discard", key="lgSettingsCancel", disabled=not n,
                          on_click=_reset, args=(prefix, original))
                clicked = st.button("Save changes", key="lgSettingsSave", type="primary", disabled=not n)
        if not clicked or not changes:
            return
        busy.html(BUSY)
        try:
            store.save(user, original, changes)
        except PermissionError:
            st.rerun()
        except ValueError as exc:
            busy.empty()
            st.error(str(exc))
        except Exception:
            busy.empty()
            st.error("Could not confirm the save. Refresh to check the settings before retrying.")
        else:
            # Refresh only this section, so the screen does not go blank.
            original.update(changes)
            st.session_state["_lg_settings_saved"] = True
            st.rerun(scope="fragment")


def render(user, slot, field=None, *, flags=None):
    if user.get("role") != "Admin":
        slot.error("Only administrators can manage group settings.")
        return
    if field is None:
        field = skeleton(slot)
    try:
        original = store.load() if flags is None else dict(flags)
        if set(original) != set(store.DEFAULTS) or any(type(v) is not bool for v in original.values()):
            raise ValueError("Check the feature settings in Google Sheets.")
    except ValueError as exc:
        field.error(str(exc))
        return
    except Exception:
        field.error("Could not load settings. Check your connection and refresh.")
        return
    with field.container():
        _editor(user, original, "lgDraft_"+uuid4().hex+"_")