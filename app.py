import streamlit as st

# Accept only the membership review destination. Permissions are checked below.
review_link = st.query_params.get("page") == "requests"
pending = st.context.cookies.get("lg_review_pending") == "1"

if st.user.is_logged_in:
    if review_link or (pending and "current_page" not in st.session_state):
        st.session_state.current_page = "requests"

route = st.session_state.get("current_page", "dashboard")
if route == "members":
    route = st.session_state.current_page = "households"
titles = {"my_household":"My household", "settings":"Settings", "requests":"Membership requests", "reflections":"Questions & reflections", "worship":"Weekly worship", "dashboard": "Dashboard", "households": "Households & Members", "schedule": "Meeting Schedule", "roster": "Roster", "attendance": "Attendance"}
title = titles.get(route, "Dashboard") if st.user.is_logged_in else "Sign in"
st.set_page_config(page_title=f"{title} | Our Life Group", page_icon="🌿",
                   layout="wide", initial_sidebar_state="auto")

# Google sign-in creates a new session. Remember only the destination for 10 minutes.
if st.user.is_logged_in:
    if review_link:
        del st.query_params["page"]
    if pending and not st.session_state.get("_review_cookie_cleared"):
        st.html(
            '<script>document.cookie="lg_review_pending=; Path=/; Max-Age=0; SameSite=Lax";</script>',
            unsafe_allow_javascript=True,
        )
        st.session_state["_review_cookie_cleared"] = True
elif review_link:
    st.html(
        '<script>document.cookie="lg_review_pending=1; Path=/; Max-Age=600; SameSite=Lax";</script>',
        unsafe_allow_javascript=True,
    )

from modules import page_cache, settings as features
from views import settings as settings_page
from modules.database import navigation_read
from modules.theme import load_theme
from modules.authentication import authenticate_user, has_permission
from views import login, sidebar, dashboard, family_hub, meeting_schedule, roster, attendance, worship, reflections, membership_review

load_theme()
if not st.user.is_logged_in:
    st.session_state.pop("_my_home_form", None)
    st.session_state.pop("_nav_profile", None)
    page_cache.clear()
    st.session_state.pop("_lg_last_rendered", None)
    login.render()
    st.stop()

from views import my_household

pages = {"my_household":my_household, "settings":settings_page, "requests":membership_review, "reflections":reflections, "worship":worship, "dashboard": dashboard, "households": family_hub, "schedule": meeting_schedule, "roster": roster, "attendance": attendance}
permissions = {"my_household":"view_dashboard", "requests":"manage_members", "reflections":"view_reflections", "worship":"view_worship",
               "dashboard":"view_dashboard", "attendance":"view_attendance",
               "schedule":"view_roster", "roster":"view_roster", "households":"manage_households"}
if route not in pages:
    route = st.session_state.current_page = "dashboard"
page = pages[route]
slot = st.empty()


def layout(warm, flags=None):
    if route == "dashboard":
        return page.skeleton(slot, loading=not warm, flags=flags)
    if route == "worship":
        return page.skeleton(slot, loading=not warm)
    if not warm or route == "households":
        return page.skeleton(slot)
    return None


# The prior profile is a loading hint only. Never display a snapshot or
# enable admin actions until Google and the current membership are checked.
prior = st.session_state.get("_nav_profile")
same_login = (prior and st.user.get("email_verified") is True and
              prior["email"] == str(st.user.get("email","")).strip().lower())
cold = bool(route != "settings" and same_login and has_permission(prior, permissions[route])
            and not page_cache.hit(route, prior))
# Paint only static placeholders before the live membership and settings reads.
switching = (st.session_state.get("_lg_menu_target") == route
             or st.session_state.get("_lg_last_rendered") != route)
fields = None
early_layout = False
returning_from_editor = st.session_state.pop("_ww_cancelled", False) and route == "worship"
if same_login and (switching or cold or returning_from_editor):
    if route == "settings" and prior.get("role") == "Admin":
        fields = settings_page.skeleton(slot)
        early_layout = True
    elif route != "settings" and has_permission(prior, permissions[route]):
        if route == "dashboard":
            # Reserve the meeting card only. Build keyed sections once flags arrive.
            slot.html(dashboard.STYLE + '<div class="sc-head"><small>MAIN MENU / DASHBOARD</small></div>'
                      + dashboard.overview(flags={}))
        else:
            fields = layout(False)
            early_layout = True

# Highlight the destination during the live check.
st.sidebar.html(f"""<style>
    .st-key-nav_{route} button {{box-shadow:inset 4px 0 #4ba78c}}
    </style>""")

with navigation_read(route if cold and route != "dashboard" else None) as batch:
    try:
        user = authenticate_user()
    except BaseException:
        slot.empty()
        st.session_state.pop("_nav_profile", None)
        page_cache.clear()
        raise
    if not user:
        st.stop()
    st.session_state["_nav_profile"] = dict(user)
    allowed = (user.get("role") == "Admin" if route == "settings"
               else has_permission(user, permissions[route]))
    if not allowed:
        slot.empty()
        if route == "dashboard":
            st.error("Your account does not have dashboard access.")
            st.stop()
        st.session_state.current_page = "dashboard"
        st.rerun()

    if route == "settings" and not early_layout:
        fields = settings_page.skeleton(slot)
    try:
        raw = features.load()
    except Exception:
        if user.get("role") != "Admin":
            slot.error("Could not load group settings. Please retry.")
            st.button("Retry", key="retry_group_settings")
            st.stop()
        raw = None
        st.warning("Settings unavailable. Dashboard extras are hidden until settings reload.")
    flags = features.for_user(raw or {}, user)

    if not features.route_enabled(flags, route):
        slot.empty()
        batch.clear()
        st.session_state.current_page = "dashboard"
        st.rerun()

    if route != "settings":
        warm = page_cache.hit(route, user)
        if warm:
            batch.clear()
        if not early_layout:
            fields = layout(warm, flags)
    sidebar.render(user, flags)
    try:
        if route == "settings":
            settings_page.render(user, slot, fields, flags=raw)
        elif route == "dashboard":
            dashboard.render(user, slot, fields, flags=flags)
        elif route in ("my_household", "worship", "reflections", "households", "requests"):
            page.render(user, slot, fields)
        else:
            page.render(user, slot)
        st.session_state["_lg_last_rendered"] = route
    finally:
        sidebar.navigation_complete()
