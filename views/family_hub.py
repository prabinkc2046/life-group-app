"""Household directory and inline family administration."""
from html import escape
from uuid import uuid4
import streamlit as st
from modules import page_cache
from modules.authentication import require_permission
from modules.database import get_database
from modules.households import create_household, update_household
from modules.members import read, save, ROLES

VISIBLE_ROLES = [r for r in ROLES if r != "Child"]

STYLE = """
<style>
.fh-hero small{font-size:12px;letter-spacing:.12em;font-weight:700;color:#547769}
.fh-hero h1{color:#153e33;font-size:clamp(26px,4vw,36px);letter-spacing:-.035em;padding:6px 0;margin:0}
.fh-total{color:#56756a;font-size:15px;line-height:1.45}
.fh-sk{height:14px;border-radius:16px;background:#e3ede7;animation:fhLoad 1s infinite alternate}
@keyframes fhLoad{to{opacity:.45}}@keyframes fhSpin{to{transform:rotate(360deg)}}

.st-key-fhHub button,.st-key-fhEditor button{min-height:44px;border-radius:12px!important;touch-action:manipulation}
.st-key-fhHub .st-key-fhCreate button{box-shadow:0 6px 16px #185c4a40}
.st-key-fhHub [data-testid="stTextInput"] [data-baseweb="input"],.st-key-fhHub [data-baseweb="select"]>div{background:#fff;border:1px solid #d3e1d9;border-radius:14px;min-height:48px}


[class*="st-key-fhCard_"]{padding:16px 18px!important;background:white;border:1px solid #dce8e1;
border-radius:17px;box-shadow:0 3px 12px #123f3205}
[class*="st-key-fhCard_"]:hover{border-color:#adcdbf}
.fh-line,.fh-faces,.fh-chips{display:flex;align-items:center;gap:13px}
.fh-faces{gap:0;flex-shrink:0}
.fh-faces i{display:grid;place-items:center;height:40px;width:40px;border-radius:50%;font:700 15px system-ui;
color:#165944;background:#e1f2e9;border:2px solid white}
.fh-faces i+i{background:#f8ebcf;color:#714e15;margin-left:-11px}
.fh-line>div:last-child{min-width:0;overflow-wrap:anywhere}
.fh-line strong{font-size:18px;color:#153d34;line-height:1.35}
.fh-chips{flex-wrap:wrap;gap:5px 10px;font-size:14px;color:#587368;margin-top:4px}
.fh-chips em{font:600 12px system-ui;background:#e8f5ed;color:#1b634e;border-radius:30px;padding:4px 9px}
.fh-chips em.warn{color:#815419;background:#fff3d9}
.fh-chips em.off{color:#606b67;background:#edf0ee}
.st-key-fhHub [class*="st-key-fhOpen_"] button{color:#175c49!important;border:1px solid #ccddd5!important}
/* People */
.st-key-fhHub [class*="st-key-fhRow_"]{border-top:1px solid #edf2ef;padding-top:9px}
.st-key-fhHub [class*="st-key-fhRow_"] [data-testid="stHorizontalBlock"],.st-key-fhEditor .st-key-fhFooter{flex-wrap:nowrap!important;gap:8px!important}
.st-key-fhHub [class*="st-key-fhRow_"] [data-testid="stColumn"]{min-width:0!important;flex:1 1 0!important}
.st-key-fhHub [class*="st-key-fhRow_"] [data-testid="stColumn"]:last-child{flex:0 0 78px!important}
.st-key-fhHub [class*="st-key-fhRow_"] button{color:#185c4a!important}
.fh-person{display:flex;align-items:center;gap:11px;color:#193e34;overflow-wrap:anywhere}
.fh-person>i{display:grid;place-items:center;flex:0 0 38px;height:38px;border-radius:50%;background:#e2f1e9;color:#175f49;font:700 15px system-ui}
.fh-person>div{min-width:0}.fh-person b{display:block}
.fh-person span{display:inline-block;margin:3px 4px 0 0;padding:2px 8px;border-radius:12px;background:#f0f4f2;color:#4c655d;font-size:.73rem}

/* Dialog */
[role="dialog"]:has(.st-key-fhEditor){border-radius:24px}
.fh-context{display:flex;align-items:center;gap:13px;background:linear-gradient(125deg,#103f34,#206c55);color:#fff;padding:16px;border-radius:17px;overflow-wrap:anywhere}
.fh-context i{display:grid;place-items:center;flex:0 0 44px;height:44px;border-radius:14px;background:#ffffff26;font:700 20px system-ui}
.fh-context b{display:block;font-size:1.15rem}.fh-context small{display:block;color:#d3eadf;margin-top:2px}
.st-key-fhEditor input{font-size:16px}
.st-key-fhEditor [data-baseweb="input"],.st-key-fhEditor [data-baseweb="select"]>div{border-radius:12px;min-height:46px}
.st-key-fhEditor .st-key-fhFooter{position:sticky;bottom:0;z-index:3;background:#fff;border-top:1px solid #e1eae4;padding:13px 0 calc(5px + env(safe-area-inset-bottom,0px))}
.st-key-fhEditor .st-key-fhCancel button{background:#fff!important;color:#244038!important;border:1px solid #d0ddd6!important}
.st-key-fhEditor .fh-cancel{padding:0 18px;font:600 1rem system-ui;cursor:pointer}
.st-key-fhEditor .st-key-fhCommit button{min-width:150px}

@media(max-width:640px){
 [class*="st-key-fhCard_"]{padding:14px!important}
 .fh-line{gap:10px}.fh-chips{font-size:13px}.fh-faces i{height:34px;width:34px}
 .fh-line strong{font-size:17px}
 .st-key-fhHub .st-key-fhCreate,.st-key-fhHub .st-key-fhCreate button{width:100%!important}
}
@media(prefers-reduced-motion:reduce){.fh-sk{animation:none}}
.st-key-fhDeleteArea [class*="st-key-fhDeleteOpen_"] button,
.st-key-fhDeleteArea [class*="st-key-fhDeleteOpen_"] button p{color:#a3342e!important}
.st-key-fhDeleteArea [class*="st-key-fhDeleteOpen_"] button:hover{background:#fff1ed!important}
.fhDeleteWarning{background:#fff3f0;border:1px solid #f2cac3;color:#862d28;border-radius:12px;padding:14px;overflow-wrap:anywhere}
.st-key-fhDeleteConfirm button{background:#a3342e!important;border-color:#a3342e!important;color:white!important}
.st-key-fhDeleteConfirm button:hover{background:#87231f!important}
</style>"""


