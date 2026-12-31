"""Household services and shared Google Sheets request helpers."""
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo
from modules.database import get_database, get_records, get_user_by_email, is_true

TIMEZONE = ZoneInfo("Australia/Brisbane")
HOUSEHOLD_HEADERS = "household_id display_name primary_user_id can_host is_active created_at updated_at".split()
AUDIT_HEADERS = "log_id timestamp user_id action worksheet record_id description".split()


def generate_id(prefix):
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def current_timestamp():
    return datetime.now(TIMEZONE).isoformat(timespec="microseconds")


def verify_admin(actor):
    account = get_user_by_email(actor["email"])
    if (not account or account["role"]!="Admin" or not is_true(account["is_active"])
            or account["user_id"]!=actor["user_id"]):
        raise PermissionError("Administrator access required.")


def build_cells(values):
    return [{"userEnteredValue":{"boolValue":v} if isinstance(v,bool) else {"stringValue":str(v)}}
            for v in values]


def append_request(worksheet,values):
    return {"appendCells":{"sheetId":worksheet.id,"rows":[{"values":build_cells(values)}],
                            "fields":"userEnteredValue"}}


def validate_headers(worksheet,expected_headers):
    actual = worksheet.row_values(1)
    if worksheet.title == "Households" and actual == HOUSEHOLD_HEADERS + ["home_address"]:
        return
    if actual != expected_headers:
        raise ValueError(f"Check column headings in {worksheet.title}.")


def get_households(include_inactive=True):
    result = []
    for h in get_records("Households"):
        if h.get("household_id") and (include_inactive or is_true(h["is_active"])):
            h.pop("home_address", None)
            result.append(dict(h,can_host=is_true(h["can_host"]),is_active=is_true(h["is_active"])))
    return sorted(result,key=lambda h:h["display_name"].casefold())


def get_available_hosts():
    return [h for h in get_households(False) if h["can_host"]]


def validate_display_name(display_name):
    names = [x.strip() for x in display_name.split("&")]
    if len(display_name)>80 or any(not n or not all(c.isalpha() or c in "-'’" for c in n) for n in names):
        raise ValueError("Use first names separated by & (maximum 80 characters).")
    return " & ".join(names)


def create_household(display_name,can_host,actor):
    return _write(None,display_name,can_host,True,actor,None)


def update_household(household_id,display_name,can_host,is_active,actor,expected_updated_at):
    _write(household_id,display_name,can_host,is_active,actor,expected_updated_at)
    return True


def _write(hid,name,host,active,actor,version):
    verify_admin(actor)
    name = validate_display_name(name)
    db = get_database()
    sheet = db.worksheet("Households")
    audit = db.worksheet("Audit_Log")
    validate_headers(sheet,HOUSEHOLD_HEADERS)
    validate_headers(audit,AUDIT_HEADERS)
    homes = sheet.get_all_records(numericise_ignore=["all"])
    if any(h["household_id"]!=hid and h["display_name"].casefold()==name.casefold() for h in homes):
        raise ValueError("A household with this name already exists.")
    stamp = current_timestamp()
    if hid is None:
        hid = generate_id("HH")
        action = "CREATE_HOUSEHOLD"
        request = append_request(sheet,[hid,name,"",host,True,stamp,stamp])
    else:
        matches = [(i,h) for i,h in enumerate(homes,2) if h["household_id"]==hid]
        if len(matches)!=1 or matches[0][1]["updated_at"]!=version:
            raise ValueError("Household changed. Refresh and try again.")
        row,old = matches[0]
        if not active:
            users = db.worksheet("Users").get_all_records(numericise_ignore=["all"])
            if any(u["household_id"]==hid and is_true(u["is_active"]) for u in users):
                raise ValueError("Move or deactivate active members first.")
        if not active or not host:
            for m in db.worksheet("Meetings").get_all_records(numericise_ignore=["all"]):
                if str(m["meeting_date"])<stamp[:10] or m["status"] in ("Cancelled","Week Off"):
                    continue
                if m["host_household_id"]==hid:
                    raise ValueError("Reassign upcoming hosting duties first.")
                if not active and hid in (m["food_household_id"],m.get("second_food_household_id")):
                    raise ValueError("Reassign upcoming food duties first.")
        action = "UPDATE_HOUSEHOLD"
        values = [hid,name,old["primary_user_id"],bool(host and active),active,old["created_at"],stamp]
        request = {"updateCells":{"start":{"sheetId":sheet.id,"rowIndex":row-1,"columnIndex":0},
                   "rows":[{"values":build_cells(values)}],"fields":"userEnteredValue"}}
    log = [generate_id("LOG"),stamp,actor["user_id"],action,"Households",hid,"Household details saved"]
    db.batch_update({"requests":[request,append_request(audit,log)]})
    return hid
