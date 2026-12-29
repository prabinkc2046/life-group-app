"""Household directory and inline family administration."""
from html import escape
from uuid import uuid4
import streamlit as st
from modules import page_cache
from modules.authentication import require_permission
from modules.database import get_database
from modules.households import create_household, update_household
from modules.members import read, save, ROLES

STYLE = """
<style>
.fh-hero{background:radial-gradient(circle at 100% 0,#2f7a63 0,transparent 55%),linear-gradient(125deg,#0f3b31,#1b604c);border-radius:22px;padding:20px 22px;color:#fff;margin-bottom:6px}
.fh-hero h1{margin:0;padding:0;color:#fff;font-size:clamp(25px,6vw,34px);letter-spacing:-.03em}
.fh-hero p{margin:5px 0 0;color:#d3eadf;font-size:.95rem}
.fh-summary{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.fh-summary div{background:#fff;border:1px solid #e0e9e3;border-radius:16px;padding:10px 14px;color:#57706a;font-size:.8rem;box-shadow:0 4px 14px #1441300a}
.fh-summary b{display:block;color:#185c4a;font-size:1.6rem;line-height:1.2}
.st-key-fhRefresh{display:none}
.fh-sk{height:14px;border-radius:16px;background:#e3ede7;animation:fhLoad 1s infinite alternate}
@keyframes fhLoad{to{opacity:.45}}@keyframes fhSpin{to{transform:rotate(360deg)}}

.st-key-fhHub button,.st-key-fhEditor button{min-height:44px;border-radius:12px!important;touch-action:manipulation}
.st-key-fhHub .st-key-fhCreate button{box-shadow:0 6px 16px #185c4a40}
.st-key-fhHub [data-testid="stTextInput"] [data-baseweb="input"],.st-key-fhHub [data-baseweb="select"]>div{background:#fff;border:1px solid #d3e1d9;border-radius:14px;min-height:48px}

/* Tabs */
.st-key-fhMode,.st-key-fhMode>div,.st-key-fhMode [role=radiogroup]{width:100%!important}
.st-key-fhMode [role=radiogroup]{display:grid!important;grid-template-columns:1fr 1fr;gap:5px;padding:5px;border-radius:17px;background:#e5eee8}
.st-key-fhMode [role=radiogroup] label{position:relative;display:flex;justify-content:center;align-items:center;margin:0!important;padding:4px;min-height:46px;border-radius:13px;cursor:pointer;transition:background .15s}
.st-key-fhMode [role=radiogroup] label>div:first-child:has(input){position:absolute;opacity:0;width:1px}
.st-key-fhMode [role=radiogroup] label>div:first-child:not(:has(p)):not(:has(input)){display:none}
.st-key-fhMode [role=radiogroup] label p{color:#24574a!important;font-weight:650!important;margin:0!important}
.st-key-fhMode [role=radiogroup] label:has(input:checked){background:#185c4a;box-shadow:0 4px 12px #103f3440}
.st-key-fhMode [role=radiogroup] label:has(input:checked) p{color:#fff!important}
.st-key-fhMode label:focus-within{outline:3px solid #c69b57}

/* Household cards */
.st-key-fhHub .st-key-fhGrid{display:grid!important;grid-template-columns:repeat(auto-fill,minmax(min(100%,440px),1fr));gap:14px;align-items:start}
.st-key-fhHub [class*="st-key-fhCard_"],.st-key-fhHub .st-key-fhPeople{background:#fff;border:1px solid #dde8e1;border-radius:20px;box-shadow:0 8px 24px #14413012}
.fh-home{display:flex;align-items:center;gap:12px;color:#153d34;overflow-wrap:anywhere}
.fh-home i{display:grid;place-items:center;flex:0 0 48px;height:48px;border-radius:15px;background:linear-gradient(135deg,#1d6a54,#104438);color:#fff;font:700 20px system-ui}
.fh-home>div{flex:1;min-width:0}
.fh-home b{font:700 1.1rem/1.3 system-ui}
.fh-home small{display:block;font-size:.83rem;color:#567067;margin-top:3px}
.fh-home em{border-radius:25px;font:650 .75rem system-ui;white-space:nowrap;padding:6px 10px;color:#195d46;background:#e0f3e8}
.fh-home em.off{color:#51645c;background:#eef1ef}
.fh-home small.warn{color:#845416;font-weight:650}
.st-key-fhHub [class*="st-key-fhActions_"]{background:#f3f8f5;border-radius:14px;padding:5px}
.st-key-fhHub [class*="st-key-fhActions_"] button{color:#185c4a!important;padding:6px 11px!important}
.st-key-fhHub [class*="st-key-fhActions_"] button p{font-size:.84rem!important;font-weight:650}
.st-key-fhHub [class*="st-key-fhAdd_"] button{background:#185c4a!important;border-color:#185c4a!important;color:#fff!important}

/* People */
.st-key-fhHub [class*="st-key-fhRow_"]{border-top:1px solid #edf2ef;padding-top:9px}
.st-key-fhHub [class*="st-key-fhRow_"] [data-testid="stHorizontalBlock"],.st-key-fhEditor .st-key-fhFooter{flex-wrap:nowrap!important;gap:8px!important}
.st-key-fhHub [class*="st-key-fhRow_"] [data-testid="stColumn"]{min-width:0!important;flex:1 1 0!important}
.st-key-fhHub [class*="st-key-fhRow_"] [data-testid="stColumn"]:last-child{flex:0 0 78px!important}
.st-key-fhHub [class*="st-key-fhRow_"] button{color:#185c4a!important}
.fh-person{display:flex;align-items:center;gap:11px;color:#193e34;overflow-wrap:anywhere}
.fh-person>i{display:grid;place-items:center;flex:0 0 38px;height:38px;border-radius:50%;background:#e2f1e9;color:#175f49;font:700 15px system-ui}
.fh-person>i.child{background:#f9eeda;color:#7b5519}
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
 .fh-hero{padding:17px}.fh-summary div{padding:8px 10px}
 .fh-home{flex-wrap:wrap;gap:9px}.fh-home i{flex-basis:42px;height:42px}.fh-home>div{min-width:130px}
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
        st.html(STYLE + '<div class="fh-hero"><h1>Households &amp; Members</h1>'
                '<p>Look after every family in your Life Group from one place.</p></div>')
        return st.empty()


def loading():
    return ('<div aria-busy="true" aria-label="Loading directory">'
            '<div class="fh-sk" style="height:70px;margin:8px 0"></div>'
            '<div class="fh-sk" style="height:56px"></div>' +
            '<div class="fh-sk" style="height:150px;margin-top:16px"></div>'*3 + '</div>')


def reset_filters():
    st.session_state.fhQuery = ""
    st.session_state.fhHomesFilter = "All households"
    st.session_state.fhPeopleFilter = "All members"


def queue(mode, hid=None, uid=None):
    st.session_state["fhTask"] = (mode, hid, uid, uuid4().hex)


def person_fields(actor, homes, hid, p, token):
    uid = p.get("user_id")
    own = uid == actor["user_id"]
    old = p.get("role", "Member")
    name = st.text_input("First name", p.get("first_name",""), max_chars=50, key=token+"name")
    role = st.radio("Access level", ROLES, index=ROLES.index(old), horizontal=True,
                    disabled=own, key=token+"role")
    child = role == "Child"
    if child:
        st.caption("No sign-in. An authorised adult can reply for this child.")
        email, family = "", False
    else:
        st.caption({"Admin":"Full administration access.", "Editor":"Can edit group content and rosters.",
                    "Member":"Standard member access."}.get(role,""))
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
        confirm = st.checkbox(f"Confirm {role} access" + (" and remove the sign-in email" if child else ""),
                              key=token+"confirm_"+role)
    job = dict(operation="member",user_id=uid,household_id=hid,first_name=name.strip(),
               email=email.strip(),role=role,can_confirm_family=family,is_active=active)
    return job, bool(name.strip() and hid and confirm and (child or email.strip()))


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


def refresh_directory(token, close):
    # Closes the dialog and presses the hidden refresh button, so only the directory reruns.
    st.html(f"""<span hidden data-token="{token}"></span><script>
    if ({str(close).lower()}) {{
      var x = document.querySelector('[role="dialog"] button[aria-label="Close"]');
      if (x) x.click();
    }}
    document.querySelector(".st-key-fhRefresh button").click();
    </script>""", unsafe_allow_javascript=True)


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
        st.session_state.fhStale = True
        refresh_directory(token,True)
        return True


@st.dialog("Household & member details", on_dismiss="ignore")
def editor(actor, snapshot, mode, hid, uid, token):
    require_permission(actor,"manage_households")
    require_permission(actor,"manage_members")
    people, homes = snapshot
    h = homes.get(hid,{})
    heads = {"create":("＋","New household","Name the family, then add its people."),
             "home":("✎","Edit household","Update the name and hosting."),
             "add":("＋","Add member","Add an adult or a child."),
             "edit":("✎","Edit member","Update details and access."),
             "contact":("✉","Primary contact","Choose who to get in touch with.")}
    with st.container(key="fhEditor"):
        icon, label, hint = heads[mode]
        if h:
            label += " · " + h["display_name"]
        st.html(f'<div class="fh-context"><i aria-hidden="true">{icon}</i>'
                f'<div><b>{escape(label)}</b><small>{hint}</small></div></div>')
        if mode in ("create","home"):
            fresh = mode=="create"
            name = st.text_input("Household name",h.get("display_name",""),max_chars=80,
                                 placeholder="David & Sarah",key=token+"name")
            st.caption("Use first names only. For one person, enter their first name.")
            host = st.toggle("Willing to host gatherings",h.get("can_host",False),key=token+"host")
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
        if _delete_action(actor,snapshot,mode,hid,uid,token):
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
        st.session_state.fhPinned = hid
        st.session_state.fhNotice = {"create":"Household created. Add the first member.",
                                    "add":"Member added.","contact":"Primary contact updated."}.get(mode,"Changes saved.")
        if mode=="create":
            st.session_state.fhNewDirectory = True
            queue("add",hid)
        st.session_state.fhStale = True
        refresh_directory(token, mode!="create")


def member_row(actor, uid, p, h, standalone=False):
    tags = [p["role"]]
    if uid==actor["user_id"]:
        tags.append("You")
    if standalone:
        tags.append(h.get("display_name","Unassigned"))
    if h.get("primary_user_id")==uid:
        tags.append("Primary contact")
    if p["can_confirm_family"]:
        tags.append("Family RSVP")
    if not p["is_active"]:
        tags.append("Inactive")
    chips = "".join(f"<span>{escape(t)}</span>" for t in tags)
    tone = "child" if p["role"]=="Child" else ""
    with st.container(key="fhRow_"+uid):
        left, right = st.columns([5,1],vertical_alignment="center")
        left.html(f'<div class="fh-person"><i class="{tone}" aria-hidden="true">{escape(p["first_name"][:1].upper())}</i>'
                  f'<div><b>{escape(p["first_name"])}</b>{chips}</div></div>')
        right.button("Edit",key="fhEdit_"+uid,type="tertiary",icon=":material/edit:",
                     on_click=queue,args=("edit",p["household_id"],uid))


def adults(group):
    return [uid for uid,p in group.items() if p["is_active"] and p["role"]!="Child"]


def household_card(actor,hid,h,group):
    active = h["is_active"]
    contact = h.get("primary_user_id")
    eligible = adults(group)
    name = h["display_name"]
    if not active:
        status, tone = "Inactive","off"
    elif h["can_host"]:
        status, tone = "Volunteer host",""
    else:
        status, tone = "Not hosting","off"
    warn = "warn"
    if not group:
        detail = "No members yet"
    elif not eligible:
        detail = "No active adult"
    elif contact not in eligible:
        detail = "Choose a primary contact"
    else:
        detail, warn = "Contact · "+group[contact]["first_name"], ""
    with st.container(border=True,gap="small",key="fhCard_"+hid):
        st.html(f'<div class="fh-home"><i>{escape(name[:1].upper())}</i>'
                f'<div><b>{escape(name)}</b><small class="{warn}">{escape(detail)}</small></div>'
                f'<em class="{tone}">{status}</em></div>')
        with st.container(horizontal=True,gap="small",key="fhActions_"+hid):
            if active:
                st.button("Add member",key="fhAdd_"+hid,icon=":material/person_add:",
                          on_click=queue,args=("add",hid))
            st.button("Edit household",key="fhHome_"+hid,type="tertiary",icon=":material/edit:",
                      on_click=queue,args=("home",hid))
            if active and eligible:
                st.button("Change contact" if contact in eligible else "Set contact",
                          key="fhContact_"+hid,type="tertiary",icon=":material/contact_mail:",
                          on_click=queue,args=("contact",hid))
        for uid,p in sorted(group.items(),key=lambda item:(
                item[0]!=contact,not item[1]["is_active"],item[1]["first_name"].casefold())):
            member_row(actor,uid,p,h)


@st.fragment
def workspace(actor,snapshot):
    people, homes = snapshot
    state = st.session_state
    st.button("Refresh directory",key="fhRefresh")
    if state.pop("fhStale",False):
        try:
            fresh = read(get_database(),actor)
        except Exception:
            st.rerun()
        for dest,src in zip(snapshot,fresh):
            dest.clear()
            dest.update(src)
    notice = state.pop("fhNotice",None)
    if notice:
        st.toast(notice, icon="✅")
    if state.pop("fhNewDirectory",False):
        reset_filters()
        state.fhMode = "Households"
    groups = {k:{} for k in homes}
    for uid,p in people.items():
        groups.setdefault(p["household_id"],{})[uid] = p
    counts = [("Households",sum(h["is_active"] for h in homes.values())),
              ("Members",sum(p["is_active"] for p in people.values())),
              ("Hosts",sum(h["is_active"] and h["can_host"] for h in homes.values()))]
    with st.container(key="fhHub"):
        with st.container(horizontal=True,vertical_alignment="center"):
            st.html('<div class="fh-summary">'+''.join(
                f'<div><b>{n}</b>{label}</div>' for label,n in counts)+'</div>', width="stretch")
            st.button("New household",icon=":material/add:",type="primary",key="fhCreate",
                      on_click=queue,args=("create",))
        with st.container(key="fhModeWrap"):
            icons = {"Households":":material/home:","Members":":material/group:"}
            tab = st.radio("Directory",["Households","Members"],horizontal=True,
                           format_func=lambda t:f"{icons[t]} {t}",
                           label_visibility="collapsed",key="fhMode")
        by_home = tab=="Households"
        with st.container(key="fhTools"):
            search,filters = st.columns([2,1],gap="small")
            q = search.text_input("Search directory",placeholder="Household, first name or email",
                      icon=":material/search:",key="fhQuery",label_visibility="collapsed").strip().casefold()
            if by_home:
                choice = filters.selectbox("Filter households",["All households","Volunteer hosts",
                    "Needs attention","Inactive households"],key="fhHomesFilter",label_visibility="collapsed")
            else:
                choice = filters.selectbox("Filter members",["All members","Inactive members",*ROLES],
                                           key="fhPeopleFilter",label_visibility="collapsed")
        def matches(p):
            return q in (p["first_name"]+" "+(p.get("email") or "")).casefold()

        results = []
        if by_home:
            for hid,h in homes.items():
                members = groups[hid]
                if q and q not in h["display_name"].casefold() and not any(matches(p) for p in members.values()):
                    continue
                if choice=="Volunteer hosts" and not (h["can_host"] and h["is_active"]):
                    continue
                if choice=="Inactive households" and h["is_active"]:
                    continue
                if choice=="Needs attention" and (not h["is_active"] or h.get("primary_user_id") in adults(members)):
                    continue
                results.append(hid)
            results.sort(key=lambda k:(k!=state.get("fhPinned"),not homes[k]["is_active"],homes[k]["display_name"].casefold()))
        else:
            for uid,p in people.items():
                h = homes.get(p["household_id"],{})
                if q and not matches(p) and q not in h.get("display_name","").casefold():
                    continue
                if choice in ROLES and p["role"]!=choice:
                    continue
                if choice=="Inactive members" and p["is_active"]:
                    continue
                results.append(uid)
            results.sort(key=lambda k:people[k]["first_name"].casefold())
        if q or choice not in ("All households","All members"):
            with st.container(horizontal=True,vertical_alignment="center"):
                st.caption(f"{len(results)} matching " + ("households" if by_home else "members"))
                st.button("Clear filters",type="tertiary",on_click=reset_filters,key="fhReset")
        if by_home and choice=="Needs attention":
            st.caption("Active households missing an active adult or primary contact.")
        if not results:
            st.info("Start with New household, then add its first member." if not homes else
                    "No matches. Try a different search or filter.")
        elif by_home:
            with st.container(key="fhGrid"):
                for hid in results:
                    household_card(actor,hid,homes[hid],groups[hid])
        else:
            with st.container(border=True,gap="small",key="fhPeople"):
                for uid in results:
                    p = people[uid]
                    member_row(actor,uid,p,homes.get(p["household_id"],{}),True)
    task = state.pop("fhTask",None)
    if task:
        mode,hid,uid,token = task
        if (mode=="edit" and uid not in people) or (mode in ("home","add","contact") and hid not in homes):
            st.warning("The directory changed. Refresh to see the latest records.")
        else:
            editor(actor,snapshot,*task)


def render(user,slot,field):
    require_permission(user,"manage_households")
    require_permission(user,"manage_members")
    if not page_cache.hit("households",user):
        field.html(loading())
    try:
        snapshot = page_cache.fetch("households",user,lambda: read(get_database(),user))
    except (PermissionError,ValueError) as exc:
        field.error(str(exc))
        return
    except Exception:
        field.error("Could not open the directory. Check Google Sheets and select Refresh.")
        return
    with field.container():
        workspace(user,snapshot)