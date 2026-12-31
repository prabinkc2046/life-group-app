"""Review pending applications against a fresh directory before each write."""
import logging
import re
from modules import invitations, membership_requests as applications
from modules.database import get_database
from modules.households import append_request, current_timestamp, generate_id, validate_display_name
from modules.members import patch, read, records


def _snapshot(db, actor):
    if invitations._email() != actor["email"].strip().lower():
        raise PermissionError("Sign in again.")
    people, homes = read(db, actor)  # Checks the live admin role and active status.
    data = db.values_batch_get([applications.TAB + "!A:M"])["valueRanges"][0]
    entries = records(data.get("values", []), applications.HEAD + ["home_address"])
    pending = {key: row for key, row in entries.items() if row["status"] == "Pending"}
    return people, homes, pending


def home_key(value):
    return tuple(sorted(" ".join(part.split()) for part in
                        re.split(r"\s*(?:&|\band\b|/)\s*",value.casefold()) if part.strip()))


def queue(actor, *, directory=False):
    people, homes, pending = _snapshot(get_database(), actor)
    result = pending, {k:h for k,h in homes.items() if h["is_active"]}
    if directory:
        return (*result, people)
    return result


def match_member(people, hid, first):
    matches = [p for p in people.values() if p["household_id"] == hid
               and p["first_name"].strip().casefold() == first.strip().casefold()]
    if not matches:
        return None
    if len(matches) > 1:
        raise ValueError("Several people share this first name. Resolve the duplicate in Households & Members first.")
    person = matches[0]
    if person["email"].strip():
        raise ValueError("This member already has an email. Check their account in Households & Members.")
    if not person["is_active"] or person["role"] != "Member":
        raise ValueError("Only active members with a blank email can be linked here. Check Households & Members.")
    return person


def decide(actor, original, decision, *, first="", household=None, new_name="",
           role="Member", family=False, elevated=False, link=None):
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
            address = " ".join(str(row.get("home_address") or "").split())
            sheet = db.worksheet("Households")
            if sheet.row_values(1) != "household_id display_name primary_user_id can_host is_active created_at updated_at home_address".split():
                raise ValueError("Complete household address setup before approving members.")
            assigned = role
            uid = generate_id("USR") if link is None else ""
            if household is None:
                name = validate_display_name(new_name.strip())
                if any(home_key(name) == home_key(h["display_name"]) for h in homes.values()):
                    raise ValueError("That household already exists. Select it or check inactive households.")
                hid = generate_id("HH")
                changes.append(append_request(db.worksheet("Households"),
                    [hid, name, uid, False, True, stamp, stamp, address]))
            else:
                hid = household["household_id"]
                if not household["is_active"] or household != homes.get(hid):
                    raise ValueError("Household changed. Refresh and check the selection.")
                if address:
                    number = homes[hid]["_row"]
                    live = sheet.row_values(number, value_render_option="FORMULA")
                    if not live or live[0] != hid:
                        raise ValueError("Household changed. Refresh before approving.")
                    if len(live) < 8 or not str(live[7]).strip():
                        changes.append(patch(sheet, number, 6, [stamp, address]))
            existing = match_member(people, hid, first)
            if existing is not None or link is not None:
                if not existing or not link or existing != link or household is None:
                    raise ValueError("Member details changed. Refresh and confirm the existing member before approving.")
                uid = existing["user_id"]
                assigned = existing["role"]
                changes.append(patch(db.worksheet("Users"),existing["_row"],2,[email]))
            else:
                changes.append(append_request(db.worksheet("Users"),
                    [uid, first, email, role, hid, True, bool(family), stamp, stamp]))
        if decision=="Rejected" and row.get("home_address"):
            changes.append(patch(db.worksheet(applications.TAB),row["_row"],12,[""]))
        changes.append(patch(db.worksheet(applications.TAB), row["_row"], 5,
                             [decision, row["submitted_at"], actor["user_id"], stamp, hid, uid, assigned]))
        changes.append(append_request(db.worksheet("Audit_Log"),
            [generate_id("LOG"), stamp, actor["user_id"], "MEMBERSHIP_" + decision.upper(),
             applications.TAB, rid, ("Linked existing member " if link is not None else "") + f"{decision} {uid} {hid} {assigned}".strip()]))
        db.batch_update({"requests": changes})

    if decision == "Rejected":
        return False

    try:
        from modules.membership_mail import approved
        return approved(email, rid) is True
    except Exception as exc:
        logging.getLogger(__name__).warning(
            "Approval saved but notification failed (%s)", type(exc).__name__
        )
        return False
