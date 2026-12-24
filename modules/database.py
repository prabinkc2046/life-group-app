"""Session-local Sheets connection. User records and permissions are never cached."""
from uuid import uuid4
from contextlib import contextmanager
from contextvars import ContextVar

import streamlit as st
from modules import page_cache
import gspread
from google.oauth2.service_account import Credentials


# These match the existing readers. A changed reader falls back to its normal request.
_CORE = ("Users!A:I", "Households!A:G", "Meetings", "Attendance!A:G",
         "Settings!A:B", "Audit_Log!A1:G1")
_RANGES = {
    "attendance": _CORE,
    "dashboard": _CORE + ("Weekly_Worship!A:E", "Weekly_Reflections!A:E"),
    "households": ("Users!A:I", "Households!A:G", "Audit_Log!A1:G1"),
    "roster": ("Meetings", "Users!A:I", "Households!A:G", "Attendance!A:E", "Audit_Log!A1:G1"),
    "schedule": ("Annual_Cycles!A:K", "Meetings!A:L", "Users!A:F", "Audit_Log!A1:G1"),
    "worship": _CORE + ("Weekly_Worship",),
    "reflections": _CORE + ("Weekly_Reflections",),
}
_navigation = ContextVar("life_group_navigation", default=None)


@contextmanager
def navigation_read(route):
    """Allow exactly one matching page read during this full app run."""
    state = {"ranges": _RANGES.get(route, ()), "values": None}
    token = _navigation.set(state)
    try:
        yield state
    finally:
        state.clear()
        _navigation.reset(token)


def _membership_batch(db):
    base = ["Users!A:I", TAB+"!A1:B1"]
    state = _navigation.get()
    desired = state.get("ranges") if state else None
    if not desired:
        return db.values_batch_get(base)
    # Use the full Users range once, even for the narrower schedule reader.
    combined = base + [r for r in desired if r not in ("Users!A:I", "Users!A:F")]
    try:
        result = db.values_batch_get(combined)
    except Exception as exc:
        if getattr(getattr(exc, "response", None), "status_code", None) != 400:
            raise
        # Optional tabs may not have been created yet.
        return db.values_batch_get(base)
    values = result["valueRanges"]
    if len(values) == len(combined):
        by_name = dict(zip(combined, values))
        if "Users!A:F" in desired:
            by_name["Users!A:F"] = {"values":[row[:6] for row in values[0].get("values", [])]}
        state["values"] = [by_name[r] for r in desired]
    return result


@st.cache_resource(scope="session", ttl=1800, max_entries=1, show_spinner=False)
def _open_sheet(spreadsheet_id, account):
    credentials = Credentials.from_service_account_info(
        account, scopes=["https://www.googleapis.com/auth/spreadsheets"])
    return gspread.authorize(credentials).open_by_key(spreadsheet_id)


TAB = "_LifeGroup_Revision_v1"
LABEL = "life_group_cache_v1"


def _marker_sheet(db):
    """Initialise only on an authorised save. Never overwrite an unrelated tab."""
    key = "_life_marker_tab_" + str(db.id)
    if key in st.session_state:
        return st.session_state[key]
    def find():
        return next((w for w in db.worksheets() if w.title == TAB), None)
    sheet = find()
    if sheet is None:
        try:
            sheet = db.add_worksheet(title=TAB, rows=2, cols=2)
        except Exception:
            # Another server may have created the tab concurrently.
            sheet = find()
            if sheet is None:
                raise
    first = sheet.row_values(1)
    if first and first[0] != LABEL:
        raise ValueError(f"Reserved worksheet {TAB} is already in use. Check it before saving.")
    st.session_state[key] = sheet.id
    return sheet.id


def _stamp(sheet_id):
    return {"updateCells": {
        "start": {"sheetId": sheet_id, "rowIndex": 0, "columnIndex": 0},
        "rows": [{"values": [{"userEnteredValue":{"stringValue": value}}
                             for value in (LABEL, uuid4().hex)]}],
        "fields":"userEnteredValue"}}


