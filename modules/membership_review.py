"""Review pending applications against a fresh directory before each write."""
import re
from modules import invitations, membership_requests as applications
from modules.database import get_database
from modules.households import append_request, current_timestamp, generate_id, validate_display_name
from modules.members import patch, read, records


def _snapshot(db, actor):
    if invitations._email() != actor["email"].strip().lower():
        raise PermissionError("Sign in again.")
    people, homes = read(db, actor)  # Checks the live admin role and active status.
    data = db.values_batch_get([applications.TAB + "!A:L"])["valueRanges"][0]
    entries = records(data.get("values", []), applications.HEAD)
    pending = {key: row for key, row in entries.items() if row["status"] == "Pending"}
    return people, homes, pending


def queue(actor):
    _, homes, pending = _snapshot(get_database(), actor)
    return pending, {k: h for k, h in homes.items() if h["is_active"]}


def decide(actor, original, decision, *, first="", household=None, new_name="",
           role="Member", family=False, elevated=False):
    if decision not in ("Approved", "Rejected"):
        raise ValueError("Choose a decision.")
    with invitations.LOCK:
        db = get_database()
        people, homes, pending = _snapshot(db, actor)
        rid = original["request_id"]
        row = pending.get(rid)
        if not row or row != original:
            raise ValueError("This request changed. Refresh before reviewing it again.")
        stamp = current_timestamp()
        changes = []
        hid = uid = assigned = ""
        if decision == "Approved":
            email = row["email"].strip().lower()
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                raise ValueError("Invalid applicant email.")
            if any(p["email"].strip().lower() == email for p in people.values()):
                raise ValueError("Email already registered. Check inactive accounts too.")
            first = first.strip()
            if len(first) > 50 or not re.fullmatch(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*", first):
                raise ValueError("Enter a first name only, up to 50 characters.")
            if role not in ("Member", "Editor", "Admin") or (role != "Member" and not elevated):
                raise ValueError("Confirm the selected elevated permissions.")
            assigned = role
            uid = generate_id("USR")
            if household is None:
                name = validate_display_name(new_name.strip())
                if any(name.casefold() == h["display_name"].strip().casefold() for h in homes.values()):
                    raise ValueError("That household already exists. Select it or check inactive households.")
                hid = generate_id("HH")
                changes.append(append_request(db.worksheet("Households"),
                    [hid, name, uid, False, True, stamp, stamp]))
            else:
                hid = household["household_id"]
                if not household["is_active"] or household != homes.get(hid):
                    raise ValueError("Household changed. Refresh and check the selection.")
            changes.append(append_request(db.worksheet("Users"),
                [uid, first, email, role, hid, True, bool(family), stamp, stamp]))
        changes.append(patch(db.worksheet(applications.TAB), row["_row"], 5,
                             [decision, row["submitted_at"], actor["user_id"], stamp, hid, uid, assigned]))
        changes.append(append_request(db.worksheet("Audit_Log"),
            [generate_id("LOG"), stamp, actor["user_id"], "MEMBERSHIP_" + decision.upper(),
             applications.TAB, rid, f"{decision} {uid} {hid} {assigned}".strip()]))
        db.batch_update({"requests": changes})