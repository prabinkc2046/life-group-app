"""Annual Saturday cycles and exceptions for the existing LifeGroup_DB schema."""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo
from modules.database import get_database, is_true
from modules.households import AUDIT_HEADERS, append_request, build_cells, generate_id

ZONE = ZoneInfo("Australia/Brisbane")
CYCLE = ("cycle_year start_date end_date meeting_day meeting_time weeks_on weeks_off "
         "is_active created_by created_at updated_at").split()
MEETING = ("meeting_id meeting_date meeting_time host_household_id leader_user_id "
           "food_household_id status notes cycle_year created_by created_at updated_at").split()
STATES = ["Scheduled", "Week Off", "Cancelled"]
WEEK = timedelta(days=7)


def today():
    return datetime.now(ZONE).date()


def slots(start, end, on, off):
    if start.year != end.year or start > end or start.weekday()!=5 or end.weekday()!=5:
        raise ValueError("Choose two Saturdays in the same year, in date order.")
    if not (1 <= on <= 52 and 0 <= off <= 52):
        raise ValueError("Choose 1–52 meeting weeks and 0–52 break weeks.")
    day = start
    while day <= end:
        # Never count meetings or cancellations to decide the next week off.
        position = ((day-start).days // 7) % (on+off)
        yield day, position+1, "Scheduled" if position < on else "Week Off"
        day += WEEK


def rows(values, headers):
    if not values or values[0] != headers:
        raise ValueError("Check the Annual_Cycles and Meetings headers.")
    result = {}
    for index, cells in enumerate(values[1:], 2):
        if not any(cells):
            continue
        key = str(cells[0])
        if not key or key in result:
            raise ValueError("Duplicate or missing ID. Check the schedule worksheets.")
        item = dict.fromkeys(headers, "")
        item.update(zip(headers, cells))
        item["_row"] = index
        result[key] = item
    return result


def read(db, user):
    reply = db.values_batch_get(["Annual_Cycles!A:K", "Meetings!A:L",
                                 "Users!A:F", "Audit_Log!A1:G1"])
    cycles, meetings, users, audit = [r.get("values", []) for r in reply["valueRanges"]]
    matches = [r for r in users[1:] if len(r)>=6 and r[0]==user["user_id"]
               and r[2].strip().lower()==user["email"].lower() and is_true(r[5])]
    if len(matches)!=1 or matches[0][3] not in ("Admin","Editor","Member") or matches[0][3]!=user["role"]:
        raise PermissionError("Account changed. Refresh the app.")
    if audit != [AUDIT_HEADERS]:
        raise ValueError("Check the Audit_Log header.")
    return {"years":rows(cycles,CYCLE), "events":rows(meetings,MEETING)}


def events(data, year):
    return sorted((m for m in data["events"].values() if str(m["cycle_year"])==str(year)),
                  key=lambda m:m["meeting_date"])


def slot_id(day):
    return "SAT_" + day.isoformat()


def plan(data, year, start, end, clock, on, off):
    """Preview only. Published patterns are locked to preserve their original anchor."""
    if start.year!=year or year<today().year:
        raise ValueError("Select the current year or a future year.")
    saved = data["years"].get(str(year))
    old = events(data, year)
    if saved:
        if (start.isoformat(),on,off)!=(saved["start_date"],int(saved["weeks_on"]),int(saved["weeks_off"])):
            raise ValueError("A published cycle keeps its original start and pattern.")
        if end.isoformat()!=saved["end_date"] and end<today():
            raise ValueError("Choose an end date from today onwards.")
    elif old:
        raise ValueError("Existing meetings found for this year. Check Annual_Cycles before generating.")
    occupied = {m["meeting_date"] for m in data["events"].values()}
    additions, cancellations, preview = [], [], []
    for day, number, state in slots(start,end,on,off):
        key = slot_id(day)
        item = data["events"].get(key)
        if item:
            actual, state = item["meeting_date"], item["status"]
            action = "Keep"
        else:
            actual = day.isoformat()
            if actual in occupied:
                raise ValueError(f"{actual} already has a meeting. Resolve the conflict first.")
            if saved and actual<=saved["end_date"]:
                raise ValueError(f"Missing original slot {actual}. Check Meetings before continuing.")
            additions.append((key,actual,state))
            action = "Add"
        preview.append({"Saturday":day.isoformat(),"Week":number,"Actual date":actual,
                        "Status":state,"Change":action})
    if saved:
        for m in old:
            key = m["meeting_id"]
            if (key.startswith("SAT_") and end.isoformat() < key[4:] <= saved["end_date"]
                    and m["status"]!="Cancelled"):
                if m["meeting_date"] < today().isoformat():
                    raise ValueError("The shorter season would change a past meeting.")
                cancellations.append(m)
                preview.append({"Saturday":key[4:],"Week":None,"Actual date":m["meeting_date"],
                                "Status":"Cancelled","Change":"Cancel"})
    return additions,cancellations,preview


def patch(sheet, row, col, values):
    return {"updateCells":{"start":{"sheetId":sheet.id,"rowIndex":row-1,"columnIndex":col},
                           "rows":[{"values":build_cells(values)}],"fields":"userEnteredValue"}}


def save(user, snapshot, job):
    db = get_database()
    data = read(db,user)
    year = job["year"]
    key = str(year)
    if user["role"]!="Admin" and (job["kind"]=="annual" or user["role"]!="Editor"):
        raise PermissionError("Insufficient permissions.")
    if year<today().year:
        raise ValueError("Past years are read-only.")
    if data != snapshot:
        raise ValueError("The schedule changed. Refresh and check the latest dates.")
    uid = user["user_id"]
    stamp = datetime.now(ZONE).isoformat(timespec="microseconds")
    meetings = db.worksheet("Meetings")
    cycle = data["years"].get(key)
    requests = []
    if job["kind"]=="annual":
        args = job["args"]
        start,end,clock,on,off = args
        added,cancelled,_ = plan(data, year, *args)
        annual = db.worksheet("Annual_Cycles")
        fields = [key,start.isoformat(),end.isoformat(),"Saturday",clock.strftime("%H:%M"),on,off]
        if cycle:
            requests.extend([patch(annual,cycle["_row"],2,[fields[2]]),
                             patch(annual,cycle["_row"],4,[fields[4]]),
                             patch(annual,cycle["_row"],10,[stamp])])
        else:
            requests.append(append_request(annual,fields+[True,uid,stamp,stamp]))
        for mid,day,status in added:
            requests.append(append_request(meetings,[mid,day,fields[4],"","","",status,"",key,uid,stamp,stamp]))
        for m in cancelled:
            requests.extend([patch(meetings,m["_row"],6,["Cancelled"]),
                             patch(meetings,m["_row"],11,[stamp])])
        target,ref,action = "Annual_Cycles",key,"SAVE_CYCLE"
        detail = f"{start} to {end}. Added {len(added)}, cancelled {len(cancelled)}."
    else:
        if not cycle:
            raise ValueError("Generate the year first.")
        mid = job.get("id")
        target = "Meetings"
        if job["kind"]=="special":
            day,clock,note = job["day"],job["clock"],job["note"].strip()
            if day.year!=year or day<today() or not note:
                raise ValueError("Choose a current or future date in this year and give the gathering a name.")
            if any(m["meeting_date"]==day.isoformat() for m in data["events"].values()):
                raise ValueError("This date already exists. Edit that entry instead.")
            ref,action = generate_id("SPECIAL"),"ADD_SPECIAL"
            requests.append(append_request(meetings,[ref,day.isoformat(),clock.strftime("%H:%M"),
                "","","","Scheduled",note,key,uid,stamp,stamp]))
            detail = f"Extra gathering on {day}"
        elif job["kind"]=="edit":
            m = data["events"].get(mid)
            if not m or str(m["cycle_year"])!=key or m["meeting_date"]<today().isoformat():
                raise ValueError("Choose an upcoming meeting.")
            ref,action = mid,"UPDATE_MEETING"
            row = m["_row"]
            state = job["status"]
            if state not in STATES:
                raise ValueError("Unknown meeting status.")
            if state=="Cancelled":
                # Option A: only this row's status and edit timestamp change.
                requests.append(patch(meetings,row,6,["Cancelled"]))
                action = "CANCEL_MEETING"
                detail = f"Cancelled {m['meeting_date']}. Cycle unchanged."
            else:
                day = job["day"]
                if day.year!=year or day<today():
                    raise ValueError("Choose an upcoming date within this year.")
                if any(k!=mid and r["meeting_date"]==day.isoformat() for k,r in data["events"].items()):
                    raise ValueError("This date is already in use.")
                clock = job["clock"].strftime("%H:%M")
                requests.extend([patch(meetings,row,1,[day.isoformat(),clock]),
                                 patch(meetings,row,6,[state,job["note"].strip()])])
                detail = f"{m['meeting_date']} {m['status']} to {day} {clock} {state}"
            requests.append(patch(meetings,row,11,[stamp]))
        else:
            raise ValueError("Unknown schedule action.")
    requests.append(append_request(db.worksheet("Audit_Log"),
        [generate_id("LOG"),stamp,uid,action,target,ref,detail]))
    db.batch_update({"requests":requests})
