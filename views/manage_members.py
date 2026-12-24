"""Member management. All four tabs share a fixed-height viewport."""
from html import escape
import streamlit as st
from modules.authentication import require_permission
from modules.database import get_database
from modules.members import read, save, ROLES

HEIGHT = 620
CSS = """
<style>
.mb-top small {color:#517667;font-weight:650;letter-spacing:.08em}
.mb-top h1 {font-size:clamp(26px,4vw,35px);padding:6px 0;line-height:1.25}
.mb-top p {color:#61776c;font-size:15px;margin:0 0 20px}
.mb-stats {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}
.mb-stat {border:1px solid #dae6df;background:white;border-radius:16px;height:104px;
 padding:15px 18px;color:#536d61;font-size:14px;box-sizing:border-box}
.mb-stat b {display:block;font-size:30px;line-height:46px;color:#185c4a}
.mb-stat:first-child {background:#185c4a;color:#daeee5}
.mb-stat:first-child b {color:white}
.mb-shine {background:linear-gradient(105deg,#e3ece6 25%,#f7faf8 44%,#e3ece6 62%);
 background-size:220% 100%;animation:mb-load 1.5s linear infinite;border-radius:7px}
.mb-shell {margin-top:16px;box-sizing:border-box;border:1px solid #dae6df;
 padding:22px;background:white;border-radius:16px;overflow:hidden}
.st-key-mb_panel {background:white;scrollbar-gutter:stable}
.st-key-mb_panel button:hover {transform:none}
.st-key-mb_panel button:disabled {opacity:1}
.st-key-mb_panel button:disabled:before {
 content:"";width:15px;height:15px;border:2px solid currentColor;border-right-color:transparent;
 border-radius:50%;margin-right:8px;animation:mb-spin .75s linear infinite}
.mb-row {display:flex;align-items:center;gap:12px;min-height:68px;padding:9px 2px;
 border-bottom:1px solid #e5ece6;color:#193e34}
.mb-avatar {flex:none;width:38px;height:38px;border-radius:50%;background:#eaf3ed;
 display:grid;place-items:center;color:#185c4a;font-weight:700}
.mb-id {flex:1;min-width:0;overflow-wrap:anywhere}
.mb-id small {display:block;color:#60776b}
.mb-chip {background:#ecf3ee;color:#255942;border-radius:20px;font-size:13px;
 padding:4px 10px;font-weight:600}
.mb-Admin {background:#185c4a;color:white}
.mb-Editor {background:#fff1d7;color:#79561e}
.mb-Child {background:#eff0fb;color:#535387}
.mb-count {color:#597366;font-size:13px}
@keyframes mb-load {to {background-position:-220% 0}}
@keyframes mb-spin {to {transform:rotate(360deg)}}
@media(max-width:650px) {
 .mb-stats{gap:5px}.mb-stat{padding:13px 5px;font-size:11px;height:84px;text-align:center}
 .mb-stat b{font-size:24px}.mb-row{gap:6px}.mb-chip{font-size:11px;padding:4px 7px}
 .mb-avatar{display:none}.st-key-mb_panel button[data-baseweb="tab"]{padding:6px}
}
@media(prefers-reduced-motion:reduce){
 .mb-shine,.st-key-mb_panel button:disabled:before{animation:none!important}
}
</style>"""


def heading(people=None):
    active = [p for p in (people or {}).values() if p["is_active"]]
    counts = [len(active)] + [sum(p["role"] == role for p in active)
                               for role in ("Child", "Admin", "Editor")]
    cards = ""
    for label, count in zip(("Active", "Children", "Admins", "Editors"), counts):
        value = (f"<b>{count}</b>" if people is not None else
                 '<div class="mb-shine" style="height:26px;width:44%;margin:9px auto 0 0"></div>')
        cards += f'<div class="mb-stat">{label}{value}</div>'
    return CSS + f"""<header class="mb-top"><small>ADMINISTRATION / MEMBERS</small>
    <h1>Members</h1><p>Manage sign-in access, household assignments and family RSVPs.</p>
    </header><div class="mb-stats">{cards}</div>"""