def skeleton(slot):
    with slot.container():
        st.html(STYLE + '<div class="fh-hero"><small>ADMINISTRATION</small>'
                '<h1>Households &amp; Members</h1></div>')
        field = st.empty()
        if not st.session_state.get("_nav_profile") or not page_cache.hit("households", st.session_state["_nav_profile"]):
            field.html(loading())
        return field


def loading():
    return ('<div aria-busy="true" aria-label="Loading directory">'
            '<div class="fh-sk" style="height:70px;margin:8px 0"></div>'
            '<div class="fh-sk" style="height:56px"></div>' +
            '<div class="fh-sk" style="height:150px;margin-top:16px"></div>'*3 + '</div>')


def reset_filters():
    st.session_state.fhQuery = ""
    st.session_state.fhFilter = "All households"


def queue(mode, hid=None, uid=None):
    st.session_state["fhTask"] = (mode, hid, uid, uuid4().hex)


def person_fields(actor, homes, hid, p, token):
    uid = p.get("user_id")
    own = uid == actor["user_id"]
    old = p.get("role", "Member")
    name = st.text_input("First name", p.get("first_name",""), max_chars=50, key=token+"name")
    role = st.radio("Access level", VISIBLE_ROLES, index=VISIBLE_ROLES.index(old), horizontal=True,
                    disabled=own, key=token+"role")
    email = st.text_input("Google sign-in email", p.get("email",""), disabled=own,
                          key=token+"email", placeholder="name@gmail.com")
    family = st.toggle("Can reply for the whole household", p.get("can_confirm_family",False),
                       key=token+"rsvp")
    active = True
    if uid:
        choices = [k for k,h in homes.items() if h["is_active"]]
        hid = st.selectbox("Household",choices,index=choices.index(hid) if hid in choices else None,
                           format_func=lambda k:homes[k]["display_name"],key=token+"house")
        active = st.toggle("Active member",p["is_active"], disabled=own,key=token+"active")
    confirm = True
    if (uid and old != role) or (not uid and role=="Admin"):
        confirm = st.checkbox(f"Confirm {role} access",
                              key=token+"confirm_"+role)
    job = dict(operation="member",user_id=uid,household_id=hid,first_name=name.strip(),
               email=email.strip(),role=role,can_confirm_family=family,is_active=active)
    return job, bool(name.strip() and hid and confirm and email.strip())


