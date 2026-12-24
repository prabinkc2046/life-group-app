"""Household directory and inline family administration."""
from html import escape
import streamlit as st
from modules import page_cache
from modules.authentication import require_permission
from modules.database import get_database
from modules.households import create_household, update_household
from modules.members import read, save, ROLES

STYLE = """
<style>
.fh-title{font:700 clamp(25px,3vw,34px)/1.3 system-ui;color:#153d34;margin:6px 0 12px}
.fh-kicker{font:700 11px system-ui;color:#607970;letter-spacing:2px}
.fh-card{background:linear-gradient(118deg,#11483c,#226958);border-radius:18px;
padding:22px;color:white;overflow-wrap:anywhere}
.fh-card b{display:block;font-size:25px;line-height:1.25;margin:7px 0}
.fh-card small{color:#dcf4e7;letter-spacing:.05em}
.fh-person{display:flex;align-items:center;gap:12px;min-height:52px;color:#153d34;overflow-wrap:anywhere}
.fh-person i{flex:0 0 44px;height:44px;display:grid;place-items:center;border-radius:14px;
background:#e1f1e9;font:700 17px system-ui}
.fh-person small{display:block;color:#59746b}
.fh-chip{display:inline-block;background:#eef5ee;color:#255d4c;border-radius:24px;
font-size:14px;padding:6px 12px;margin:0 6px 6px 0}
.st-key-fhSearch input{font-size:16px}
.st-key-fhSearch [data-baseweb="input"]{border:1.5px solid #226958;border-radius:24px}
.st-key-fhList button{justify-content:flex-start;text-align:left;border-radius:12px}
.st-key-fhBusy button::before{content:'';width:14px;height:14px;border:2px solid currentColor;
border-right-color:transparent;border-radius:50%;margin-right:8px;animation:fhSpin .7s linear infinite}

/* Loading placeholders shaped like the real controls */
.fh-sk{height:14px;border-radius:8px;margin:0 0 12px;background:linear-gradient(100deg,#e1ebe6 25%,#f9fbf9 45%,#e1ebe6 65%);background-size:220%;animation:fhLoad 1.5s linear infinite}
.fh-row{display:flex;gap:12px;align-items:center;margin-bottom:14px}
.fh-row>.fh-sk{margin:0}
.fh-grow{flex:1}
.fh-grow .fh-sk:last-child{margin:0}
.fh-head{font:600 24px system-ui;color:#153d34;margin-bottom:16px}
@keyframes fhLoad{to{background-position:-220%}}
@keyframes fhSpin{to{transform:rotate(360deg)}}
@media(max-width:640px){.st-key-fhList{max-height:260px;overflow:auto}}
@media(prefers-reduced-motion:reduce){.fh-sk,.st-key-fhBusy button::before{animation:none}}
.fh-preview{display:grid;grid-template-columns:2fr 3fr;gap:16px;margin-top:16px}
.fh-preview section{border:1px solid #dce7e1;border-radius:16px;background:white;padding:16px;min-width:0;height:620px;overflow:hidden}
.fh-preview .fh-card .fh-sk{opacity:.5}
.fh-preview label{display:block;font-size:14px;color:#335248;margin:14px 0 6px}
.fh-control{padding:9px 14px;border-radius:12px;border:1px solid #cedfd7;color:#547367;margin-bottom:12px}
.fh-cta{background:#185c4a;color:white;text-align:center}
.fh-chip .fh-sk{display:inline-block;vertical-align:middle;margin:0 4px 0 0}
.fh-chip b{color:#104c3c;margin-right:4px}
.fh-card{background:radial-gradient(circle at 100% 10%,#377e67,transparent 54%),#104439}
.fh-person small{line-height:1.6}
.st-key-fhList button:hover{border-color:#358269}
@media(max-width:640px){.fh-preview{grid-template-columns:1fr}.fh-preview section:first-child{height:460px}}
</style>"""


def bar(width="100%", height=14, radius=8):
    return f'<div class="fh-sk" style="width:{width};height:{height}px;border-radius:{radius}px"></div>'


