from html import escape
import streamlit as st
from modules.authentication import require_permission
from modules.database import get_records, is_true
from modules.households import get_households, create_household, update_household

HEIGHT = 565
LABELS = ["Directory", "Add household", "Edit household", "Volunteer hosts"]
CSS = """
<style>
.hh-head {margin:0 0 20px;color:#183b32}
.hh-head small {color:#547769;font-weight:650;letter-spacing:.08em}
.hh-head h1 {font-size:clamp(26px,4vw,35px);padding:6px 0;line-height:1.25}
.hh-head p {color:#61776c;margin:0;font-size:15px}
.hh-grid {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
.hh-stat {background:white;border:1px solid #dae6df;border-radius:16px;
 padding:16px 18px;height:106px;box-sizing:border-box}
.hh-stat span {font-size:14px;color:#536d61;display:block;line-height:20px}
.hh-stat b {display:block;color:#185c4a;font-size:30px;line-height:43px}
.hh-shine {background:linear-gradient(105deg,#e6eee9 25%,#f5f8f6 42%,#e6eee9 60%);
 background-size:220% 100%;animation:hh-load 1.5s linear infinite;border-radius:7px}
.hh-box {background:white;border:1px solid #dfe8e2;border-radius:16px;padding:20px;
 box-sizing:border-box;overflow:hidden}
.hh-skrow {display:grid;grid-template-columns:2fr 3fr 1fr;gap:8%;padding:16px 0;
 border-bottom:1px solid #edf1ed}
.hh-skrow i {height:14px}
.hh-space {height:16px}
.hh-people {height:52px;overflow:auto;font-size:14px;color:#536d61}
.st-key-hh_panel {scrollbar-gutter:stable}
.st-key-hh_panel button:hover {transform:none}
.st-key-hh_panel button:disabled {opacity:1}
.st-key-hh_panel button:disabled::before {
 content:"";display:inline-block;flex:none;width:15px;height:15px;
 border:2px solid currentColor;border-right-color:transparent;
 border-radius:50%;margin-right:8px;animation:hh-spin .75s linear infinite}
@keyframes hh-load {to {background-position:-220% 0}}
@keyframes hh-spin {to {transform:rotate(360deg)}}
@media(max-width:600px){
 .hh-grid{gap:6px}.hh-stat{padding:14px 8px}
 .hh-stat span{font-size:12px}.hh-stat b{font-size:25px}
}
@media(prefers-reduced-motion:reduce){
 .hh-shine,.st-key-hh_panel button:disabled::before{animation:none}
}
</style>
"""
HEAD = """
<header class="hh-head"><small>ADMINISTRATION / HOUSEHOLDS</small>
<h1>Households</h1><p>Manage families, individuals and volunteer hosts.</p></header>
"""


def summary(counts):
    cards = ""
    for label, value in zip(("Households", "Members", "Hosts"), counts):
        number = ('<div class="hh-shine" style="width:42px;height:28px;margin-top:8px"></div>'
                  if value is None else f"<b>{value}</b>")
        cards += f'<div class="hh-stat"><span>{label}</span>{number}</div>'
    return HEAD + '<div class="hh-grid">' + cards + '</div>'


def skeleton(slot):
    rows = '<div class="hh-skrow"><i class="hh-shine"></i>' \
           '<i class="hh-shine"></i><i class="hh-shine"></i></div>' * 7
    slot.html(CSS + summary([None]*3) + f"""
    <div class="hh-space"></div>
    <div class="hh-box" role="status" aria-label="Loading households" style="height:{HEIGHT}px">
      <div class="hh-shine" style="height:22px;width:70%"></div>
      <div class="hh-shine" style="height:42px;margin:38px 0 26px"></div>
      {rows}
    </div>""")


def read_snapshot():
    homes = get_households()
    people = {}
    for person in get_records("Users"):
        if is_true(person.get("is_active")):
            people.setdefault(person["household_id"], []).append(str(person["first_name"]))
    return homes, people


