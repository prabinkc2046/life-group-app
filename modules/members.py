"""Google Sheets access for the administrator's member directory."""
import re
from datetime import datetime
from zoneinfo import ZoneInfo
from modules.database import get_database, is_true
from modules.households import (
    HOUSEHOLD_HEADERS, AUDIT_HEADERS, append_request, build_cells, generate_id,
)

FIELDS = "user_id first_name email role household_id is_active can_confirm_family created_at updated_at".split()
ROLES = ["Member", "Editor", "Admin", "Child"]
BRISBANE = ZoneInfo("Australia/Brisbane")


def records(values, fields):
    if not values or values[0] != fields:
        raise ValueError("Unexpected sheet columns. Check the database headers.")
    result = {}
    for number, row in enumerate(values[1:], 2):
        if not any(row):
            continue
        if not row[0] or row[0] in result:
            raise ValueError("Missing or duplicate record ID. Check the spreadsheet.")
        item = dict.fromkeys(fields, "")
        item.update(zip(fields, row))
        item["_row"] = number
        for key in ("is_active", "can_confirm_family", "can_host"):
            if key in item:
                item[key] = is_true(item[key])
        result[row[0]] = item
    return result


def read(db, actor):
    # One batch read. Preserve row numbers even if the sheet has blank rows.
    ranges = db.values_batch_get(["Users!A:I", "Households!A:G", "Audit_Log!A1:G1"])
    users, homes, audit = [v.get("values", []) for v in ranges["valueRanges"]]
    people = records(users, FIELDS)
    me = people.get(actor["user_id"])
    if (not me or not me["is_active"] or me["role"] != "Admin" or
            me["email"].strip().lower() != actor["email"].strip().lower()):
        raise PermissionError("Administrator access required.")
    if audit != [AUDIT_HEADERS]:
        raise ValueError("Check the Audit_Log headers.")
    return people, records(homes, HOUSEHOLD_HEADERS)


def patch(sheet, number, start, values):
    return {"updateCells": {
        "start": {"sheetId": sheet.id, "rowIndex": number - 1, "columnIndex": start},
        "rows": [{"values": build_cells(values)}], "fields": "userEnteredValue"}}


def save(actor, snapshot, job):
    db = get_database()
    people, homes = read(db, actor)
    prior, prior_homes = snapshot
    hid = job["household_id"]
    home = homes.get(hid)
    if not home or not home["is_active"] or home != prior_homes.get(hid):
        raise ValueError("Household changed or inactive. Refresh and check your selection.")
    uid = job.get("user_id")
    old = people.get(uid)
    if uid and (not old or old != prior.get(uid)):
        raise ValueError("Member changed since you opened this page. Refresh before editing.")
    now = datetime.now(BRISBANE)
    stamp = now.isoformat(timespec="microseconds")
    if job["operation"] == "contact":
        if (not old or not old["is_active"] or old["role"] not in ROLES[:3]
                or old["household_id"] != hid):
            raise ValueError("Choose an active adult in this household.")
        sheet = db.worksheet("Households")
        changes = [patch(sheet, home["_row"], 2, [uid]), patch(sheet, home["_row"], 6, [stamp])]
        action, target, detail = "ASSIGN_PRIMARY_CONTACT", hid, "Primary contact " + uid
    else:
        name = job["first_name"].strip()
        if not re.fullmatch(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*", name) or len(name) > 50:
            raise ValueError("Enter a first name only, such as Jo or Anne-Marie.")
        role = job["role"]
        active = job["is_active"]
        child = role == "Child"
        if role not in ROLES:
            raise ValueError("Select a valid role.")
        email = "" if child else job["email"].strip().lower()
        if not child and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise ValueError("Enter the Google email this person will use to sign in.")
        if email and any(k != uid and p["email"].strip().lower() == email for k,p in people.items()):
            raise ValueError("Email already registered. Check inactive accounts too.")
        if uid == actor["user_id"] and (not active or role != "Admin" or email != actor["email"].lower()):
            raise ValueError("Another administrator must change your own login or access.")
        if old and (not active or child or hid != old["household_id"]):
            if any(h["primary_user_id"] == uid for h in homes.values()):
                raise ValueError("Assign a different primary contact first.")
        if old and (child or not active):
            meetings = db.worksheet("Meetings").get_all_records(numericise_ignore=["all"])
            if any(uid in (m["leader_user_id"],m.get("co_leader_user_id")) and m["status"] not in ("Cancelled", "Week Off")
                   and str(m["meeting_date"]) >= now.date().isoformat() for m in meetings):
                raise ValueError("Reassign upcoming leadership duties first.")
        uid = uid or generate_id("USR")
        sheet = db.worksheet("Users")
        row = [uid, name, email, role, hid, active, bool(job["can_confirm_family"] and not child),
               old["created_at"] if old else stamp, stamp]
        if old:
            action = "UPDATE_MEMBER"
            if active != old["is_active"]:
                action = "REACTIVATE_MEMBER" if active else "DEACTIVATE_MEMBER"
            changes = [patch(sheet, old["_row"], 0, row)]
        else:
            action = "CREATE_MEMBER"
            changes = [append_request(sheet, row)]
        target, detail = uid, f"Role {role}, household {hid}, active {active}"
    log = [generate_id("LOG"), stamp, actor["user_id"], action, sheet.title, target, detail]
    changes.append(append_request(db.worksheet("Audit_Log"), log))
    db.batch_update({"requests": changes})