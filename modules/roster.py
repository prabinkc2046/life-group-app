"""Roster assignments. Preserve the original 12 columns and extend Meetings on first save."""
import json
import re
from datetime import datetime
from modules.database import get_database
from modules.households import HOUSEHOLD_HEADERS, AUDIT_HEADERS, append_request, generate_id
from modules.members import FIELDS, records
from modules.schedule import MEETING, ZONE, rows, events, patch, today

EXTRA = ["co_leader_user_id","second_food_household_id","roster_notes"]
DUTIES = ("Host", "Study household", "Snacks 1", "Previous second lead", "Snacks 2", "Notes")
ROLE = (0,1,2,1,2)
KEYS = ("host_household_id", "leader_user_id", "food_household_id",*EXTRA)
ADULTS = ("Admin", "Editor", "Member")


def preferences(log, people):
    latest = {}
    for row in reversed(log):
        if len(row)>=7 and row[3]=="HOUSEHOLD_STUDY_OPTOUT":
            return set(json.loads(row[6]))
        if len(row)>=7 and row[3]=="ROTATION_RULES" and row[5] not in latest:
            latest[row[5]]=json.loads(row[6])
    # Start conservatively until an editor reviews earlier exemptions.
    skipped=set()
    for old in latest.values():
        skipped.update(old.get("except",[]))
        skipped.update(people[k]["household_id"] for k in old.get("no_leads",[]) if k in people)
    return skipped-{""}


def lead_home(data, value):
    if value.startswith("HH:"):
        return value[3:]
    return data["people"].get(value,{}).get("household_id") or value


def read(db, actor):
    ranges = ["Meetings","Users!A:I","Households!A:G","Attendance!A:E","Audit_Log!A1:G1"]
    resp = db.values_batch_get(ranges)
    m,u,h,a,log = [r.get("values",[]) for r in resp["valueRanges"]]
    people = records(u,FIELDS)
    me = people.get(actor["user_id"])
    if (not me or not me["is_active"] or me["role"] not in ADULTS
        or me["role"] != actor["role"] or me["email"].strip().lower()!=actor["email"].lower()):
        raise PermissionError("Your access changed. Refresh the app.")
    if log != [AUDIT_HEADERS] or not a or a[0][:5]!=[
        "attendance_id","meeting_id","user_id","household_id","response"]:
        raise ValueError("Check Attendance and Audit_Log headers.")
    homes = records(h,HOUSEHOLD_HEADERS)
    away = {(r[1],r[2]) for r in a[1:] if len(r)>=5 and
            r[4].strip().casefold().replace("_"," ") in ("not coming","no","declined","not attending","away")}
    for p in people.values():
        p.pop("email",None)
    if not m or m[0][:12]!=MEETING:
        raise ValueError("Check the original Meetings headers in A:L.")
    extended = m[0][12:15]==EXTRA
    if not extended and any(any(row[12:15]) for row in m):
        raise ValueError("Meetings M:O already contains other data. No changes made.")
    table = [MEETING+EXTRA] + [r[:15] for r in m[1:]]
    meetings = rows(table, MEETING+EXTRA)
    if actor["role"]=="Member":
        for item in meetings.values():
            item["roster_notes"] = ""
    excluded = set()
    if actor["role"] in ("Editor","Admin"):
        excluded = preferences(db.worksheet("Audit_Log").get("A2:G"),people)
    return dict(events=meetings,people=people,homes=homes,away=away,extended=extended,excluded=excluded)


def editable(m):
    return m["status"]=="Scheduled" and m["meeting_date"]>=today().isoformat()


def current(m):
    return tuple(m.get(k,"") for k in KEYS)


def absent(data, note):
    # Only unambiguous first names in complete "Name/Name away" clauses.
    result = set()
    for clause in re.split(r"[;\n]",note):
        head,sep,tail = clause.strip().casefold().rpartition(" away")
        if not sep or tail:
            continue
        for part in re.split(r"[/&,]| and ",head):
            matches = [uid for uid,p in data["people"].items()
                       if p["first_name"].casefold()==part.strip() and p["is_active"]]
            if len(matches)==1:
                result.add(matches[0])
    return result