def directory(homes, people):
    a, b = st.columns([2, 1])
    query = a.text_input("Search", placeholder="Household or first name",
                         key="hh_search").strip().casefold()
    group = b.selectbox("Show", ["All", "Active", "Hosts", "Inactive"], key="hh_filter")
    rows = []
    for home in homes:
        active = home["is_active"]
        host = active and home["can_host"]
        names = people.get(home["household_id"], [])
        if query not in " ".join([home["display_name"], *names]).casefold():
            continue
        if not {"All": True, "Active": active, "Hosts": host, "Inactive": not active}[group]:
            continue
        rows.append({"Household": home["display_name"], "Members": ", ".join(names) or "—",
                     "People": len(names), "Hosting": "Available" if host else "—",
                     "Status": "Active" if active else "Inactive"})
    if rows:
        st.dataframe(rows, hide_index=True, width="stretch", height=330)
    else:
        st.info("No households match your filters.")


def editor(homes, people):
    lookup = {h["household_id"]: h for h in homes}
    if not lookup:
        st.info("Create a household first.")
        return None
    key = st.selectbox("Household", list(lookup), key="hh_choice",
                       format_func=lambda k: lookup[k]["display_name"])
    home = lookup[key]
    names = ", ".join(people.get(key, [])) or "No active members yet"
    st.html(f'<div class="hh-people">Members · {escape(names)}</div>')
    return form(home)


def form(home=None):
    edit = home is not None
    token = (f"edit_{home['household_id']}_{home['updated_at']}" if edit
             else f"add_{st.session_state.get('hh_generation', 0)}")
    label = "Save changes" if edit else "Create household"
    with st.form("hh_" + token, border=False):
        name = st.text_input("Display name", value=home["display_name"] if edit else "",
                             placeholder="David & Sarah", max_chars=80,
                             key="hh_name_" + token)
        st.caption("Use first names only. Separate names with &.")
        host = st.checkbox("Agreed to host meetings", value=home["can_host"] if edit else False,
                           key="hh_host_" + token)
        active = st.checkbox("Active household", value=home["is_active"],
                             key="hh_active_" + token) if edit else True
        button = st.empty()
        with button:
            submitted = st.form_submit_button(label, type="primary", width="stretch",
                                              key="hh_submit_" + token)
        if submitted:
            with button:
                st.form_submit_button("Saving…" if edit else "Creating…", type="primary",
                                      width="stretch", disabled=True, key="hh_busy_" + token)
            return home, name, host, active
    return None


@st.fragment
def panel(user, snapshot):
    homes, people = snapshot
    active = [h for h in homes if h["is_active"]]
    hosts = [h["display_name"] for h in active if h["can_host"]]
    st.html(CSS + summary([len(active), sum(map(len, people.values())), len(hosts)]))
    with st.container(height=HEIGHT, key="hh_panel", border=True):
        listing, add, edit, volunteers = st.tabs(LABELS, key="hh_tabs")
        with listing:
            directory(homes, people)
        with add:
            st.subheader("New household")
            add_job = form()
        with edit:
            edit_job = editor(homes, people)
        with volunteers:
            st.subheader("Available to host")
            if hosts:
                st.dataframe([{"Household": h} for h in hosts], hide_index=True,
                             width="stretch", height=365)
            else:
                st.info("No volunteer hosts yet.")

    job = add_job or edit_job
    if not job:
        return
    home, name, host, enabled = job
    try:
        if home is None:
            create_household(name, host, user)
            st.session_state.hh_generation = st.session_state.get("hh_generation", 0) + 1
        else:
            update_household(home["household_id"], name, host, enabled, user,
                             home["updated_at"])
    except PermissionError:
        st.rerun()
    except ValueError as exc:
        st.toast(str(exc), icon="⚠️")
    except Exception:
        st.toast("Save unconfirmed. Refresh and check the directory before retrying.", icon="⚠️")
    else:
        try:
            fresh, names = read_snapshot()
            homes[:] = fresh
            people.clear()
            people.update(names)
            st.toast("Household updated." if home else "Household created.", icon="✅")
        except Exception:
            st.toast("Saved. Use Refresh to reload the directory.", icon="⚠️")
    st.rerun(scope="fragment")


def render(user, slot):
    require_permission(user, "manage_households")
    try:
        snapshot = read_snapshot()
    except Exception:
        slot.error("Could not load households. Use Refresh in the sidebar to retry.")
        return
    with slot.container():
        panel(user, snapshot)