"""Final review and a single Google Sheets batch for approved roster imports."""
from copy import deepcopy
from datetime import datetime
import re
from threading import Lock
from uuid import uuid4
import streamlit as st
from modules import roster as ro
from modules.database import get_database
from modules.roster_review import live_admin
from modules.households import append_request, generate_id

_LOCK = Lock()


def snapshot(owner):
    if not owner or live_admin() != owner:
        raise PermissionError("Sign in as the original administrator.")
    actor = dict(user_id=owner, role="Admin", email=st.user["email"].strip().lower())
    return ro.read(get_database(), actor)


def norm(name):
    return tuple(sorted(" ".join(p.split()) for p in
                        re.split(r"\s*(?:&|/|\+|\band\b)\s*",name.casefold()) if p.strip()))


def plan(data, original, selected, allow_hosts, overwrite, ids):
    db = deepcopy(original)
    homes, people = db["homes"], db["people"]
    new, members, changes, errors, report, directory = {}, {}, {}, [], [], []
    mapping = {}
    host_refs = {k for i,e in enumerate(data["events"]) if i in selected for k in e["host"]}
    def fresh(key, prefix):
        if key not in ids:
            ids[key] = generate_id(prefix)
        return ids[key]

    for h in data["households"]:
        name, ref, hid = h["name"].strip(), h["id"], h.get("existing_id")
        if not name or not h["members"] or any(not n.strip() for n in h["members"]):
            errors.append(f"Check household and member names for {name or 'unnamed household'}.")
            continue
        if hid:
            if not homes.get(hid,{}).get("is_active") or hid in mapping.values():
                errors.append(f"Check the directory link for {name}.")
                continue
        else:
            if any(norm(x["display_name"])==norm(name) for x in homes.values()):
                errors.append(f"{name} already exists. Link it in Edit or check inactive households.")
                continue
            hid = fresh(("home",ref),"HH")
            if hid in homes:
                errors.append("Household ID changed. Restart review.")
                continue
            new[hid] = homes[hid] = dict(display_name=name,is_active=True,
                                         can_host=allow_hosts and ref in host_refs)
        mapping[ref] = hid
        added, kept = [], []
        seen = set()
        for raw in h["members"]:
            person = raw.strip()
            key = person.casefold()
            matches = [p for p in people.values() if p["household_id"]==hid
                       and p["first_name"].strip().casefold()==key]
            if key in seen or len(matches)>1 or (matches and not matches[0]["is_active"]):
                errors.append(f"Resolve duplicate or inactive member {person} in {name}.")
            elif matches:
                kept.append(person)
            else:
                uid = fresh(("person",ref,key),"USR")
                if uid in people:
                    errors.append("Member ID changed. Restart review.")
                    continue
                members[uid] = people[uid] = dict(first_name=person,role="Member",
                                                  household_id=hid,is_active=True)
                added.append(person)
            seen.add(key)
        directory.append({"Uploaded":name,"Household":homes[hid]["display_name"],
                          "Action":"Create" if hid in new else "Keep",
                          "Add members":", ".join(added),"Keep members":", ".join(kept),
                          "New volunteer":"Yes" if hid in new and new[hid]["can_host"] else ""})

    used = set()
    for i,e in enumerate(data["events"]):
        day = e["date"]
        if i not in selected or e["kind"]!="meeting":
            continue
        matches = [m for m in db["events"].values() if m["meeting_date"]==day]
        if not day.startswith(str(data["selected_year"])+"-") or len(matches)!=1 or not ro.editable(matches[0]):
            errors.append(f"{day or e['raw_date']} · No unique upcoming scheduled meeting in this year.")
            continue
        m = matches[0]
        mid = m["meeting_id"]
        if mid in used:
            errors.append(f"{day} · Listed twice. Edit one row and leave it out of the import.")
            continue
        used.add(mid)
        if any(len(e[k])!=n for k,n in (("host",1),("study",1),("snacks",2))):
            errors.append(f"{day} · Complete all duties.")
            continue
        try:
            host,study,a,b = [mapping[x] for x in e["host"]+e["study"]+e["snacks"]]
        except KeyError:
            errors.append(f"{day} · Check household links.")
            continue
        old = ro.current(m)
        note = e["note"].strip() or old[5]
        values = (host,"HH:"+study,a,"",b,note)
        if old==values:
            action = "Unchanged"
        else:
            problems = ro.issues(db,m,values)
            conflict = any(x and x!=y for x,y in zip(old,values))
            if conflict and not overwrite:
                problems.append("Approve replacement or leave this date out")
            errors.extend(f"{day} · {p}" for p in problems)
            action = "Replace" if conflict else "Assign"
            changes[mid] = values
        def describe(v):
            return " / ".join(ro.label(db,j,v[j]) for j in (0,1,2,4))
        report.append({"Date":day,"Action":action,"Hosting":homes[host]["display_name"],
                       "Study":homes[study]["display_name"],
                       "Snacks":" · ".join(homes[x]["display_name"] for x in (a,b)),
                       "Notes":note,"Previous duties":describe(old) if any(old[:5]) else "",
                       "Previous second lead":old[3],"Previous notes":old[5]})
    if not report:
        errors.append("Select at least one scheduled meeting.")
    if not (new or members or changes):
        errors.append("No changes to import.")
    return dict(new=new,members=members,changes=changes,errors=errors,report=report,directory=directory)


