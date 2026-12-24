"""Google sign-in and private membership requests."""
from html import escape
from datetime import datetime
from zoneinfo import ZoneInfo
from modules.database import get_user_by_email
import streamlit as st
from modules.authentication import login, sign_out_button
from modules import membership_requests as requests

STYLE = """
<style>
[data-testid="stMainBlockContainer"]:has(.join-brand){max-width:520px!important;margin:0 auto!important;
padding:calc(3.5rem + env(safe-area-inset-top,0px)) 12px calc(2rem + env(safe-area-inset-bottom,0px))!important}
:is(.st-key-lgAccess,.st-key-lgRequest){background:white;border:1px solid #dce7df;border-radius:24px;
padding:clamp(12px,4vw,24px);box-shadow:0 12px 42px #173e3412}
.join-brand{background:radial-gradient(circle at 100% 0,#ffda8c38 0 55px,#ffda8c14 56px 85px,transparent 86px),
linear-gradient(135deg,#103d33,#266b52);border-radius:18px;padding:22px 20px;text-align:center}
.join-brand small{font:700 10px system-ui;letter-spacing:.18em;color:#ffdf9f}
.join-brand h1{font:720 clamp(25px,7vw,32px)/1.2 system-ui!important;color:white!important;
letter-spacing:-.035em;padding:6px 0 0!important}
.join-verse{border-top:1px solid #ffffff33;margin-top:14px;padding-top:14px;color:#f2f8f4;
font:italic clamp(15px,4.2vw,17px)/1.65 Georgia,serif}
.join-verse span{display:block;font:600 12px/1.6 system-ui;color:#e8d4a7;margin-top:6px}
.join-title{font:700 20px/1.4 system-ui;color:#163f34;margin:5px 0;text-align:center}
.join-info{font:15px/1.55 system-ui;color:#506c60;overflow-wrap:anywhere;text-align:center}
.join-new{border-top:1px solid #dde9df;padding-top:16px;margin-top:6px}
.join-steps{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:14px}
.join-steps div{background:#f3f7f2;border-radius:12px;padding:10px 6px;text-align:center;
font:600 12px/1.4 system-ui;color:#275644}
.join-steps b{display:grid;place-items:center;width:26px;height:26px;margin:0 auto 6px;border-radius:50%;
background:#185c4a;color:white}
.join-email{border-radius:12px;background:#edf5ee;color:#275644;padding:10px 12px;text-align:center;
font:13px/1.6 system-ui;overflow-wrap:anywhere}
.join-email strong{display:block;font-size:15px}
:is(.st-key-lgAccess,.st-key-lgRequest) button{min-height:48px!important;border-radius:12px!important}
:is(.st-key-lgAccess,.st-key-lgRequest) button[kind^="primary"]{background:#185c4a!important;border-color:#185c4a!important;color:white!important}
:is(.st-key-lgAccess,.st-key-lgRequest) input{font-size:16px!important}
.st-key-lgRequest{padding:clamp(16px,5vw,28px)!important}
.st-key-lgRequest div[data-testid="stForm"]{padding:20px 18px!important;border:1px solid #dce8df!important;
border-radius:18px;background:#fbfcfa;box-shadow:none;box-sizing:border-box}
.st-key-joinBusy button:before{content:"";width:14px;height:14px;border:2px solid currentColor;
border-right-color:transparent;border-radius:50%;animation:joinTurn .8s linear infinite}
@keyframes joinTurn{to{transform:rotate(360deg)}}

.join-status{border:1px solid #dce8df;border-radius:15px;background:#f6faf6;padding:18px;color:#16483a;text-align:center}
.join-pill{display:inline-block;font:700 11px system-ui;letter-spacing:.08em;background:#f9eac8;color:#755015;border-radius:20px;padding:5px 11px}
.join-status strong{display:block;color:#173f33;font:700 20px/1.35 system-ui;margin:10px 0 5px}
.join-line{height:13px;margin:14px auto 0;border-radius:7px;background:linear-gradient(100deg,#dceae0 20%,#f0f6ed 45%,#dceae0 70%);background-size:210% 100%;animation:joinLoad 1.3s linear infinite}
@keyframes joinLoad{to{background-position:-210% 0}}
.join-check{display:flex;justify-content:center;align-items:center;gap:9px;border-radius:12px;min-height:48px;
background:#185c4a;color:white;font:600 15px system-ui}
.join-check:before,.join-wait:before{content:"";display:inline-block;width:15px;height:15px;border:2px solid currentColor;border-right-color:transparent;border-radius:50%;animation:joinTurn .75s linear infinite}
.join-wait{display:flex;justify-content:center;gap:10px;align-items:center;font:650 16px system-ui}
.join-time{min-height:24px;color:#496559;text-align:center;font:13px/1.6 system-ui}
.join-fail{color:#98432c}
@media(prefers-reduced-motion:reduce){.join-line,.join-check:before,.join-wait:before,.st-key-joinBusy button:before{animation:none}}
</style>
<div class="join-brand"><small>BRISBANE · AUSTRALIA</small><h1>Our Life Group</h1>
<div class="join-verse">“For where two or three are gathered together in my name,
there I am in the middle of them.”<span>Matthew 18:20 · World English Bible</span></div></div>
"""


def _heading(title, detail):
    st.html(f'<div class="join-title">{escape(title)}</div>'
            f'<div class="join-info">{escape(detail)}</div>')


