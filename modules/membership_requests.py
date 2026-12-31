"""Membership applications. This module never creates accounts or grants roles."""
from datetime import datetime
from secrets import token_hex
from modules import invitations as invites
from modules.database import get_database, get_user_by_email

TAB = "Membership_Requests"
HEAD = ("request_id first_name email household_name code_id status submitted_at "
        "reviewed_by reviewed_at household_id user_id assigned_role").split()


def _read(db):
    rows = db.values_batch_get([TAB + "!A:L"])["valueRanges"][0].get("values", [])
    if not rows or rows[0] != HEAD:
        raise ValueError("Check the Membership_Requests worksheet headers.")
    records = []
    for row in rows[1:]:
        if not row:
            continue
        record = dict(zip(HEAD, list(row) + [""] * len(HEAD)))
        if (not record["request_id"] or not record["email"] or
                record["status"] not in ("Pending", "Approved", "Rejected")):
            raise ValueError("An administrator needs to check the membership records.")
        records.append(record)
    return records


def _mine(db, email):
    return [r for r in _read(db) if str(r["email"]).strip().lower() == email]


def _summary(record):
    return {k: record[k] for k in ("request_id", "status", "submitted_at")}


def my_request():
    """Only the signed-in applicant's status. No admin or household details."""
    email = invites._email()
    rows = _mine(get_database(), email)
    pending = [r for r in rows if r["status"] == "Pending"]
    return _summary((pending or rows)[-1]) if rows else None


def pending_requests():
    """Admin-only list in submission order. Never expose invitation credentials."""
    invites._admin()
    fields = ("request_id", "first_name", "email", "household_name", "submitted_at")
    return [{k: r[k] for k in fields} for r in _read(get_database())
            if r["status"] == "Pending"]


def _name(value, label, limit):
    if not isinstance(value, str):
        raise ValueError(f"Enter your {label}.")
    value = " ".join(value.split())
    if not value or len(value) > limit or not value.isprintable() or value[0] in "=+@-":
        raise ValueError(f"Enter a valid {label} of up to {limit} characters.")
    return value


def submit_request(first_name, household_name, code, *, address=""):
    """Repeat submissions return the original pending request in this app process."""
    email = invites._email()
    first = _name(first_name, "first name", 60)
    household = _name(household_name, "household name", 120)
    address = _name(address, "home address", 250) if address.strip() else ""
    # Same reentrant lock as invitation rotation and validation.
    with invites.LOCK:
        if get_user_by_email(email) is not None:
            raise PermissionError("An account already exists. Sign in or contact an administrator.")
        db = get_database()
        records = _mine(db, email)
        for record in reversed(records):
            if record["status"] == "Pending":
                return _summary(record)
        if any(r["status"] == "Approved" for r in records):
            raise PermissionError("Your request was approved. Contact an administrator for access.")
        sheet = db.worksheet(TAB)
        sheet_id = sheet.id
        code_id = invites.validate_code(code)
        if any(r["code_id"] == code_id for r in records):
            raise PermissionError("Contact an administrator before applying again.")
        stamp = datetime.now(invites.ZONE).isoformat(timespec="seconds")
        values = [token_hex(16), first, email, household, code_id, "Pending", stamp,
                  "", "", "", "", ""]
        # setupdb.py owns the schema. Status reads only need columns A:L.
        values.append(address)
        changes = []
        changes.append({"appendCells":{"sheetId":sheet_id,"fields":"userEnteredValue",
                                        "rows":[invites._cells(values)]}})
        db.batch_update({"requests":changes})
    from modules.membership_mail import notify
    sent = notify(db,values[0])
    return dict(_summary(dict(zip(HEAD, values))), notified=sent)