def cancel_button(token):
    # Closes the dialog in the browser, like the X, so the app is not reloaded.
    with st.container(key="fhCancel",width="content"):
        st.html(f"""<button type="button" class="fh-cancel" data-token="{token}">Cancel</button>
        <script>
        document.querySelectorAll(".fh-cancel").forEach(function (b) {{
          b.onclick = function () {{
            var close = b.closest('[role="dialog"]').querySelector('button[aria-label="Close"]');
            if (close) close.click();
          }};
        }});
        </script>""", width="content", unsafe_allow_javascript=True)


def refresh_directory(actor, token):
    # Warm the directory while the save button still shows its busy state.
    try:
        page_cache.fetch("households", actor, lambda: read(get_database(), actor))
    except PermissionError:
        st.rerun()
    except Exception:
        # The write succeeded. Retry only the read when the directory redraws.
        pass
    st.session_state.fhRevision = token
    st.html(f"""<span hidden data-finished="{token}"></span>
    <script>
    (() => {{
        const dialog = document.querySelector('[role="dialog"]:has(.st-key-fhEditor)');
        const close = dialog?.querySelector('button[aria-label="Close"]');
        if (close) close.click();
        let tries = 0;
        function refresh() {{
            if (!document.querySelector('[role="dialog"]')) {{
                const button = document.querySelector('.st-key-fhRefresh button');
                if (button && !button.disabled) {{
                    button.click();
                    return;
                }}
            }}
            if (++tries < 60) setTimeout(refresh, 50);
        }}
        setTimeout(refresh, 50);
    }})();
    </script>""", unsafe_allow_javascript=True)
    return