def options(data, mid, note=None):
    if note is None:
        note = data["events"].get(mid,{}).get("roster_notes","")
    missing = absent(data,note)
    homes = data["homes"]
    adults = {k:p for k,p in data["people"].items() if p["role"] in ADULTS and p["is_active"]
              and k not in missing and (mid,k) not in data["away"]}
    food = {p["household_id"] for p in adults.values() if homes.get(p["household_id"],{}).get("is_active")}
    return ({h for h in food if homes[h]["can_host"]},{"HH:"+h for h in food-data.get("excluded",set())},food)


def label(data, i, key):
    if i==5:
        return key or "—"
    i = ROLE[i]
    if not key:
        return "Unassigned"
    hid = lead_home(data,key) if i==1 else key
    return data["homes"].get(hid,{}).get("display_name","Unknown household")


def household(data,i,key):
    return lead_home(data,key) if ROLE[i]==1 else key


def issues(data, m, assignments):
    if not editable(m):
        return ["Date is past, cancelled or off."]
    pools = options(data,m["meeting_id"],assignments[5])
    errors = [f"{DUTIES[i]} is unavailable or ineligible" for i,k in enumerate(assignments[:5])
              if k and k not in pools[ROLE[i]]]
    if assignments[3]:
        errors.append("Choose one household to lead the study.")
    if not all(assignments[i] for i in (0,1,2,4)):
        errors.append("Choose a host, a study household and two snack households.")
    elif assignments[2]==assignments[4]:
        errors.append("Choose two different snack households.")
    if len(assignments[5])>1000:
        errors.append("Limit roster notes to 1,000 characters.")
    return errors


def overlap(data, values):
    duties = {(household(data,i,k),ROLE[i]) for i,k in enumerate(values[:5]) if k}
    return len({h for h,_ in duties})<len(duties)


def pending_decision(m):
    note = m.get("roster_notes","").casefold()
    return any(word in note for word in ("undecided","tentative","tbc","to be confirmed"))


def commit(actor, snapshot, changes, source):
    if actor["role"] not in ("Admin","Editor"):
        raise PermissionError("Roster editing requires Admin or Editor access.")
    if not changes:
        raise ValueError("No changes to save.")
    db = get_database()
    fresh = read(db,actor)
    if fresh!=snapshot:
        raise ValueError("Data changed. Refresh and review your plan again.")
    sheet = db.worksheet("Meetings")
    audit = db.worksheet("Audit_Log")
    stamp = datetime.now(ZONE).isoformat(timespec="microseconds")
    requests = []
    for mid, values in changes.items():
        m = fresh["events"][mid]
        if len(values)!=6 or issues(fresh,m,values):
            raise ValueError(f"Check assignments for {m['meeting_date']} before saving.")
        if current(m)==tuple(values):
            continue
        fields = ["Roster notes changed" if i==5 else f"{DUTIES[i]} {old or '-'} to {new or '-'}"
                  for i,(old,new) in enumerate(zip(current(m),values)) if old!=new]
        log = [generate_id("LOG"),stamp,actor["user_id"],"ROSTER_"+source,
               "Meetings",mid,", ".join(fields)]
        requests.extend([patch(sheet,m["_row"],3,list(values[:3])),patch(sheet,m["_row"],11,[stamp,*values[3:]]),
                         append_request(audit,log)])
    if not requests:
        raise ValueError("These assignments are already saved.")
    if not fresh["extended"]:
        setup = []
        if sheet.col_count<15:
            setup.append({"appendDimension":{"sheetId":sheet.id,"dimension":"COLUMNS","length":15-sheet.col_count}})
        requests = setup + [patch(sheet,1,12,EXTRA)] + requests
    db.batch_update({"requests":requests})