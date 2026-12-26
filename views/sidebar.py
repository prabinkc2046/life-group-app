"""Life Group navigation. Page permissions are still checked by the router."""
from html import escape
import streamlit as st
from modules.authentication import sign_out_button, has_permission
from modules.page_cache import clear

# Keep one capture listener across reruns. A new run starts a lock and a
# matching completion releases it, including when the page raises an error.
_guard = st.components.v2.component("lifegroup.sidebar_guard", html="<span></span>", js="""
export default function({parentElement, data}) {
    const app = parentElement.closest('[data-testid="stApp"]');
    if (!app) return;
    if (!app.lgGuard) {
        const guard = app.lgGuard = {pending:false, run:0, finished:0};
        app.addEventListener('click', event => {
            const button = event.target.closest('[data-testid="stSidebar"] [class*="st-key-nav_"] button');
            if (!button || button.disabled) return;
            if (guard.pending || guard.finished < guard.run) {
                event.preventDefault();
                event.stopImmediatePropagation();
                return;
            }
            guard.pending = true;
            // Recover from a lost click before a run has been acknowledged.
            clearTimeout(guard.timer);
            guard.timer = setTimeout(() => {guard.pending=false}, 30000);
        }, true);
    }
    const guard = app.lgGuard;
    if (data.run > guard.run) {
        guard.run = data.run;
        guard.pending = false;
        clearTimeout(guard.timer);
    }
    if (data.done) guard.finished = Math.max(guard.finished, data.run);
}
""", isolate_styles=False)


def navigation_complete():
    # Sign-out clears session state, so there may be no active navigation.
    run = st.session_state.get("_lg_nav_run")
    if run is None:
        return
    with st.sidebar:
        _guard(key="lgNavigationEnd", height=1,
               data={"run": run, "done": True})

STYLE = """
<style>
[data-testid="stSidebar"]:has(.lg-brand){background:#f3f7f2!important;border-right:1px solid #dce6df}
[data-testid="stSidebar"] [data-testid="stSidebarContent"]:has(.lg-brand){padding-top:0!important}
.st-key-lgMenu{gap:3px!important}
.st-key-lgMenu [data-testid="stVerticalBlock"]{gap:3px!important}
.lg-brand{padding:19px 16px;border-radius:18px;background:
radial-gradient(circle at 105% 106%,transparent 48px,#ffffff24 49px,transparent 50px 62px,#ffffff20 63px,transparent 64px),
linear-gradient(120deg,#103f35,#216950);color:white}
.lg-brand strong{display:block;font:700 21px/1.3 system-ui;letter-spacing:-.6px;color:white}
.lg-brand small{display:block;color:#d6e9df;font:13px/1.5 system-ui;margin-top:3px}
.lg-sprout{display:block;width:22px;height:17px;position:relative;margin-bottom:9px}
.lg-sprout:before,.lg-sprout:after{content:"";position:absolute;background:#ffda90;width:11px;height:15px;right:0;border-radius:100% 0}
.lg-sprout:after{left:0;bottom:1px;height:10px;width:10px;border-radius:0 100%;background:#b5d9b9}
.lg-person{display:flex;align-items:center;gap:11px;margin:12px 0 3px;padding:10px 11px;background:#e8f0e9;border-radius:14px;color:#133e34;overflow-wrap:anywhere;font:650 15px/1.4 system-ui}
.lg-person small{display:block;color:#536e61;font:13px/1.45 system-ui}
.lg-person span{flex:none;display:grid;place-items:center;width:39px;height:39px;border-radius:50%;background:#fff;color:#185640;font-size:18px}
.lg-section{font:750 11px/1.4 system-ui;letter-spacing:.13em;text-transform:uppercase;color:#567265;margin:15px 10px 5px}

/* Navigation items */
[data-testid="stSidebar"] .st-key-lgMenu .stButton button{
 justify-content:flex-start!important;background:transparent!important;color:#234b40!important;
 border:1px solid transparent!important;border-radius:14px!important;min-height:46px!important;
 padding:6px 8px!important;box-shadow:none!important;text-align:left;transform:none!important;
 transition:background .15s}
[data-testid="stSidebar"] .st-key-lgMenu .stButton button > div{justify-content:flex-start!important;width:100%;gap:11px}
[data-testid="stSidebar"] .st-key-lgMenu .stButton button p{color:inherit!important;font:550 14px/1.4 system-ui!important;text-align:left}

/* Keep long labels from squeezing the circular icon */
[data-testid="stSidebar"] .st-key-lgMenu .stButton button [data-testid="stIconMaterial"]{
 display:inline-grid!important;place-items:center;box-sizing:border-box!important;
 flex:0 0 32px!important;width:32px!important;height:32px!important;
 min-width:32px!important;max-width:32px!important;min-height:32px!important;max-height:32px!important;
 padding:0!important;aspect-ratio:1;border-radius:50%!important;line-height:1!important;
 background:#e4eee6;color:#185c4a;font-size:19px}

[data-testid="stSidebar"] .st-key-lgMenu .stButton button:hover{background:#e6efe8!important}
[data-testid="stSidebar"] .st-key-lgMenu .stButton button:hover [data-testid="stIconMaterial"]{background:#fff}
[data-testid="stSidebar"] .st-key-lgMenu .stButton button:focus-visible{outline:2px solid #ba852f!important;outline-offset:1px}

/* Current page: white card, bold label, filled circle */
[data-testid="stSidebar"] .st-key-lgMenu [class*="st-key-nav_"] button:disabled{
 background:#fff!important;color:#103f34!important;opacity:1!important;cursor:default!important;
 border-color:#d3e3d8!important;box-shadow:0 4px 14px #103f3414!important}
[data-testid="stSidebar"] .st-key-lgMenu [class*="st-key-nav_"] button:disabled p{font-weight:750!important}
[data-testid="stSidebar"] .st-key-lgMenu [class*="st-key-nav_"] button:disabled [data-testid="stIconMaterial"]{
 background:#185c4a;color:#fff}

/* Sign out */
[data-testid="stSidebar"] .st-key-lgMenu .st-key-logout_application button{color:#93483b!important}
[data-testid="stSidebar"] .st-key-lgMenu .st-key-logout_application [data-testid="stIconMaterial"]{background:#f7e8e4;color:#93483b}
.lg-location{color:#577568;text-align:center;font:12px system-ui;padding:14px 0;margin-top:10px;border-top:1px solid #d9e5db}

[data-testid="stSidebar"] .st-key-lgMenu button span:has(> [data-testid="stIconMaterial"]){flex:0 0 32px!important;width:32px!important;height:32px!important;display:grid!important;place-items:center}
[data-testid="stSidebar"] .st-key-lgMenu button span[data-has-shortcut]{gap:10px!important;min-width:0!important}
.st-key-lgMenu .lg-person span{box-sizing:border-box;flex:0 0 39px;aspect-ratio:1;padding:0}
.st-key-lgMenu .lg-person>div{min-width:0}
.st-key-lgMenu .stButton button [data-testid="stMarkdownContainer"]{min-width:0;white-space:normal}
.st-key-lgMenu .stButton button p{overflow-wrap:anywhere;white-space:normal}
@media (max-width:768px), (max-width:960px) and (pointer:coarse) and (orientation:landscape){
 section[data-testid="stSidebar"]:not([data-collapsed="true"]):not([aria-expanded="false"]):has(.lg-brand){
   width:75vw!important;min-width:75vw!important;max-width:75vw!important;
   flex:0 0 75vw!important;box-sizing:border-box!important;
   box-shadow:8px 0 28px #143c311a}
 section[data-testid="stSidebar"]:not([data-collapsed="true"]):not([aria-expanded="false"]):has(.lg-brand) [data-testid="stSidebarContent"]{
   width:100%!important;max-width:100%!important;min-width:0!important;box-sizing:border-box;padding-inline:0!important}
 [data-testid="stSidebar"]:has(.lg-brand) [data-testid="stSidebarUserContent"]{
   padding:0 12px calc(12px + env(safe-area-inset-bottom,0px))!important}
 .lg-brand{padding:14px}
 .lg-person{margin-top:9px;padding:9px 10px}
 .lg-section{margin-top:12px}
 [data-testid="stSidebar"] .st-key-lgMenu .stButton button > div{gap:8px}
}
</style>"""