def _delete_record(actor, snapshot, mode, hid, uid):
    """Recheck the directory and references immediately before the Sheets batch."""
    from modules.households import append_request, generate_id
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from modules.members import patch

    require_permission(actor, "manage_households")
    require_permission(actor, "manage_members")
    if actor.get("role") != "Admin" or mode not in ("home", "edit"):
        raise PermissionError()
    db = get_database()
    member = mode == "edit"
    target = uid if member else hid
    table = "Users" if member else "Households"
    if not target or (member and target == actor["user_id"]):
        raise ValueError("You cannot delete your own account.")
    refs = db.values_batch_get(["Meetings!A:O", "Attendance!A:E"])["valueRanges"]
    if len(refs) != 2:
        raise ValueError("Could not verify meeting and attendance records.")
    for item, name, fields in (
        (refs[0], "roster", ("leader_user_id", "co_leader_user_id") if member
         else ("host_household_id", "food_household_id", "second_food_household_id")),
        (refs[1], "attendance", ("user_id",) if member else ("household_id",)),
    ):
        rows = item.get("values", [])
        if not rows or fields[0] not in rows[0]:
            raise ValueError("Check the meeting and attendance sheet headers before deleting.")
        if any(target in row or (not member and "HH:"+target in row) for row in rows[1:]):
            raise ValueError(f"This record is linked to {name} data. Remove upcoming assignments first. "
                             "For historical records, turn off Active and save instead.")
    people, homes = read(db, actor)
    if people != snapshot[0] or homes != snapshot[1]:
        raise ValueError("The directory has changed. Refresh and review the record again.")
    records = people if member else homes
    if target not in records:
        raise ValueError("This record is no longer in the directory.")
    requests = []
    stamp = datetime.now(ZoneInfo("Australia/Brisbane")).isoformat(timespec="microseconds")
    if member:
        if people[uid]["household_id"] != hid:
            raise ValueError("This member has moved. Refresh the directory.")
        if not any(k != uid and p["role"] == "Admin" and p["is_active"] for k,p in people.items()):
            raise ValueError("An active administrator must remain.")
        for key, home in homes.items():
            if home.get("primary_user_id") == uid:
                if key != hid:
                    raise ValueError("Change the other household’s primary contact first.")
                sheet = db.worksheet("Households")
                requests.extend([patch(sheet, home["_row"], 2, [""]),
                                 patch(sheet, home["_row"], 6, [stamp])])
    elif any(p["household_id"] == hid for p in people.values()):
        raise ValueError("Move or remove all members, including inactive members, before deleting this household.")
    sheet = db.worksheet(table)
    row = records[target]["_row"]
    if row < 2 or sheet.cell(row, 1).value != target:
        raise ValueError("The selected record moved. Refresh before trying again.")
    audit = [generate_id("LOG"), stamp, actor["user_id"],
             "DELETE_MEMBER" if member else "DELETE_HOUSEHOLD", table, target,
             "Permanently deleted from directory"]
    requests.append({"deleteDimension":{"range":{"sheetId":sheet.id,"dimension":"ROWS",
                                                  "startIndex":row-1,"endIndex":row}}})
    requests.append(append_request(db.worksheet("Audit_Log"), audit))
    db.batch_update({"requests":requests})


def _delete_action(actor, snapshot, mode, hid, uid, token):
    if actor.get("role") != "Admin" or mode not in ("home","edit"):
        return False
    member = mode == "edit"
    if member and uid == actor["user_id"]:
        return False
    people, homes = snapshot
    home = homes.get(hid,{})
    name = people[uid]["first_name"] if member else home["display_name"]
    noun = "member" if member else "household"
    with st.container(key="fhDeleteArea"):
        if st.session_state.get("fhDeleting") != token:
            if not st.button("Delete "+noun, icon=":material/delete_outline:", type="tertiary",
                             key="fhDeleteOpen_"+token):
                return False
            st.session_state.fhDeleting = token
            st.rerun(scope="fragment")
        if not member and any(p["household_id"] == hid for p in people.values()):
            st.info("Move or remove every member first, including inactive members. Deleting a household never deletes its members.")
            if st.button("Back to editing", key="fhDeleteBack_"+token):
                st.session_state.pop("fhDeleting",None)
                st.rerun(scope="fragment")
            return True
        st.html(f'<div class="fhDeleteWarning"><b>Delete {escape(name)} permanently?</b>'
                '<br>This cannot be undone. Unsaved edits will be discarded.</div>')
        if member:
            st.text(people[uid].get("email") or home.get("display_name",""))
            if home.get("primary_user_id")==uid:
                st.caption("This household will need a new primary contact.")
        st.caption("Records linked to meetings or attendance cannot be deleted.")
        busy = st.empty()
        with st.container(horizontal=True,horizontal_alignment="right",gap="small"):
            if st.button("Cancel",key="fhDeleteBack_"+token):
                st.session_state.pop("fhDeleting",None)
                st.rerun(scope="fragment")
            if not st.button("Delete "+noun,key="fhDeleteConfirm",type="primary"):
                return True
        busy.html("""<style>.st-key-fhDeleteConfirm button{pointer-events:none;position:relative}
        .st-key-fhDeleteConfirm button>*{opacity:0}
        .st-key-fhDeleteConfirm button:before{position:absolute;content:"";height:16px;width:16px;
        border-radius:50%;border:2px solid white;border-right-color:transparent;animation:fhSpin .7s linear infinite}
        </style><span role="status" style="position:absolute;clip-path:inset(50%)">Deleting</span>""")
        try:
            _delete_record(actor,snapshot,mode,hid,uid)
        except PermissionError:
            st.rerun()
        except ValueError as exc:
            busy.empty()
            st.error(str(exc))
            return True
        except Exception:
            busy.empty()
            st.error("Deletion unconfirmed. Refresh the directory before trying again.")
            return True
        page_cache.clear()
        st.session_state.pop("fhDeleting",None)
        if not member and st.session_state.get("fhPinned")==hid:
            st.session_state.pop("fhPinned",None)
        st.session_state.fhNotice = noun.capitalize()+" deleted."
        refresh_directory(actor, token)
        return True



