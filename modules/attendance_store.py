"""Read and update individual RSVPs, including authorised family replies."""
from datetime import datetime
from threading import Lock
from modules.database import get_database, is_true
from modules.households import append_request, generate_id, AUDIT_HEADERS, HOUSEHOLD_HEADERS
from modules.members import FIELDS, records
from modules.schedule import rows, MEETING, today, ZONE, patch

ATTENDANCE = "attendance_id meeting_id user_id household_id response confirmed_by updated_at".split()
YES, NO, PENDING = "Coming", "Not coming", "Pending"
_WRITE = Lock()


def read(db, actor):
    ranges = ["Users!A:I","Households!A:G","Meetings","Attendance!A:G",
              "Settings!A:B","Audit_Log!A1:G1"]
    u,h,m,a,s,log = [v.get("values",[]) for v in db.values_batch_get(ranges)["valueRanges"]]
    users = records(u,FIELDS)
    me = users.get(actor["user_id"])
    if (not me or not me["is_active"] or me["role"] not in ("Member","Admin","Editor")
        or me["role"]!=actor["role"] or me["email"].strip().lower()!=actor["email"].strip().lower()):
        raise PermissionError("Your access changed. Sign in again.")
    if log != [AUDIT_HEADERS]:
        raise ValueError("Check the Audit_Log worksheet headers.")
    homes = records(h,HOUSEHOLD_HEADERS)
    people = {k:p for k,p in users.items() if p["is_active"]}
    for person in people.values():
        person.pop("email",None)
    hid = me["household_id"]
    family = {actor["user_id"]}
    settings = {row[0]:row[1] for row in s[1:] if len(row)>=2}
    if (hid and homes.get(hid,{}).get("is_active") and me["can_confirm_family"]
            and is_true(settings.get("family_attendance",False))):
        family.update(k for k,p in people.items() if p["household_id"]==hid)
    if not m or m[0][:12]!=MEETING:
        raise ValueError("Check the Meetings headers.")
    # Only select the public roster columns. Never send planner notes to this view.
    public = [r[:12] for r in m]
    calendar = rows(public, MEETING)
    states = {r["meeting_date"]: r["status"] for r in calendar.values()}
    meetings = {k:r for k,r in calendar.items()
                if r["status"]=="Scheduled" and r["meeting_date"]>=today().isoformat()}
    for key in ("second_food_household_id", "co_leader_user_id"):
        if key in m[0]:
            column = m[0].index(key)
            for meeting in meetings.values():
                cells = m[meeting["_row"]-1]
                meeting[key] = cells[column] if len(cells)>column else ""
    replies = {}
    for r in rows(a,ATTENDANCE).values():
        pair = r["meeting_id"],r["user_id"]
        if pair[0] not in meetings or pair[1] not in people:
            continue
        if pair in replies:
            raise ValueError("Duplicate attendance records. Check the Attendance worksheet.")
        status = str(r["response"]).strip().lower().replace("_"," ")
        if status in ("yes","coming","attending"):
            r["response"] = YES
        elif status in ("no","not coming","not attending","declined","away"):
            r["response"] = NO
        elif status in ("","pending"):
            r["response"] = PENDING
        else:
            raise ValueError("Check the response in Attendance row "+str(r["_row"]))
        replies[pair] = r
    return dict(states=states,people=people,homes=homes,meetings=meetings,family=family,replies=replies)


def status(data,mid,uid):
    return data["replies"].get((mid,uid),{}).get("response",PENDING)


def totals(data,mid):
    yes = [uid for uid in data["people"] if status(data,mid,uid)==YES]
    children = sum(data["people"][uid]["role"]=="Child" for uid in yes)
    no = sum(status(data,mid,uid)==NO for uid in data["people"])
    return len(yes),len(yes)-children,children,no,len(data["people"])-len(yes)-no


def save(actor, snapshot, mid, targets, answer):
    if answer not in (YES,NO) or not targets:
        raise ValueError("Choose a response.")
    with _WRITE:
        db = get_database()
        data = read(db,actor)
        if mid not in data["meetings"] or data["meetings"][mid]!=snapshot["meetings"].get(mid):
            raise ValueError("This meeting changed. Refresh and check the date.")
        if not set(targets)<=data["family"] or data["family"]!=snapshot["family"]:
            raise PermissionError("Household access changed. Refresh before replying.")
        sheet = db.worksheet("Attendance")
        audit = db.worksheet("Audit_Log")
        stamp = datetime.now(ZONE).isoformat(timespec="microseconds")
        requests = []
        for uid in sorted(set(targets)):
            old = data["replies"].get((mid,uid))
            if old!=snapshot["replies"].get((mid,uid)):
                raise ValueError("Someone just changed a reply. Refresh to review it first.")
            if old and old["response"]==answer:
                continue
            rid = old["attendance_id"] if old else generate_id("RSVP")
            values = [rid,mid,uid,data["people"][uid]["household_id"],answer,actor["user_id"],stamp]
            requests.append(patch(sheet,old["_row"],0,values) if old else append_request(sheet,values))
            log = [generate_id("LOG"),stamp,actor["user_id"],"UPDATE_RSVP","Attendance",rid,
                   f"Meeting {mid}, member {uid}, {answer}"]
            requests.append(append_request(audit,log))
        if requests:
            db.batch_update({"requests":requests})