def skeleton(slot):
    rows = """<div class="mb-row"><div class="mb-avatar mb-shine"></div>
    <div class="mb-id"><div class="mb-shine" style="width:32%;height:15px"></div>
    <div class="mb-shine" style="width:55%;height:12px;margin-top:8px"></div></div>
    <div class="mb-shine" style="height:22px;width:70px"></div></div>""" * 6
    slot.html(heading() + f"""<div class="mb-shell" role="status" aria-label="Loading members"
    style="height:{HEIGHT}px"><div class="mb-shine" style="width:72%;height:24px"></div>
    <div class="mb-shine" style="height:42px;margin:40px 0 26px"></div>{rows}</div>""")


def directory(people, homes):
    a,b,c = st.columns([2,1,1])
    q = a.text_input("Search", placeholder="First name, household or email").strip().casefold()
    role = b.selectbox("Role", ["All roles", *ROLES])
    status = c.selectbox("Status", ["Active", "Inactive", "All"])
    rows = []
    for p in sorted(people.values(), key=lambda x: x["first_name"].casefold()):
        home = homes.get(p["household_id"], {}).get("display_name", "Unassigned")
        if q not in " ".join([p["first_name"],home,p["email"]]).casefold():
            continue
        if role != "All roles" and role != p["role"]:
            continue
        if status != "All" and (status == "Active") != p["is_active"]:
            continue
        name = escape(p["first_name"])
        kind = escape(p["role"])
        details = [escape(home)]
        if not p["is_active"]:
            details.append("Inactive")
        elif p["can_confirm_family"]:
            details.append("Family RSVP")
        if homes.get(p["household_id"], {}).get("primary_user_id") == p["user_id"]:
            details.append("Primary contact")
        rows.append(f"""<div class="mb-row"><div class="mb-avatar">{escape(p['first_name'][:1].upper())}</div>
            <div class="mb-id"><strong>{name}</strong><small>{' · '.join(details)}</small></div>
            <span class="mb-chip mb-{kind}">{kind}</span></div>""")
    st.html(f'<div class="mb-count">{len(rows)} of {len(people)} people</div>' +
            ("".join(rows) or "<p>No matches. Try clearing a filter.</p>"))


def submit(key, label, busy):
    slot = st.empty()
    with slot:
        clicked = st.form_submit_button(label, type="primary", width="stretch", key="msave_"+key)
    if clicked:
        with slot:
            st.form_submit_button(busy, disabled=True, type="primary", width="stretch",
                                  key="mbusy_"+key)
    return clicked


def identify(p, homes):
    home = homes.get(p["household_id"], {}).get("display_name", "Unassigned")
    return " · ".join([p["first_name"], home, p["email"] or p["user_id"][-6:]])


def member_form(actor, people, homes, edit):
    choices = {k:h["display_name"] for k,h in homes.items() if h["is_active"]}
    if not choices:
        st.info("Create an active household first.")
        return
    uid, p = None, {}
    token = "new_" + str(st.session_state.get("mb_version", 0))
    if edit:
        uid = st.selectbox("Choose a member", sorted(people,key=lambda k:people[k]["first_name"]),
                           index=None, format_func=lambda k:identify(people[k], homes),
                           key="mb_edit_person", placeholder="Search for a member")
        if not uid:
            st.caption("Select a person to change their details or deactivate access.")
            return
        p = people[uid]
        token = uid + p["updated_at"]
    own = uid == actor["user_id"]
    previous = p.get("role", "Member")
    role = st.selectbox("Access level", ROLES, index=ROLES.index(previous), disabled=own,
                        key="mb_role_"+token)
    st.caption({
        "Child":"No login or email. A household adult can confirm attendance.",
        "Admin":"Full access, including membership and permissions.",
        "Editor":"Can edit the roster, worship songs and reflections.",
        "Member":"Can view group activities and respond to attendance."
    }[role])
    child = role == "Child"
    key = token + role
    with st.form("mb_form_"+key, border=False):
        a,b = st.columns(2)
        name = a.text_input("First name", p.get("first_name",""), max_chars=50, key="name_"+key)
        old_home = p.get("household_id")
        hid = b.selectbox("Household", list(choices), format_func=choices.get,
                          index=list(choices).index(old_home) if old_home in choices else None,
                          key="home_"+key)
        email, family = "", False
        if not child:
            email = st.text_input("Google account email", p.get("email",""), disabled=own,
                                  key="email_"+key)
            family = st.checkbox("Allow household RSVPs", p.get("can_confirm_family", False),
                                 key="family_"+key)
        enabled = (st.checkbox("Active account", p["is_active"], disabled=own,
                               key="active_"+key) if edit else True)
        confirm = True
        if (edit and role != previous) or (not edit and role == "Admin"):
            note = " and clear the login email" if child else ""
            confirm = st.checkbox(f"Confirm {role} access{note}", key="confirm_"+key)
        if submit(key, "Save changes" if edit else "Add member", "Saving…" if edit else "Adding…"):
            if not confirm or not hid:
                return "Select a household and confirm any role change."
            return dict(operation="member",user_id=uid,first_name=name,email=email,role=role,
                        household_id=hid,is_active=enabled,can_confirm_family=family)