def editor(actor, snapshot, mode, hid, uid, token):
    require_permission(actor,"manage_households")
    require_permission(actor,"manage_members")
    people, homes = snapshot
    h = homes.get(hid,{})
    with st.container(key="fhEditor"):
        if h:
            st.html(f'<div class="fh-total">{escape(h["display_name"])}</div>')
        if mode in ("create","home"):
            fresh = mode=="create"
            name = st.text_input("Household name",h.get("display_name",""),max_chars=80,
                                 placeholder="Prabin or Prabin & Rach",key=token+"name")
            st.caption("Use first names only. For one person, enter their first name.")
            host = st.toggle("Available to host",h.get("can_host",False),key=token+"host")
            active = fresh or st.toggle("Active household",h["is_active"],key=token+"active")
            if fresh:
                st.caption("Next, add the first member. The household is saved even if you skip that step.")
            job = dict(name=name.strip(),host=host,active=active)
            ready = bool(name.strip())
        elif mode=="contact":
            choices = [k for k,p in people.items() if p["household_id"]==hid and p["is_active"] and p["role"]!="Child"]
            if not choices:
                st.info("Add an active adult before choosing a contact.")
                return
            old = h.get("primary_user_id")
            chosen = st.radio("Who should be the main contact?",choices,
                              index=choices.index(old) if old in choices else 0,
                              format_func=lambda k:people[k]["first_name"]+" · "+people[k]["email"],
                              key=token+"contact")
            job = dict(operation="contact",household_id=hid,user_id=chosen)
            ready = chosen != old
        else:
            job, ready = person_fields(actor,homes,hid,people[uid] if uid else {},token)
        if mode in ("home","edit") and (mode != "edit" or uid != actor["user_id"]):
            with st.expander("Delete household" if mode == "home" else "Delete member",
                             expanded=st.session_state.get("fhDeleting") == token):
                deleting = _delete_action(actor,snapshot,mode,hid,uid,token)
            if deleting:
                return
        title = {"create":"Create & continue","add":"Add member","contact":"Save contact"}.get(mode,"Save changes")
        busy = st.empty()
        with st.container(key="fhFooter",horizontal=True,horizontal_alignment="right",gap="small"):
            cancel_button(token)
            if not st.button(title,type="primary",key="fhCommit",disabled=not ready):
                return
        busy.html("""<style>
        .st-key-fhCommit button{position:relative;pointer-events:none}
        .st-key-fhCommit button>*{opacity:0}
        .st-key-fhCommit button:before{position:absolute;content:"";height:16px;width:16px;
        border-radius:50%;border:2px solid white;border-right-color:transparent;animation:fhSpin .7s linear infinite}
        .st-key-fhCancel button{pointer-events:none}
        </style><span role="status" style="position:absolute;clip-path:inset(50%)">Saving</span>""")
        try:
            if mode=="create":
                hid = create_household(job["name"],job["host"],actor)
            elif mode=="home":
                update_household(hid,job["name"],job["host"],job["active"],actor,h["updated_at"])
            else:
                save(actor,snapshot,job)
                hid = job["household_id"]
        except PermissionError:
            st.rerun()
        except ValueError as exc:
            busy.empty()
            st.error(str(exc))
            return
        except Exception:
            busy.empty()
            st.error("Save unconfirmed. Refresh and check the directory before retrying.")
            return
        page_cache.clear()
        st.session_state.fhExpanded = hid
        st.session_state.fhPinned = hid
        st.session_state.fhNotice = {"create":"Household created. Add the first member.",
                                    "add":"Member added.","contact":"Primary contact updated."}.get(mode,"Changes saved.")
        if mode=="create":
            st.session_state.fhNewDirectory = True
            queue("add",hid)
        refresh_directory(actor, token)


