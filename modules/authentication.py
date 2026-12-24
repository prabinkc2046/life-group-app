import streamlit as st
from modules.database import get_user_by_email, is_true

member = set("view_dashboard view_roster view_attendance update_attendance view_worship view_reflections".split())
editor = member | {"manage_meetings","manage_worship","manage_reflections"}
admin = editor | {"manage_members","manage_households","manage_settings","manage_annual_cycles","view_audit_log"}
ROLE_PERMISSIONS = {"Admin":admin,"Editor":editor,"Member":member}


def login():
    st.login()


def logout():
    st.session_state.clear()
    st.logout()


@st.fragment
def sign_out_button(key, sidebar=False):
    """Only rerun this control while ending the session."""
    slot = st.empty()
    if not slot.button("Sign out", key=key, width="stretch",
                       icon=":material/logout:" if sidebar else None):
        return
    style = "lg-exit-side" if sidebar else "lg-exit-page"
    slot.html("""<style>
    .lg-exit{display:flex;align-items:center;justify-content:center;gap:9px;
      box-sizing:border-box;border-radius:12px;font:600 15px system-ui;
      min-height:46px;background:#e9f3ec;color:#185c4a;border:1px solid #d3e5da}
    .lg-exit-side{justify-content:flex-start;padding:8px 11px;font-size:14px;
      min-height:44px;color:#93483b;background:#fff4ef;border-color:#ecd7cc}
    .lg-exit:before{content:"";width:15px;height:15px;border:2px solid currentColor;
      border-right-color:transparent;border-radius:50%;animation:lgExitTurn .75s linear infinite}
    @keyframes lgExitTurn{to{transform:rotate(360deg)}}
    @media(prefers-reduced-motion:reduce){.lg-exit:before{animation:none}}
    </style>""" + f'<div class="lg-exit {style}" role="status" aria-live="polite">Signing out…</div>')
    try:
        logout()
    except Exception:
        slot.empty()
        st.toast("Sign-out failed. Please try again.", icon="⚠️")
        st.rerun(scope="fragment")
    st.stop()


def deny(message):
    st.error(message)
    sign_out_button("deniedSignOut")
    st.stop()


def authenticate_user():
    if not st.user.is_logged_in:
        return None
    email = str(st.user.get("email","")).strip().lower()
    if not email or st.user.get("email_verified") is not True:
        deny("Please sign in with a verified Google account.")
    from views.login import checking, render_request
    prior = st.session_state.get("_nav_profile") or {}
    loading = checking(email) if prior.get("email") != email else None
    try:
        account = get_user_by_email(email)
    except Exception:
        if loading is not None:
            loading.empty()
        st.button("Retry membership check")
        deny("Unable to verify membership. Check your Google Sheets connection.")
    if account is None:
        st.session_state.pop("_nav_profile", None)
        render_request(email, loading)
        st.stop()
    if loading is not None:
        loading.empty()
    if not account or not is_true(account.get("is_active")) or account.get("role") not in ROLE_PERMISSIONS:
        deny("Access denied. Contact your Life Group administrator.")
    return dict(account,email=email,is_active=True,can_confirm_family=is_true(account.get("can_confirm_family")))


def has_permission(user,permission):
    return bool(user) and permission in ROLE_PERMISSIONS.get(user.get("role"),set())


def require_permission(user,permission):
    if not has_permission(user,permission):
        deny("You do not have permission to use this page.")


def is_admin(user):
    return user.get("role")=="Admin"


def can_edit(user):
    return has_permission(user,"manage_meetings")