def contacts(people, homes):
    choices = {k:h for k,h in homes.items() if h["is_active"]}
    if not choices:
        st.info("Create a household first.")
        return
    hid = st.selectbox("Select household", list(choices), index=None, key="mb_contact_home",
                       format_func=lambda k:choices[k]["display_name"])
    if not hid:
        st.caption("Choose an adult as the main contact. Family RSVP permission is separate.")
        return
    ids = [k for k,p in people.items() if p["household_id"] == hid and p["is_active"]
           and p["role"] in ROLES[:3]]
    if not ids:
        st.info("Add an active adult to this household first.")
        return
    home = choices[hid]
    current = home["primary_user_id"]
    token = hid + home["updated_at"]
    with st.form("contact_"+token, border=False):
        selected = st.selectbox("Primary contact", ids, key="contact_pick_"+token,
                    index=ids.index(current) if current in ids else None,
                    format_func=lambda k:identify(people[k], homes))
        if submit(token, "Save primary contact", "Saving…"):
            if not selected:
                return "Select an adult first."
            return dict(operation="contact",user_id=selected,household_id=hid)


@st.fragment
def panel(actor, snapshot):
    people, homes = snapshot
    st.html(heading(people))
    with st.container(key="mb_panel", height=HEIGHT, border=True):
        directory_tab, add, edit, primary = st.tabs(
            ["Directory", "Add member", "Edit member", "Primary contacts"], key="mb_tabs")
        with directory_tab:
            directory(people,homes)
        with add:
            new = member_form(actor,people,homes,False)
        with edit:
            change = member_form(actor,people,homes,True)
        with primary:
            contact = contacts(people,homes)
    job = new or change or contact
    if not job:
        return
    try:
        if isinstance(job,str):
            raise ValueError(job)
        save(actor,snapshot,job)
    except PermissionError:
        st.rerun()
    except ValueError as exc:
        st.toast(str(exc), icon="⚠️")
    except Exception:
        st.toast("Save unconfirmed. Refresh and check before trying again.",icon="⚠️")
    else:
        if new:
            st.session_state.mb_version = st.session_state.get("mb_version",0)+1
        try:
            fresh = read(get_database(),actor)
            for current,updated in zip(snapshot,fresh):
                current.clear()
                current.update(updated)
            st.toast("Member added." if new else "Changes saved.",icon="✅")
        except PermissionError:
            st.rerun()
        except Exception:
            st.toast("Saved. Select Refresh to reload the directory.",icon="⚠️")
    st.rerun(scope="fragment")


def render(user, slot):
    require_permission(user,"manage_members")
    try:
        snapshot = read(get_database(),user)
    except PermissionError:
        slot.error("Administrator access required.")
        return
    except Exception:
        slot.error("Unable to load Members. Check the sheet headers and select Refresh.")
        return
    with slot.container():
        panel(user,snapshot)