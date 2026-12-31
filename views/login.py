"""Google sign-in and private membership requests."""
from html import escape
import re
from modules.database import get_user_by_email
from modules.membership_mail import SENDER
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
.st-key-lgRequest input{font-size:16px!important}
.st-key-lgRequest [data-testid="stForm"]{padding:0!important}
.join-address{background:#eef6f1;color:#375f50;border-radius:12px;padding:12px 14px;
font:500 14px/1.5 system-ui;overflow-wrap:anywhere}
@media(min-width:700px){
[data-testid="stMainBlockContainer"]:has(.st-key-lgRequest [data-testid="stForm"]),
[data-testid="stMainBlockContainer"]:has(.st-key-lgAccess){max-width:880px!important}
:is(.st-key-lgRequest,.st-key-lgAccess) [data-testid="stHorizontalBlock"]:has(>[data-testid="stColumn"]){flex-wrap:nowrap!important}
:is(.st-key-lgRequest,.st-key-lgAccess) [data-testid="stColumn"]{flex:1 1 0!important;min-width:0!important}
}
@media(max-width:699px){
:is(.st-key-lgRequest,.st-key-lgAccess) [data-testid="stColumn"]{width:100%!important;flex:1 1 100%!important;min-width:0!important}
:is(.st-key-lgRequest,.st-key-lgAccess) [data-testid="stHorizontalBlock"]{flex-wrap:wrap!important}
}
[data-testid="stMainBlockContainer"]:has(.st-key-lgAccess){
min-height:100svh!important;box-sizing:border-box;display:flex!important;flex-direction:column;
justify-content:center;padding-block:calc(4rem + env(safe-area-inset-top,0px)) calc(4rem + env(safe-area-inset-bottom,0px))!important}
[data-testid="stMainBlockContainer"]:has(.st-key-lgAccess)>div{flex:0 0 auto!important;width:100%}
.st-key-lgAccess .join-info{margin-bottom:14px}
.st-key-lgAccess .join-brand{padding-block:28px}
.join-section{font:700 17px/1.4 system-ui;color:#164a3c}
.join-section span{font:500 13px system-ui;color:#637d74}
.join-hint{font:400 14px/1.5 system-ui;color:#536e65;margin-top:4px}
.join-from{font:500 14px/1.6 system-ui;color:#174d40;overflow-wrap:anywhere;padding:12px 6px 0;margin-top:14px;border-top:1px solid #dbe8e1}
.join-from span{display:block;font-size:12px;color:#61796d}
.st-key-lgRequest [data-baseweb="select"]>div{min-height:44px}
@media(min-width:700px){.st-key-lgAccess .join-info{min-height:48px}}
@media(max-width:699px){.st-key-lgAccess [data-testid="stColumn"]+ [data-testid="stColumn"]{border-top:1px solid #dfebe3;padding-top:16px}}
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
        returning, joining = st.columns(2, gap="medium")
        with returning:
            _heading("Welcome back", "Use the Google account linked to your membership.")
            _signin_button()
        with joining:
            _heading("New to the group?", "Have your WhatsApp invitation code ready.")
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


def _household_name(value):
    return re.sub(r"\s*(?:\band\b|&)\s*", " & ", value.strip(), flags=re.IGNORECASE).strip()


def _application(state):
    with st.form("joinApplication", border=False, enter_to_submit=False):
        left, right = st.columns(2, gap="medium")
        with left:
            st.html('<div class="join-section">Your details</div>')
            first = st.text_input("First name", max_chars=60, placeholder="Type your first name only")
            household = st.text_input("Household name", max_chars=120,
                                      placeholder="Prabin & Rach or just Prabin")
            code = st.text_input("Invitation code", type="password", max_chars=40,
                                 placeholder="Code from your group admin")
        with right:
            st.html('<div class="join-section">Home address <span>Optional</span></div>'
                    '<div class="join-hint">Hosting? Share your address so members can find you on meeting day.</div>')
            street = st.text_input("Street address", placeholder="Unit, street number and name", max_chars=135).strip()
            suburb = st.text_input("Suburb", placeholder="Enter suburb", max_chars=80).strip()
            region = st.selectbox("State or territory", ["QLD","NSW","VIC","ACT","SA","WA","TAS","NT"],
                                  index=None, placeholder="Select state")
            postcode = st.text_input("Postcode (optional)", max_chars=4, placeholder="4 digits").strip()
        action = st.empty()
        if action.form_submit_button("Submit request", type="primary", width="stretch"):
            action.html('<div class="join-check" role="status">Submitting…</div>')
            try:
                address = ""
                if street or suburb or region or postcode:
                    if not (street and suburb and region):
                        raise ValueError("Enter street, suburb and state, or leave all address fields blank.")
                    if postcode and not re.fullmatch(r"[0-9]{4}", postcode):
                        raise ValueError("Enter a four-digit postcode or leave it blank.")
                    address = f"{street}, {suburb}, {region} {postcode}".strip()
                result = requests.submit_request(first, _household_name(household), code, address=address)
                st.session_state["_joinReceipt"] = (result["request_id"], result.get("notified"))
            except (ValueError, PermissionError) as exc:
                st.toast(str(exc), icon="⚠️")
            except Exception:
                st.toast("Submission unconfirmed. Check your status before retrying.", icon="⚠️")
            else:
                state.update(status="Pending", error="", notified=result.get("notified"))
            st.rerun(scope="fragment")


@st.fragment
def _request_panel(email, state):
    status = state["status"]
    content = st.empty()
    if status in ("Pending", "Approved"):
        if status == "Pending":
            title = "Request received"
            message = ("An admin has been notified." if state.get("notified")
                       else "Your request is with the admin team.")
            detail = (f'{message} You can close this page now.<br>'
                      'We’ll email you when your membership is approved.'
                      f'<div class="join-from"><span>Look for an email from</span>{escape(SENDER)}</div>')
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
                     type="secondary", width="stretch"):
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
            state.update(status=record["status"] if record else None, error="")
        except Exception:
            state["error"] = "Couldn’t refresh. Please try again."
        st.rerun(scope="fragment")
    if state["error"]:
        feedback.html(f'<div class="join-time join-fail" role="alert">{state["error"]}</div>')
    elif status != "Pending":
        label = { "Rejected":"Request declined",
                 "Approved":"Approved", None:"No pending request"}.get(status, "")
        feedback.html(f'<div class="join-time" role="status">{label}</div>')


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
        rid, sent = st.session_state.get("_joinReceipt", (None, None))
        notified = bool(status == "Pending" and record and record["request_id"] == rid and sent)
        _request_panel(email, dict(status=status, error="", notified=notified))
        sign_out_button("joinSignOut")