def skeleton(slot):
    with slot.container():
        st.html(STYLE + '<div class="fh-kicker">ADMINISTRATION</div><div class="fh-title">Households &amp; Members</div>')
        return st.empty()


def loading():
    # A single disposable element. No nested Streamlit columns or widgets.
    chips = "".join(f'<span class="fh-chip">{bar("20px",14)} {label}</span>'
                    for label in ("households","members","hosts"))
    rows = "".join(bar(w,22) for w in ("72%","55%","80%","60%"))
    people = "".join('<div class="fh-row">'+bar("44px",44,14)+
                     '<div class="fh-grow">'+bar(w)+bar("65%",10)+'</div></div>'
                     for w in ("35%","46%","28%"))
    return f"""<div role="status" aria-label="Loading household directory" aria-busy="true">
    {chips}<div class="fh-preview">
    <section><div class="fh-head">Directory</div>
    <div class="fh-control fh-cta">＋ New household</div>
    <label>Search</label><div class="fh-control">Name or email, then press Enter</div>
    <label>Filter by</label><div class="fh-control">All households</div>
    {bar("25%",12)}{rows}</section>
    <section><div class="fh-card"><small>HOUSEHOLD</small>{bar("56%",26)}{bar("37%",12)}</div>
    <div class="fh-row" style="margin-top:16px">
    <div class="fh-control fh-grow">Add member</div><div class="fh-control fh-grow">Edit home</div>
    <div class="fh-control fh-grow">Contact</div></div>{people}</section>
    </div></div>"""


def focus(hid, mode="view", uid=None):
    st.session_state.fh_focus = (hid,mode,uid)
    st.session_state.fh_rev = st.session_state.get("fh_rev",0)+1


def clear_search():
    st.session_state.fhSearch = ""


def submit(label):
    area = st.empty()
    with area.container():
        clicked = st.form_submit_button(label,type="primary",width="stretch")
    if clicked:
        with area.container(key="fhBusy"):
            st.form_submit_button("Saving…",disabled=True,width="stretch")
    return clicked


def home_form(home, token):
    fresh = not home
    st.subheader("New household" if fresh else "Household details")
    with st.form("family_"+token, border=False, enter_to_submit=False):
        name = st.text_input("Household name",home.get("display_name",""),placeholder="David & Sarah",
                             max_chars=80,help="First names only. Use & between names.")
        host = st.toggle("Available to host",home.get("can_host",False))
        active = True if fresh else st.toggle("Active household",home["is_active"])
        if fresh:
            st.caption("Next, add adults or children to this household.")
        if submit("Create & add members" if fresh else "Save household"):
            return dict(operation="home",name=name,host=host,active=active)


def person_form(actor, homes, hid, person, token):
    uid = person.get("user_id")
    own = uid == actor["user_id"]
    st.subheader("Edit member" if uid else "Add a member")
    old = person.get("role","Member")
    role = st.radio("Access",ROLES,index=ROLES.index(old),horizontal=True,disabled=own,key="access"+token)
    child = role=="Child"
    with st.form("person_"+token,border=False,enter_to_submit=False):
        name = st.text_input("First name",person.get("first_name",""),max_chars=50)
        if child:
            st.caption("Children have no login. An authorised adult can reply for them.")
            email,family = "",False
        else:
            email = st.text_input("Google account email",person.get("email",""),disabled=own,
                                  placeholder="name@gmail.com")
            family = st.checkbox("Can reply for the household",person.get("can_confirm_family",False))
        active = True
        if uid:
            choices = [k for k,h in homes.items() if h["is_active"]]
            hid = st.selectbox("Household",choices,index=choices.index(hid) if hid in choices else None,
                               format_func=lambda k:homes[k]["display_name"])
            active = st.toggle("Active member",person["is_active"],disabled=own)
        confirm = True
        if (uid and old != role) or (not uid and role=="Admin"):
            confirm = st.checkbox("Confirm "+role+" access"+(" and remove login email" if child else ""))
        if submit("Save member" if uid else "Add member"):
            if not confirm or not hid:
                return "Choose an active household and confirm the access change."
            return dict(operation="member",user_id=uid,household_id=hid,first_name=name,
                        email=email,role=role,can_confirm_family=family,is_active=active)