@st.fragment
def _request_button():
    slot = st.empty()
    if slot.button("Request membership", key="joinStart",
                   icon=":material/person_add:", width="stretch"):
        slot.html('<div class="join-check" role="status" aria-live="polite">'
                  'Opening Google sign-in…</div>')
        try:
            login()
        except Exception:
            st.toast("Couldn’t open Google sign-in. Please try again.", icon="⚠️")
            st.rerun(scope="fragment")


@st.fragment
def _signin_button():
    slot = st.empty()
    if slot.button("Sign in with Google", type="primary", width="stretch",
                   icon=":material/login:", key="joinSignIn"):
        slot.html('<div class="join-check" role="status" aria-live="polite">'
                  'Opening Google sign-in…</div>')
        try:
            login()
        except Exception:
            st.toast("Couldn’t open Google sign-in. Please try again.", icon="⚠️")
            st.rerun(scope="fragment")


def render():
    with st.container(key="lgAccess"):
        st.html(STYLE)
        _heading("Welcome back", "Use the Google account linked to your membership.")
        _signin_button()
        st.html('<div class="join-new"><div class="join-title">New to the group?</div>'
                '<div class="join-info">You’re welcome here. Joining takes three steps.</div>'
                '<div class="join-steps"><div><b>1</b>Verify with Google</div>'
                '<div><b>2</b>Enter your WhatsApp invite code</div>'
                '<div><b>3</b>An admin approves you</div></div></div>')
        _request_button()


def _identity(email):
    return f'<div class="join-email">Verified Google account<strong>{escape(email)}</strong></div>'


def checking(email):
    """Display before either Sheets read, only on first access."""
    area = st.empty()
    with area.container(key="lgAccess"):
        st.html(STYLE)
        st.html(_identity(email))
        st.html("""<div class="join-status" role="status" aria-busy="true">
        <div class="join-wait">Checking your membership…</div>
        <div class="join-line" style="width:92%"></div>
        <div class="join-line" style="width:63%"></div></div>""")
    return area


def _time():
    return datetime.now(ZoneInfo("Australia/Brisbane")).strftime("%I:%M:%S %p").lstrip("0")


def _application(state):
    with st.form("joinApplication", border=False, enter_to_submit=False):
        first = st.text_input("First name", max_chars=60, placeholder="Rachel")
        household = st.text_input("Household name", max_chars=120,
                                  placeholder="Rachel & Prabin, or just Rachel",
                                  help="Use first names only. Couples can enter the same household name.")
        code = st.text_input("Invitation code", type="password", max_chars=40,
                             placeholder="Code from your group admin")
        action = st.empty()
        if action.form_submit_button("Submit request", type="primary", width="stretch"):
            action.html('<div class="join-check" role="status">Submitting…</div>')
            try:
                requests.submit_request(first, household, code)
            except (ValueError, PermissionError) as exc:
                st.toast(str(exc), icon="⚠️")
            except Exception:
                st.toast("Submission unconfirmed. Check your status before retrying.", icon="⚠️")
            else:
                state.update(status="Pending", checked=_time(), error="")
            st.rerun(scope="fragment")


@st.fragment
def _request_panel(email, state):
    status = state["status"]
    content = st.empty()
    if status in ("Pending", "Approved"):
        if status == "Pending":
            title = "Request received"
            detail = "An administrator will review your request. Check back here for a decision."
        else:
            title = "Request approved"
            detail = "Check your access again. If you still see this message, contact your administrator."
        content.html(f'<div class="join-status"><span class="join-pill">{status.upper()}</span>'
                     f'<strong>{title}</strong><div class="join-info">{detail}</div></div>')
    elif status == "Unavailable":
        content.warning("We couldn’t load your membership status. Please try again.")
    else:
        with content.container():
            if status == "Rejected":
                st.warning("Your previous request was declined. Contact an admin for a new code before reapplying.")
            _heading("Request membership", "Use first names only. Each adult applies separately.")
            _application(state)

    button = st.empty()
    feedback = st.empty()
    if button.button("Check status", icon=":material/refresh:", key="checkMembership",
                     type="primary" if status else "secondary", width="stretch"):
        button.html('<div class="join-check" role="status" aria-busy="true">Checking status…</div>')
        feedback.html('<div class="join-time">Looking for updates</div>')
        try:
            if (not st.user.is_logged_in or st.user.get("email_verified") is not True
                    or str(st.user.get("email", "")).strip().lower() != email):
                st.rerun()
            # Access always goes through the regular active-account and permission checks.
            if get_user_by_email(email) is not None:
                st.rerun()
            record = requests.my_request()
            state.update(status=record["status"] if record else None, checked=_time(), error="")
        except Exception:
            state["error"] = "Couldn’t refresh. Please try again."
        st.rerun(scope="fragment")
    if state["error"]:
        feedback.html(f'<div class="join-time join-fail" role="alert">{state["error"]}</div>')
    else:
        label = {"Pending":"Still awaiting approval", "Rejected":"Request declined",
                 "Approved":"Approved", None:"No pending request"}.get(status, "")
        feedback.html(f'<div class="join-time" role="status">{label} · {state["checked"]} Brisbane</div>')


def render_request(email, loading=None):
    st.set_page_config(page_title="Membership | Our Life Group")
    if loading is None:
        loading = checking(email)
    try:
        record = requests.my_request()
        status = record["status"] if record else None
    except Exception:
        status = "Unavailable"
    loading.empty()
    with st.container(key="lgRequest"):
        st.html(STYLE)
        st.html(_identity(email))
        _request_panel(email, dict(status=status, checked=_time(), error=""))
        sign_out_button("joinSignOut")