def save(owner, before, data, args, approved):
    with _LOCK:
        db = get_database()
        sheets = {name:db.worksheet(name) for name in ("Users","Households","Meetings","Audit_Log")}
        current = snapshot(owner)
        if current!=before:
            raise ValueError("Google Sheets changed. Return to the roster and review again.")
        p = plan(data,current,*args)
        if p["errors"] or p!=approved:
            raise ValueError("The proposal changed. Review it again.")
        stamp = datetime.now(ro.ZONE).isoformat(timespec="microseconds")
        req = []
        def audit(sheet,key,detail):
            req.append(append_request(sheets["Audit_Log"],[generate_id("LOG"), stamp, owner,
                       "ROSTER_IMPORT",sheet,key,detail]))
        for hid,h in p["new"].items():
            req.append(append_request(sheets["Households"],[hid,h["display_name"],"",
                        h["can_host"],True,stamp,stamp]))
            audit("Households",hid,"Created household")
        for uid,u in p["members"].items():
            req.append(append_request(sheets["Users"],[uid,u["first_name"],"","Member",
                        u["household_id"],True,False,stamp,stamp]))
            audit("Users",uid,"Created member without login")
        sheet = sheets["Meetings"]
        if p["changes"] and not current["extended"]:
            if sheet.col_count<15:
                req.append({"appendDimension":{"sheetId":sheet.id,"dimension":"COLUMNS",
                                                "length":15-sheet.col_count}})
            req.append(ro.patch(sheet,1,12,ro.EXTRA))
        for mid,v in p["changes"].items():
            m = current["events"][mid]
            req.extend([ro.patch(sheet,m["_row"],3,list(v[:3])),
                        ro.patch(sheet,m["_row"],11,[stamp,*v[3:]])])
            audit("Meetings",mid,f"{ro.current(m)[:5]} to {v[:5]}")
        db.batch_update({"requests":req})


def _details(rows, title):
    from html import escape
    parts = []
    for row in rows:
        values = "".join(f"<dt>{escape(k)}</dt><dd>{escape(str(v))}</dd>"
                         for k,v in row.items() if k!=title and v and
                         not (k=="Uploaded" and v==row.get("Household")))
        parts.append(f'<section class="riDetail"><strong>{escape(row[title])}</strong>'
                     f'<dl>{values}</dl></section>')
    st.html("".join(parts))


def inline_import(s,action):
    from views.roster_bulk_upload import working
    def disabled():
        action.button("Import roster",type="primary",disabled=True,key="riBlocked")
    if "snapshot" not in s:
        try:
            s["snapshot"]=snapshot(s["owner"])
            s["run"]=uuid4().hex
            s["ids"]={}
        except (PermissionError,ValueError) as exc:
            disabled()
            st.error(str(exc))
            return
        except Exception:
            disabled()
            st.error("Could not read the roster. Check your connection and roster modules.")
            return
    data, snap, key = s["data"],s["snapshot"],s["run"]
    rows = data["events"]
    year = str(data["selected_year"])
    available = [m["meeting_date"] for m in snap["events"].values() if ro.editable(m)]
    # Every upcoming scheduled date is included unless it was left out in Edit duties.
    selected = [i for i,e in enumerate(rows) if e["kind"]=="meeting" and not e.get("skip")
                and e["date"] in available and e["date"].startswith(year+"-")]
    skipped = len(rows)-len(selected)
    if not selected:
        disabled()
        st.info(f"No upcoming scheduled dates in {year} to import.")
        return
    refs = {h for i in selected for h in rows[i]["host"]}
    volunteers = [h["name"] for h in data["households"] if not h.get("existing_id") and h["id"] in refs]
    # Compute the potential changes for review. Save uses the actual approvals below.
    p = plan(data,snap,set(selected),True,True,s["ids"])
    conflicts = [r for r in p["report"] if r["Action"]=="Replace"]
    st.caption(f"{len(p['changes'])} meeting updates · {skipped} skipped · "
               f"{len(p['new'])} new households · {len(p['members'])} new adults")
    if p["new"] or p["members"]:
        with st.expander("Directory changes"):
            st.caption("All reviewed households are included, even for skipped dates. New adults have no login.")
            _details(p["directory"],"Household")
    if p["errors"]:
        disabled()
        errors = list(dict.fromkeys(p["errors"]))
        st.warning(errors[0])
        if len(errors)>1:
            with st.expander(f"{len(errors)-1} more to check"):
                for issue in errors[1:]:
                    st.text(issue)
        return
    token = key + s["version"] + str(selected)
    consent = not volunteers or st.checkbox("These households agreed to host · "+", ".join(volunteers),
                                              key=token+"hosts")
    overwrite = False
    if conflicts:
        with st.expander(f"Existing duties or notes · {len(conflicts)} meetings"):
            _details(conflicts,"Date")
        overwrite = st.checkbox("Replace these existing assignments or notes",key=token+"overwrite")
    ready = consent and (not conflicts or overwrite)
    busy = st.empty()
    if action.button("Import roster",type="primary",disabled=not ready,key="riPublish"):
        try:
            with working(busy,"riPublish"):
                save(s["owner"],snap,data,(set(selected),consent,overwrite,s["ids"]),p)
        except (ValueError,PermissionError) as exc:
            st.error(str(exc))
            return
        except Exception:
            st.error("Save could not be confirmed. Check Sheets before retrying.")
            return
        s["stage"]="saved"
        s.pop("snapshot",None)
        s["message"]=f"Roster imported · {len(p['changes'])} meetings updated"
        if s.get("integrated"):
            from modules import page_cache
            page_cache.clear()
        st.rerun()  # reload once so the roster shows the imported duties