def directory(people, homes, hid):
    st.subheader("Directory")
    st.button("New household",icon=":material/add:",type="primary",width="stretch",
              on_click=focus,args=(None,"create"))
    search, reset = st.columns([5,1],vertical_alignment="bottom")
    reset.button("",icon=":material/close:",help="Clear search",on_click=clear_search)
    q = search.text_input("Search",placeholder="Name or email, then press Enter",
                      icon=":material/search:",key="fhSearch").strip().casefold()

    group = st.selectbox("Filter by",["All households","Volunteer hosts","Inactive households","All members",*ROLES])
    total = st.empty()
    selected = st.session_state.get("fh_focus",(None,"view",None))[2]
    with st.container(height=290,border=False,key="fhList"):
        count = 0
        by_member = group in ["All members",*ROLES]
        if by_member:
            for uid,p in sorted(people.items(),key=lambda pair:pair[1]["first_name"].casefold()):
                home = homes.get(p["household_id"],{}).get("display_name","Unassigned")
                if group in ROLES and p["role"]!=group:
                    continue
                if q not in (home+" "+p["first_name"]+" "+p["email"]).casefold():
                    continue
                label = p["first_name"]+" · "+home+(" · Inactive" if not p["is_active"] else "")
                st.button(label,key="pickUser"+uid,width="stretch",icon=":material/person:",
                          type="primary" if uid==selected else "secondary",
                          on_click=focus,args=(p["household_id"],"edit",uid))
                count += 1
        else:
            for k,h in homes.items():
                if group=="Volunteer hosts" and not (h["can_host"] and h["is_active"]):
                    continue
                if group=="Inactive households" and h["is_active"]:
                    continue
                members = [p for p in people.values() if p["household_id"]==k]
                if q not in (h["display_name"]+" "+" ".join(p["first_name"]+" "+p["email"] for p in members)).casefold():
                    continue
                active = sum(p["is_active"] for p in members)
                detail = f"{active} active" if h["is_active"] else "Inactive"
                st.button(h["display_name"]+"  ·  "+detail,key="pickHome"+k,width="stretch",
                          icon=":material/home:",
                          type="primary" if k==hid else "secondary",on_click=focus,args=(k,))
                count += 1
        if not count:
            st.info("No matches. Try another search or filter." if q else
                    "Nothing in this list. Try another filter or create a household.",
                    icon=":material/search_off:")
    noun = "member" if by_member else "household"
    total.caption(f"{count} {noun}{'' if count==1 else 's'}" + (" found" if q else ""))