def member_row(actor, uid, p, h, standalone=False):
    tags = [p["role"]]
    if h.get("primary_user_id")==uid:
        tags.append("Primary contact")
    if not p["is_active"]:
        tags.append("Inactive")
    chips = "".join(f"<span>{escape(t)}</span>" for t in tags)
    with st.container(key="fhRow_"+uid):
        left, right = st.columns([5,1],vertical_alignment="center")
        left.html(f'<div class="fh-person"><i aria-hidden="true">{escape(p["first_name"][:1].upper())}</i>'
                  f'<div><b>{escape(p["first_name"])}</b>{chips}</div></div>')
        right.button("Edit",key="fhEdit_"+uid,type="tertiary",icon=":material/edit:",
                     on_click=queue,args=("edit",p["household_id"],uid))


def adults(group):
    return [uid for uid,p in group.items() if p["is_active"] and p["role"]!="Child"]


def _toggle(hid, expanded):
    st.session_state.fhExpanded = None if expanded else hid
    st.session_state.fhManual = True


def _card(actor, hid, h, group, expanded):
    active = h["is_active"]
    eligible = adults(group)
    contact = h.get("primary_user_id")
    rows = sorted(group.items(), key=lambda item: (
        not item[1]["is_active"], item[0] != contact, item[1]["first_name"].casefold()))
    with st.container(key="fhCard_"+hid, gap="small"):
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.html(f'<div class="fh-line"><div><strong>{escape(h["display_name"])}</strong></div></div>', width="stretch")
            with st.container(horizontal=True, width="content", gap="small"):
                if rows:
                    st.button("Hide members" if expanded else "View members",
                              icon=":material/expand_less:" if expanded else ":material/expand_more:",
                              key="fhOpen_"+hid, on_click=_toggle, args=(hid, expanded))
                elif active:
                    st.button("Add member", icon=":material/person_add:", key="fhAdd_"+hid,
                              on_click=queue, args=("add",hid))
                st.button("Edit", icon=":material/edit:", type="tertiary", key="fhHome_"+hid,
                          help="Edit household and hosting", on_click=queue, args=("home",hid))
        if expanded and rows:
            for uid,p in rows:
                member_row(actor,uid,p,h)
            if active:
                with st.container(horizontal=True, gap="small"):
                    st.button("Add member", icon=":material/person_add:", key="fhAdd_"+hid,
                              on_click=queue, args=("add",hid))
                    if eligible:
                        st.button("Change contact" if contact in eligible else "Set primary contact",
                                  type="tertiary", key="fhContact_"+hid,
                                  on_click=queue,args=("contact",hid))


