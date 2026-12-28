"""Group feature flags. Load once per page run and pass the result to views."""
from datetime import datetime
from zoneinfo import ZoneInfo

from modules.database import get_database
from modules.households import AUDIT_HEADERS, append_request, generate_id
from modules.members import FIELDS, records

HEADERS = ["setting_key", "setting_value", "description"]
DEFAULTS = {
    "attendance_enabled": False,
    "schedule_enabled": True,
    "roster_enabled": True,
    "worship_enabled": True,
    "reflections_enabled": True,
    "dashboard_upcoming": True,
    "dashboard_duties": True,
    "dashboard_worship": True,
    "dashboard_reflections": True,
}

ROUTES = {
    "attendance": "attendance_enabled",
    "schedule": "schedule_enabled",
    "roster": "roster_enabled",
    "worship": "worship_enabled",
    "reflections": "reflections_enabled",
}
# Existing page keys become Member preferences. Editors inherit until first save.
BASE = dict(DEFAULTS)
DEFAULTS["dashboard_attendance"] = False
DEFAULTS["dashboard_responsibilities"] = True
DASHBOARD_KEYS = tuple(key for key in DEFAULTS if key.startswith("dashboard_"))
DEFAULTS.update({"editor_"+key: BASE[key] for key in ROUTES.values()})


def for_user(raw, user):
    from modules.authentication import has_permission
    role = user.get("role")
    flags = dict(raw)
    for route, key in ROUTES.items():
        permission = "view_roster" if route == "schedule" else "view_"+route
        flags[key] = role == "Admin" or (
            role in ("Member","Editor") and has_permission(user, permission)
            and raw.get(("editor_" if role=="Editor" else "") + key) is True)
    can_view = role in ("Admin", "Member", "Editor") and has_permission(user, "view_dashboard")
    for section in DASHBOARD_KEYS:
        flags[section] = can_view and raw.get(section) is True
    return flags


def _parse(rows):
    if not rows or rows[0] != HEADERS:
        raise ValueError("Check the three headers in Settings.")
    flags, positions = {}, {}
    for number, row in enumerate(rows[1:], 2):
        key = str(row[0]).strip().lower() if row else ""
        if key not in DEFAULTS:
            continue
        if key in flags:
            raise ValueError(f"Duplicate setting {key}.")
        value = str(row[1]).strip().upper() if len(row) > 1 else ""
        if value not in ("TRUE", "FALSE"):
            raise ValueError(f"Use TRUE or FALSE for {key}.")
        flags[key] = value == "TRUE"
        positions[key] = number
    if BASE.keys() - flags.keys():
        raise ValueError("Missing feature settings. Run setup_feature_settings.py.")
    for key in ROUTES.values():
        flags.setdefault("editor_"+key, flags[key])
    flags.setdefault("dashboard_attendance", flags["attendance_enabled"])
    flags.setdefault("dashboard_responsibilities", True)
    return flags, positions


def load(db=None):
    """Read page and dashboard settings. Propagate errors to the caller."""
    if db is None:
        db = get_database()
    result = db.values_batch_get(["Settings!A:C"])
    return _parse(result["valueRanges"][0].get("values", []))[0]


def enabled(flags, key):
    """Check a single independent switch."""
    if key not in DEFAULTS:
        raise KeyError(key)
    return flags.get(key) is True


def route_enabled(flags, route):
    """Apply alongside the existing user permission checks."""
    return route not in ROUTES or enabled(flags, ROUTES[route])


def require_attendance(user, *, dashboard=False):
    db = get_database()
    result = db.values_batch_get(["Users!A:I","Settings!A:C"])["valueRanges"]
    me = records(result[0].get("values",[]), FIELDS).get(user["user_id"])
    if (not me or not me["is_active"] or me["role"] != user["role"]
            or me["email"].strip().lower() != user["email"].strip().lower()):
        raise PermissionError("Your access changed. Refresh the page.")
    flags = for_user(_parse(result[1].get("values",[]))[0], me)
    if not flags["dashboard_attendance" if dashboard else "attendance_enabled"]:
        raise PermissionError("Attendance is unavailable here.")


def save(actor, original, changes):
    """Save changed switches and audit entries together. Return the latest flags."""
    if actor.get("role") != "Admin" or not actor.get("user_id") or not actor.get("email"):
        raise PermissionError("Administrator access required.")
    if set(original) != set(DEFAULTS) or set(changes) - set(DEFAULTS):
        raise ValueError("Unexpected settings. Refresh the page.")
    if any(type(v) is not bool for v in (*original.values(), *changes.values())):
        raise ValueError("Settings must be boolean switches.")

    db = get_database()
    result = db.values_batch_get(["Users!A:I", "Settings!A:C", "Audit_Log!A1:G1"])
    users, rows, audit = [part.get("values", []) for part in result["valueRanges"]]
    me = records(users, FIELDS).get(actor["user_id"])
    if (not me or not me["is_active"] or me["role"] != "Admin"
            or me["email"].strip().casefold() != actor["email"].strip().casefold()):
        raise PermissionError("Administrator access changed. Refresh the page.")
    if audit != [AUDIT_HEADERS]:
        raise ValueError("Check the Audit_Log headers.")
    current, positions = _parse(rows)
    if current != original:
        raise ValueError("Settings changed since you opened this page. Refresh before saving.")
    changed = {k: v for k, v in changes.items() if current[k] != v}
    if not changed:
        return current

    sheet = db.worksheet("Settings")
    log = db.worksheet("Audit_Log")
    stamp = datetime.now(ZoneInfo("Australia/Brisbane")).isoformat(timespec="microseconds")
    requests = []
    for key, value in (current | changed).items():
        if key not in positions:
            requests.append(append_request(sheet, [key, str(value).upper(),
                            {"dashboard_attendance": "Shared dashboard attendance",
                             "dashboard_responsibilities": "Show hosts, study leads and snacks on dashboard"
                            }.get(key, "Editor page access")]))
    for key, value in changed.items():
        text = str(value).upper()
        if key in positions:
            requests.append({"updateCells": {
                "start": {"sheetId": sheet.id, "rowIndex": positions[key]-1, "columnIndex": 1},
                "rows": [{"values": [{"userEnteredValue": {"stringValue": text}}]}],
                "fields": "userEnteredValue",
            }})
        requests.append(append_request(log, [
            generate_id("LOG"), stamp, actor["user_id"], "UPDATE_SETTING",
            "Settings", key, f"{str(current[key]).upper()} to {text}",
        ]))
    # The app's database wrapper updates the revision marker and invalidates caches.
    db.batch_update({"requests": requests})
    return {**current, **changed}