class _Database:
    """Delegate to gspread and expire page snapshots after all batch writes."""

    def __init__(self, sheet):
        self.sheet = sheet
        self._tabs = None

    def worksheet(self, title):
        # Each get_database() creates a new wrapper. Only the connection is
        # session-cached, so IDs are reused within a single operation.
        if self._tabs is None:
            self._tabs = {w.title: w for w in self.sheet.worksheets()}
        if title in self._tabs:
            return self._tabs[title]
        return self.sheet.worksheet(title)

    def __getattr__(self, name):
        return getattr(self.sheet, name)

    def values_batch_get(self, ranges, *args, **kwargs):
        state = _navigation.get()
        if (state and state.get("values") is not None and not args and not kwargs
                and tuple(ranges) == state["ranges"]):
            return {"valueRanges": state.pop("values")}
        return self.sheet.values_batch_get(ranges, *args, **kwargs)

    def batch_update(self, body, **kwargs):
        if not body.get("requests"):
            return self.sheet.batch_update(body, **kwargs)
        sid = _marker_sheet(self.sheet)
        payload = dict(body, requests=[*body["requests"], _stamp(sid)])
        try:
            return self.sheet.batch_update(payload, **kwargs)
        except Exception:
            st.session_state.pop("_life_marker_tab_" + str(self.sheet.id), None)
            raise
        finally:
            page_cache.invalidate()


def get_database():
    return _Database(_open_sheet(st.secrets["google_sheets"]["spreadsheet_id"],
                       dict(st.secrets["gcp_service_account"])))


def get_worksheet(sheet_name):
    return get_database().worksheet(sheet_name)


def get_records(sheet_name):
    return get_worksheet(sheet_name).get_all_records(numericise_ignore=["all"])


def is_true(value):
    return str(value).strip().lower()=="true"


def get_user_by_email(email):
    email = email.strip().lower()
    if not email:
        return None
    # Reading the range directly avoids a worksheet metadata request.
    db = get_database()
    try:
        result = _membership_batch(db)
    except Exception as exc:
        if getattr(getattr(exc, "response", None), "status_code", None) != 400:
            raise
        # Before the first save the revision tab may not exist.
        result = db.values_batch_get(["Users!A:I"])
        st.session_state.pop("_life_marker_tab_" + str(db.id), None)
        page_cache.observe("missing")
    else:
        rows = result["valueRanges"][1].get("values", [])
        row = rows[0] if rows else []
        if len(row) == 2 and row[0] == LABEL and row[1]:
            page_cache.observe(str(row[1]))
        else:
            page_cache.clear()
            page_cache.observe("uninitialised")
            st.session_state.pop("_life_marker_tab_" + str(db.id), None)
    grid = result["valueRanges"][0].get("values", [])
    if not grid or len(set(grid[0])) != len(grid[0]):
        raise ValueError("Check the Users worksheet headers.")
    headers = grid[0]
    if not {"user_id","first_name","email","role","is_active"} <= set(headers):
        raise ValueError("Missing required Users columns.")
    index = headers.index("email")
    matches = [dict(zip(headers, list(row)+[""]*len(headers))) for row in grid[1:]
               if len(row)>index and str(row[index]).strip().lower()==email]
    if len(matches)>1:
        raise ValueError("Duplicate registered email.")
    return matches[0] if matches else None


def get_household_by_id(household_id):
    return next((h for h in get_records("Households") if h["household_id"]==household_id),None)


def get_settings():
    return {r["setting_key"]:r["setting_value"] for r in get_records("Settings")}

    
class _WeeklyRead:
    """Combine one optional content tab with the existing live meeting check."""

    def __init__(self, db, tab):
        self.db = db
        self.tab = tab
        self.grid = None

    def values_batch_get(self, ranges):
        try:
            reply = self.db.values_batch_get([*ranges, self.tab])
        except Exception as exc:
            if getattr(getattr(exc, "response", None), "status_code", None) != 400:
                raise
            if any(w.title == self.tab for w in self.db.worksheets()):
                raise
            # First use. Only an authorised save may create this sheet.
            return self.db.values_batch_get(ranges)
        parts = reply["valueRanges"]
        if len(parts) != len(ranges) + 1:
            raise ValueError("Incomplete meeting data. Refresh and try again.")
        self.grid = parts[-1].get("values", [])
        return {"valueRanges": parts[:-1]}


def weekly_read(db, user, tab, parse):
    from modules.attendance_store import read
    source = _WeeklyRead(db, tab)
    meetings = read(source, user)["meetings"]
    return meetings, parse(source.grid or []), source.grid