def details(actor, people, homes, hid, mode, uid):
    home = homes.get(hid,{})
    token = str(st.session_state.get("fh_rev",0))+"_"+str(hid)+"_"+str(uid)
    if mode=="create":
        if homes:
            st.button("Back to directory",icon=":material/arrow_back:",on_click=focus,args=(next(iter(homes)),))
        return home_form({},token)
    members = {k:p for k,p in people.items() if p["household_id"]==hid}
    contact = home.get("primary_user_id")
    host = "Inactive" if not home.get("is_active") else "Volunteer host" if home["can_host"] else "Not hosting"
    name = escape(home.get("display_name","Unassigned"))
    primary = escape(members.get(contact,{}).get("first_name","Unassigned"))
    st.html(f'<div class="fh-card"><small>HOUSEHOLD</small><b>{name}</b>{host} · {len(members)} listed · Primary contact — {primary}</div>')
    if mode!="view":
        st.button("Back to household",icon=":material/arrow_back:",on_click=focus,args=(hid,))
        if mode=="home":
            return home_form(home,token)
        if mode in ("add","edit"):
            return person_form(actor,homes,hid,people.get(uid,{}),token)
        choices = [k for k,p in members.items() if p["is_active"] and p["role"]!="Child"]
        if not choices:
            st.info("Add an active adult first.")
            return
        st.subheader("Primary contact")
        with st.form("contact"+token,border=False):
            chosen = st.selectbox("Primary contact",choices,index=choices.index(contact) if contact in choices else 0,
                 format_func=lambda k:members[k]["first_name"]+" · "+members[k]["email"],
                 label_visibility="collapsed")
            if submit("Save contact"):
                return dict(operation="contact",household_id=hid,user_id=chosen)
        return
    a,b,c = st.columns(3)
    for col,label,action,icon in [(a,"Add member","add","person_add"),(b,"Edit home","home","home"),
                                  (c,"Contact","contact","contact_mail")]:
        col.button(label,width="stretch",type="primary" if action=="add" else "secondary",
                   icon=f":material/{icon}:",
                   disabled=action!="home" and not home.get("is_active"),on_click=focus,args=(hid,action))
    if not members:
        st.info("No members yet. Use Add member to add the first person.")
    for k,p in sorted(members.items(),key=lambda pair:(pair[0]!=contact,not pair[1]["is_active"],pair[1]["first_name"].casefold())):
        label = escape(p["first_name"])
        tags = [p["role"]]
        if k==contact:
            tags.append("Primary contact")
        if p["can_confirm_family"]:
            tags.append("Family RSVP")
        if not p["is_active"]:
            tags.append("Inactive")
        with st.container(border=True):
            left,right = st.columns([4,1],vertical_alignment="center")
            left.html(f'<div class="fh-person"><i>{escape(p["first_name"][:1])}</i><div><b>{label}</b><small>{escape(" · ".join(tags))}</small></div></div>')
            right.button("Edit",key="editPerson"+k,width="stretch",on_click=focus,args=(hid,"edit",k))


@st.fragment
def workspace(actor,snapshot):
    people, raw = snapshot
    homes = dict(sorted(raw.items(),key=lambda pair:pair[1]["display_name"].casefold()))
    hid,mode,uid = st.session_state.get("fh_focus",(None,"view",None))
    if mode!="create" and not (mode=="edit" and uid in people) and hid not in homes:
        hid,mode,uid = next(iter(homes),None),"view" if homes else "create",None
    if mode=="edit" and uid not in people:
        mode,uid = "view",None
    counts = [("households",sum(h["is_active"] for h in homes.values())),
              ("members",sum(p["is_active"] for p in people.values())),
              ("hosts",sum(h["is_active"] and h["can_host"] for h in homes.values()))]
    st.html("".join(f'<span class="fh-chip"><b>{n}</b> {text}</span>' for text,n in counts))
    left,right = st.columns([2,3])
    with left.container(border=True,key="fhDirectory"):
        directory(people,homes,hid)
    with right.container(border=True,height=620,key="fhDetails"):
        job = details(actor,people,homes,hid,mode,uid)
    if not job:
        return
    try:
        if isinstance(job,str):
            raise ValueError(job)
        if mode=="create":
            hid = create_household(job["name"],job["host"],actor)
        elif mode=="home":
            update_household(hid,job["name"],job["host"],job["active"],actor,homes[hid]["updated_at"])
        else:
            save(actor,snapshot,job)
            hid = job["household_id"]
    except PermissionError:
        st.rerun()
    except ValueError as exc:
        st.toast(str(exc),icon="⚠️")
    except Exception:
        st.toast("Save unconfirmed. Refresh before retrying.",icon="⚠️")
    else:
        focus(hid,"add" if mode in ("create","add") else "view")
        try:
            fresh = read(get_database(),actor)
        except Exception:
            st.rerun()
        for dest,src in zip(snapshot,fresh):
            dest.clear()
            dest.update(src)
        st.toast("Member added. Add another or return to the household." if mode=="add" else "Saved.",icon="✅")
    st.rerun(scope="fragment")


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
    field.empty()
    with field.container():
        workspace(user,snapshot)