@st.fragment
def workspace(actor, directory):
    # The fragment keeps this local holder between interactions.
    state = st.session_state
    st.html("<style>.st-key-fhRefresh{display:none!important}</style>")
    st.button("Refresh directory", key="fhRefresh")
    revision = state.get("fhRevision")
    if directory["revision"] != revision:
        try:
            directory["snapshot"] = page_cache.fetch(
                "households", actor, lambda: read(get_database(), actor))
        except PermissionError:
            st.rerun()
        except Exception:
            st.warning("Saved. The directory could not refresh.")
            st.button("Retry refresh", key="fhRetry")
            return
        directory["revision"] = revision
    snapshot = directory["snapshot"]
    records, homes = snapshot
    people = {k:p for k,p in records.items() if p["role"] != "Child"}
    state = st.session_state
    if state.pop("fhNewDirectory",False):
        reset_filters()
    notice = state.pop("fhNotice", None)
    if notice:
        st.toast(notice, icon="✅")
    groups = {hid:{} for hid in homes}
    for uid,p in people.items():
        groups.setdefault(p["household_id"],{})[uid] = p
    with st.container(key="fhHub"):
        with st.container(horizontal=True,vertical_alignment="center"):
            st.button("Add household", icon=":material/add:", type="primary",
                      key="fhCreate", on_click=queue, args=("create",))
        search, filters = st.columns([2,1],gap="small")
        q = search.text_input("Search directory",placeholder="Search household, first name or email",
                              icon=":material/search:",key="fhQuery",label_visibility="collapsed").strip().casefold()
        choices = ["All households","Available to host","Inactive households",
                   "Inactive members"] + ["Role · "+r for r in VISIBLE_ROLES]
        choice = filters.selectbox("Filter directory", choices, key="fhFilter",label_visibility="collapsed")
        if state.get("fhLastQuery") != (q,choice):
            state.fhManual = False
            state.fhExpanded = None
            state.fhLastQuery = (q,choice)
        def match(p):
            return q in (p["first_name"]+" "+(p.get("email") or "")).casefold()
        def person_filter(p):
            if choice=="Inactive members":
                return not p["is_active"]
            return not choice.startswith("Role · ") or choice=="Role · "+p["role"]
        by_person = choice=="Inactive members" or choice.startswith("Role · ")
        results = []
        for hid,h in homes.items():
            host = h["can_host"] and h["is_active"]
            if choice=="Available to host" and not host:
                continue
            if choice=="Inactive households" and h["is_active"]:
                continue
            same = q in h["display_name"].casefold()
            hits = [p for p in groups[hid].values() if person_filter(p) and (same or match(p))]
            if not hits and (by_person or not same):
                continue
            results.append(hid)
        results.sort(key=lambda k:(k!=state.get("fhPinned"),not homes[k]["is_active"],
                                    homes[k]["display_name"].casefold()))
        loose = [(uid,p) for uid,p in people.items() if p["household_id"] not in homes
                 and person_filter(p) and match(p) and (by_person or choice == "All households")]
        if q or choice != choices[0]:
            with st.container(horizontal=True,vertical_alignment="center"):
                st.button("Clear filters",type="tertiary",on_click=reset_filters,key="fhReset")
        if not results and not loose:
            st.info("Add your first household above. A single person counts as a household too."
                    if not homes else "No matches. Try another name or clear the filter.")
        for hid in results:
            auto = (bool(q) or by_person) and not state.get("fhManual")
            expanded = state.get("fhExpanded")==hid or auto
            _card(actor,hid,homes[hid],groups[hid],expanded)
        if loose:
            st.markdown("**Members without a household**")
            for uid,p in loose:
                member_row(actor,uid,p,{},True)
    task = state.pop("fhTask",None)
    if task:
        mode,hid,uid,token = task
        if (mode=="edit" and uid not in people) or (mode in ("home","add","contact") and hid not in homes):
            st.warning("The directory changed. Refresh to see the latest records.")
            return
        title = {"create":"Add household","home":"Edit household","edit":"Edit member",
                 "add":"Add member","contact":"Primary contact"}[mode]
        st.dialog(title,on_dismiss="ignore")(editor)(actor,snapshot,*task)


def render(user,slot,field=None):
    require_permission(user,"manage_households")
    require_permission(user,"manage_members")
    if field is None:
        field = skeleton(slot)
    try:
        snapshot = page_cache.fetch("households",user,lambda: read(get_database(),user))
    except (PermissionError,ValueError) as exc:
        field.error(str(exc))
        return
    except Exception:
        field.error("Could not open the directory. Check Google Sheets and select Refresh.")
        return
    with field.container():
        workspace(user, {"snapshot": snapshot, "revision": st.session_state.get("fhRevision")})
