"""Meeting-specific discussion guides. All writes are authorised against fresh records."""
from datetime import datetime
from threading import Lock

from modules.database import weekly_read
from modules.authentication import has_permission
from modules.database import get_database
from modules.households import append_request, generate_id
from modules.schedule import patch, ZONE

TAB = "Weekly_Reflections"
FIELDS = ("topic", "passage", "questions", "reflections")
HEADER = ["meeting_id", *FIELDS, *["draft_" + f for f in FIELDS], "updated_by", "updated_at"]
LOCK = Lock()


def can_edit(user, meeting):
    uid = user.get("user_id")
    hid = user.get("household_id")
    return has_permission(user, "manage_reflections") or (
        has_permission(user, "view_reflections") and bool(uid)
        and (uid in (meeting.get("leader_user_id"), meeting.get("co_leader_user_id"))
             or (bool(hid) and meeting.get("leader_user_id") == "HH:"+hid))
    )


def load(db):
    sheet = next((w for w in db.worksheets() if w.title == TAB), None)
    grid = sheet.get_all_values() if sheet is not None else []
    return sheet, bool(grid), parse(grid)


def parse(grid):
    if grid and grid[0] != HEADER:
        raise ValueError("Check the Weekly_Reflections headers. No rows were changed.")
    guides = {}
    for index, row in enumerate(grid[1:], 2):
        if not any(row):
            continue
        if not row[0] or row[0] in guides:
            raise ValueError(f"Check the meeting ID in Weekly_Reflections row {index}.")
        guides[row[0]] = dict(zip(HEADER, list(row) + [""] * len(HEADER)), row=index)
    return guides


def content(record, draft=False):
    prefix = "draft_" if draft else ""
    return tuple(record.get(prefix + f, "") for f in FIELDS)


def save(user, meeting, previous, values, action):
    if action not in ("draft", "publish", "remove") or len(values) != 4:
        raise ValueError("Choose a valid guide action.")
    if not can_edit(user, meeting):
        raise PermissionError("You cannot edit this meeting.")
    mid = meeting["meeting_id"]
    values = tuple(v.strip() for v in values)
    if action != "remove":
        if not any(values):
            raise ValueError("Add some content before saving.")
        if action == "publish" and not any(values[2:]):
            raise ValueError("Add questions or a reflection before publishing.")
        if any(len(v.encode("utf-16-le")) > 98000 for v in values):
            raise ValueError("Shorten the longest field to fit one Google Sheets cell.")
    with LOCK:
        db = get_database()
        meetings, guides, grid = weekly_read(db, user, TAB, parse)
        current = meetings.get(mid)
        if not current or not can_edit(user, current):
            raise PermissionError("Meeting access changed. Refresh before editing.")
        if current != meeting:
            raise ValueError("The meeting changed. Refresh before saving.")
        if guides.get(mid) != previous:
            raise ValueError("Another person updated this guide. Copy your edits and refresh.")
        empty = ("",) * 4
        public = content(previous or {})
        draft = empty
        if action == "draft":
            draft = values
        elif action == "publish":
            public = values
        else:
            public = empty
        stamp = datetime.now(ZONE).isoformat(timespec="microseconds")
        row = [mid, *public, *draft, user["user_id"], stamp]
        initialized = bool(grid)
        sheet = db.worksheet(TAB) if grid is not None else None
        if sheet is None:
            sheet = db.add_worksheet(title=TAB, rows=1000, cols=len(HEADER))
        changes = [] if initialized else [patch(sheet, 1, 0, HEADER)]
        changes.append(patch(sheet, previous["row"], 0, row) if previous else append_request(sheet, row))
        audit = [generate_id("LOG"), stamp, user["user_id"], "GUIDE_" + action.upper(),
                 TAB, mid, "Weekly discussion guide"]
        changes.append(append_request(db.worksheet("Audit_Log"), audit))
        db.batch_update({"requests": changes})
        return parse(sheet.get_all_values())[mid]