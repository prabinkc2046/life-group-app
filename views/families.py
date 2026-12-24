"""Combined administrator workspace for households and members."""
import streamlit as st
from modules.authentication import require_permission
from modules.database import get_database
from modules.members import read, save, ROLES
from modules.households import create_household, update_household
from views import manage_households as hh, manage_members as mb
from views.manage_members import submit, identify


def skeleton(slot):
    with slot.container():
        st.html(hh.CSS + mb.CSS + """
        <style>
        [class*="st-key-hh_busy_"] button:disabled::before,
        [class*="st-key-mbusy_"] button:disabled::before{
        content:"";height:14px;width:14px;border:2px solid currentColor;border-right-color:transparent;
        border-radius:50%;margin-right:8px;animation:mb-spin .75s linear infinite}
        </style><header class="mb-top"><small>ADMINISTRATION</small>
        <h1>Households &amp; Members</h1>
        <p>Create a household or select one to add adults and children.</p></header>""")
        field = st.empty()
        field.html("""<div class="mb-count">Household</div>
        <div class="mb-shine" style="width:45%;height:38px;margin:12px 0"></div>""")
    return field


def member_form(actor, people, homes, edit, selected_home):
    choices = {k:h["display_name"] for k,h in homes.items() if h["is_active"]}
    if not choices:
        st.info("Create an active household first.")
        return
    uid, p = None, {}
    token = "new_" + selected_home + "_" + str(st.session_state.get("mb_version", 0))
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
        if not edit:
            hid = selected_home
            b.caption("Household")
            b.text(choices[hid])
        else:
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


def contacts(people, homes, hid):
    choices = {k:h for k,h in homes.items() if h["is_active"]}
    if not choices:
        st.info("Create a household first.")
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
        if submit("primary_"+token, "Save primary contact", "Saving…"):
            if not selected:
                return "Select an adult first."
            return dict(operation="contact",user_id=selected,household_id=hid)


@st.fragment
def panel(actor, snapshot):
    people, homes = snapshot
    ids = sorted(homes, key=lambda k: homes[k]["display_name"].casefold())
    names = {}
    for p in people.values():
        if p["is_active"]:
            names.setdefault(p["household_id"], []).append(p["first_name"])
    if "family_next" in st.session_state:
        st.session_state.family_pick = st.session_state.pop("family_next")
    if st.session_state.get("family_pick") not in ids:
        st.session_state.family_pick = ""

    def label(k):
        if not k:
            return "＋ Create a household"
        return homes[k]["display_name"] + ("" if homes[k]["is_active"] else " · Inactive")

    hid = st.selectbox("Household", ["", *ids], format_func=label, key="family_pick",
                       placeholder="Create a household or select one")
    home = homes.get(hid)
    change = new = contact = job = None
    with st.container(border=True):
        if not home:
            st.subheader("New household")
            change = hh.form()
            st.caption("After saving, the household is selected here so you can add members.")
        else:
            st.subheader("Household members")
            st.text(" · ".join(sorted(names.get(hid, []))) or "No active members yet")
            with st.expander("Household details and hosting", expanded=not home["is_active"]):
                change = hh.form(home)
            if home["is_active"]:
                st.markdown("**Add a member**")
                new = member_form(actor, people, homes, False, hid)
                with st.expander("Primary contact"):
                    contact = contacts(people, homes, hid)
            else:
                st.caption("Reactivate this household before adding members.")
    with st.expander("Edit, move or deactivate a member"):
        job = member_form(actor, people, homes, True, hid or "")
    with st.expander("Household directory and volunteer hosts"):
        hh.directory([homes[k] for k in ids], names)
    with st.expander("Member directory"):
        mb.directory(people, homes)
    job = new or contact or job
    if not change and not job:
        return
    try:
        if change:
            old, name, host, active = change
            if old:
                update_household(hid, name, host, active, actor, old["updated_at"])
                message = "Household updated."
            else:
                hid = create_household(name, host, actor)
                st.session_state.hh_generation = st.session_state.get("hh_generation", 0)+1
                message = "Household created. Add the first member below."
        else:
            if isinstance(job, str):
                raise ValueError(job)
            save(actor, snapshot, job)
            hid = job["household_id"]
            if new:
                st.session_state.mb_version = st.session_state.get("mb_version", 0)+1
            message = "Member added. You can add another." if new else "Changes saved."
    except PermissionError:
        st.rerun()
    except ValueError as exc:
        st.toast(str(exc), icon="⚠️")
    except Exception:
        st.toast("Save unconfirmed. Refresh and check before trying again.", icon="⚠️")
    else:
        st.session_state.family_next = hid
        try:
            fresh = read(get_database(), actor)
        except Exception:
            st.rerun()
        for target, source in zip(snapshot, fresh):
            target.clear()
            target.update(source)
        st.toast(message, icon="✅")
    st.rerun(scope="fragment")


def render(user, slot, field):
    require_permission(user, "manage_households")
    require_permission(user, "manage_members")
    try:
        snapshot = read(get_database(), user)
    except (PermissionError, ValueError) as exc:
        field.error(str(exc))
        return
    except Exception:
        field.error("Could not load households and members. Select Refresh to retry.")
        return
    with field.container():
        panel(user, snapshot)