ICONS = dict(dashboard="space_dashboard", schedule="calendar_month", roster="assignment",
             attendance="how_to_reg", worship="music_note", reflections="menu_book",
             requests="person_add", households="diversity_3")


def navigate(page):
    st.session_state.current_page = page


def nav(label, page):
    active = st.session_state.get("current_page", "dashboard") == page
    st.button(label, key=f"nav_{page}", width="stretch", icon=f":material/{ICONS[page]}:",
              type="primary" if active else "secondary", disabled=active,
              on_click=navigate, args=(page,))


def section(label):
    st.html(f'<div class="lg-section">{escape(label)}</div>')


def render(user):
    first = str(user["first_name"]).strip()
    role = "Administrator" if user["role"] == "Admin" else str(user["role"])
    with st.sidebar, st.container(key="lgMenu"):
        st.html(STYLE + f"""
        <div class="lg-brand"><i class="lg-sprout" aria-hidden="true"></i>
        <strong>Our Life Group</strong><small>Growing together in faith</small></div>
        <div class="lg-person"><span aria-hidden="true">{escape(first[:1].upper())}</span>
        <div>{escape(first)}<small>{escape(role)}</small></div></div>""")
        st.session_state["_lg_nav_run"] = st.session_state.get("_lg_nav_run", 0) + 1
        _guard(key="lgNavigationGuard", height=1,
               data={"run": st.session_state["_lg_nav_run"], "done": False})
        section("Main menu")
        nav("Dashboard", "dashboard")
        if has_permission(user, "view_roster"):
            nav("Meeting Schedule", "schedule")
            nav("Roster", "roster")
        if has_permission(user, "view_attendance"):
            nav("Attendance", "attendance")
        if has_permission(user, "view_worship"):
            nav("Weekly worship", "worship")
        if has_permission(user, "view_reflections"):
            nav("Questions & reflections", "reflections")
        if has_permission(user, "manage_households"):
            section("Administration")
            nav("Households & Members", "households")
        if has_permission(user, "manage_members"):
            nav("Membership requests", "requests")
        if user.get("role") == "Admin":
            if st.button("Invitation code", icon=":material/key:", key="manage_invites", width="stretch"):
                from modules.invitations import manage
                manage()
        section("Account")
        st.button("Refresh", icon=":material/refresh:", key="refresh_application",
                  width="stretch", on_click=clear)
        sign_out_button("logout_application", sidebar=True)
        st.html('<div class="lg-location">Brisbane, Australia</div>')
    return st.session_state.get("current_page", "dashboard")