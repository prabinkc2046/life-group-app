"""Standalone, additive feature setup for LifeGroup_DB. Run once from your project."""
import secrets
import tomllib
from pathlib import Path
from uuid import uuid4

import gspread

HEADER = ["setting_key", "setting_value", "description"]
FEATURES = {
    "attendance_enabled": ("FALSE", "Show attendance and RSVP for everyone, including admins"),
    "schedule_enabled": ("FALSE", "Show the meeting schedule"),
    "roster_enabled": ("FALSE", "Show the roster"),
    "worship_enabled": ("FALSE", "Show weekly worship"),
    "reflections_enabled": ("FALSE", "Show questions and reflections"),
    "dashboard_upcoming": ("TRUE", "Show upcoming meetings on the dashboard"),
    "dashboard_duties": ("TRUE", "Show personal and household duties on the dashboard"),
    "dashboard_worship": ("TRUE", "Show weekly worship on the dashboard"),
    "dashboard_reflections": ("TRUE", "Show discussion on the dashboard"),
}


def cells(values):
    return {"values": [{"userEnteredValue": {"stringValue": v}} for v in values]}


def main():
    config = Path(__file__).resolve().parent / ".streamlit" / "secrets.toml"
    with config.open("rb") as file:
        settings = tomllib.load(file)
    client = gspread.service_account_from_dict(
        settings["gcp_service_account"],
        scopes=["https://www.googleapis.com/auth/spreadsheets"],
    )
    db = client.open_by_key(settings["google_sheets"]["spreadsheet_id"])
    tabs = {ws.title: ws for ws in db.worksheets()}
    if not {"Users", "Households", "Meetings", "Attendance"} <= tabs.keys():
        raise SystemExit("Unexpected spreadsheet. Check the configured spreadsheet ID.")
    print(f"Connected to {db.title}")
    sheet = tabs.get("Settings")
    rows = sheet.get_all_values(value_render_option="FORMULA") if sheet is not None else []
    if rows and (rows[0][:3] != HEADER or any(rows[0][3:])):
        raise SystemExit("Settings has different columns. Nothing changed.")
    existing = {}
    for row in rows[1:]:
        if not row or not row[0]:
            continue
        key = row[0].strip().lower()
        if key not in FEATURES:
            continue
        if key in existing or key != row[0] or len(row) < 2 or str(row[1]).upper() not in ("TRUE", "FALSE"):
            raise SystemExit(f"Check duplicate or invalid setting {key}. Nothing changed.")
        existing[key] = row[1]
    missing = [[k, *v] for k, v in FEATURES.items() if k not in existing]
    requests = []
    if sheet is None:
        sid = secrets.randbelow(2**30) + 1
        requests.append({"addSheet": {"properties": {"sheetId": sid, "title": "Settings",
                         "gridProperties": {"rowCount": 100, "columnCount": 3, "frozenRowCount": 1}}}})
    else:
        sid = sheet.id
    if missing:
        additions = ([] if rows else [HEADER]) + missing
        requests.append({"appendCells": {"sheetId": sid, "rows": [cells(r) for r in additions],
                                         "fields": "userEnteredValue"}})
        marker = tabs.get("_LifeGroup_Revision_v1")
        if marker is not None:
            if marker.acell("A1").value != "life_group_cache_v1":
                raise SystemExit("Unexpected cache marker. Nothing changed.")
            requests.append({"updateCells": {
                "start": {"sheetId": marker.id, "rowIndex": 0, "columnIndex": 1},
                "rows": [cells([uuid4().hex])], "fields": "userEnteredValue"}})
        db.batch_update({"requests": requests})
    saved = db.worksheet("Settings").get("A2:B")
    for key, (default, _) in FEATURES.items():
        values = [str(r[1]).upper() for r in saved if len(r) > 1 and r[0] == key]
        if values != [str(existing.get(key, default)).upper()]:
            raise SystemExit(f"Could not verify {key}. Check the Settings worksheet.")
        print(f"{key} = {values[0]}")
    print(f"Verified all nine settings. Added {len(missing)} new rows.")


if __name__ == "__main__":
    main()