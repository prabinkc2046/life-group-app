import streamlit as st

route = st.session_state.get("current_page", "dashboard")
if route == "members":
    route = st.session_state.current_page = "households"
titles = {"requests":"Membership requests", "reflections":"Questions & reflections", "worship":"Weekly worship", "dashboard": "Dashboard", "households": "Households & Members", "schedule": "Meeting Schedule", "roster": "Roster", "attendance": "Attendance"}
title = titles.get(route, "Dashboard") if st.user.is_logged_in else "Sign in"
st.set_page_config(page_title=f"{title} | Our Life Group", page_icon="🌿",
                   layout="wide", initial_sidebar_state="auto")

from modules import page_cache
from modules.database import navigation_read
from modules.theme import load_theme
from modules.authentication import authenticate_user, has_permission
from views import login, sidebar, dashboard, family_hub, meeting_schedule, roster, attendance, worship, reflections, membership_review

load_theme()
if not st.user.is_logged_in:
    st.session_state.pop("_nav_profile", None)
    page_cache.clear()
    login.render()
    st.stop()

pages = {"requests":membership_review, "reflections":reflections, "worship":worship, "dashboard": dashboard, "households": family_hub, "schedule": meeting_schedule, "roster": roster, "attendance": attendance}
permissions = {"requests":"manage_members", "reflections":"view_reflections", "worship":"view_worship",
               "dashboard":"view_dashboard", "attendance":"view_attendance",
               "schedule":"view_roster", "roster":"view_roster", "households":"manage_households"}
if route not in pages:
    route = st.session_state.current_page = "dashboard"
page = pages[route]
slot = st.empty()


def layout(warm):
    if route in ("dashboard", "worship"):
        return page.skeleton(slot, loading=not warm)
    if not warm or route == "households":
        return page.skeleton(slot)
    return None


# The prior profile is a loading hint only. Never display a snapshot or
# enable admin actions until Google and the current membership are checked.
prior = st.session_state.get("_nav_profile")
same_login = (prior and st.user.get("email_verified") is True and
              prior["email"] == str(st.user.get("email","")).strip().lower())
cold = bool(same_login and has_permission(prior, permissions[route])
            and not page_cache.hit(route, prior))
fields = layout(False) if cold else None

# Highlight the destination during the live check.
st.sidebar.html(f"""<style>
    .st-key-nav_{route} button {{box-shadow:inset 4px 0 #4ba78c}}
    </style>""")

with navigation_read(route if cold else None) as batch:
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
    if not has_permission(user, permissions[route]):
        st.session_state.current_page = "dashboard"
        st.rerun()
    warm = page_cache.hit(route, user)
    if warm:
        batch.clear()
    if not cold:
        fields = layout(warm)
    sidebar.render(user)
    try:
        if route in ("dashboard", "worship", "reflections", "households", "requests"):
            page.render(user, slot, fields)
        else:
            page.render(user, slot)
    finally:
        sidebar.navigation_complete()