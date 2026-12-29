"""Rotation planning and atomic Sheets writes. Audit records store yearly settings."""
import json
from datetime import datetime


from modules.database import get_database
from modules.households import append_request, generate_id
from modules.schedule import patch, ZONE
from modules.roster import current, editable, issues, options, read, pending_decision, EXTRA

GROUPS = ((0,), (1, 3), (2, 4))


def history(db, year):
    rules, owned = {}, {}
    revision = ""
    for row in db.worksheet("Audit_Log").get("A2:G"):
        if len(row) < 7:
            continue
        if row[3] == "ROTATION_RULES" and str(row[5]) == str(year):
            rules = json.loads(row[6])
            revision = row[0]
        elif row[3] in ("ROTATION_APPLY", "ROTATION_CLEAR"):
            item = json.loads(row[6])
            if item["year"] == year:
                owned[row[5]] = item["owned"]
        elif row[3].startswith("ROSTER_") and row[5] in owned:
            # A manual edit or import takes ownership of this meeting.
            owned.pop(row[5], None)
    return rules, owned, revision


def plan(data, meetings, rules, owned, mode):
    from modules.roster import lead_home
    from collections import Counter
    changes, ownership, warnings = {}, {}, []
    if not meetings:
        return changes, ownership, warnings
    meetings = sorted(meetings,key=lambda m:m["meeting_date"])
    scope = {m["meeting_id"] for m in meetings}
    year = str(meetings[0]["cycle_year"])
    excluded = set(rules.get("skip",data["excluded"]))
    source = dict(data, excluded=excluded)
    counts = [Counter() for _ in range(3)]
    last = [{},{},{}]
    def record(m,v):
        groups = ({v[0]}, {lead_home(data,k) for k in (v[1],v[3]) if k}, {v[2],v[4]})
        for role,group in enumerate(groups):
            for h in group - {""}:
                if str(m["cycle_year"]) == year:
                    counts[role][h]+=1
                last[role][h] = m["meeting_date"]

    for m in sorted(data["events"].values(),key=lambda x:x["meeting_date"]):
        if mode=="plan" and (m["status"]!="Scheduled" or pending_decision(m)):
            continue
        mid=m["meeting_id"]
        before=current(m)
        if mid not in scope:
            if m["meeting_date"] < meetings[-1]["meeting_date"]:
                record(m,before)
            continue
        tracked=owned.get(mid,{})
        v=list(before)
        for i in range(5):
            if mode=="all" or (mode=="plan" and rules.get("replace")) or (v[i] and tracked.get(str(i))==v[i]):
                v[i]=""
        for a,b in ((1,3),(2,4)):
            if not v[a] and v[b]:
                v[a],v[b]=v[b],""
        keep={}
        if mode=="plan":
            hosts, study, snacks=options(source,mid)
            leads={s[3:] for s in study}
            existing={lead_home(data,k) for k in (v[1],v[3]) if k}
            problems=[]
            if len(existing)>1:
                problems.append("Choose one study household for this older roster")
            elif existing and not existing<=leads:
                problems.append("The saved study household is unavailable or opted out")
            if v[0] and v[0] not in hosts:
                problems.append("The saved host is unavailable")
            if any(v[i] and v[i] not in snacks for i in (2,4)):
                problems.append("A saved snack household is unavailable")
            if not hosts:
                problems.append("No volunteer host available")
            if not leads:
                problems.append("No willing study household available")
            if len(snacks)<2:
                problems.append("Two available snack households needed")
            if problems:
                warnings.append(m["meeting_date"]+" · "+" · ".join(problems))
                record(m,before)
                continue
            v[1]="HH:"+next(iter(existing)) if existing else ""
            v[3]=""
            fixed=v.copy()
            def pick(role,pool,avoid):
                def priority(h):
                    age=last[role].get(h,"")
                    # Hosting is a strict queue. Other duties favour fewer turns.
                    return (0 if role==0 else counts[role][h],age,h in avoid,
                            data["homes"][h]["display_name"].casefold(),h)
                return min(pool,key=priority)
            v[0]=v[0] or pick(0,hosts,set())
            v[1]=v[1] or "HH:"+pick(1,leads,{v[0]})
            for i in (2,4):
                v[i]=v[i] or pick(2,snacks-{v[2],v[4]},{v[0],v[1][3:]})
            errors=issues(source,m,v)
            if errors:
                warnings.append(m["meeting_date"]+" · "+" · ".join(errors))
                record(m,before)
                continue
            keep={str(i):v[i] for i in range(5) if v[i] and not fixed[i]}
            record(m,v)
        if tuple(v)!=tuple(before) or (mode=="plan" and tracked!=keep and rules.get("replace")):
            changes[mid]=tuple(v)
            ownership[mid]=keep
    return changes,ownership,warnings


def save(user, snapshot, changes, context):
    year, rules, mode, ownership, revision = context
    if user["role"] not in ("Admin", "Editor"):
        raise PermissionError()
    db = get_database()
    fresh = read(db, user)
    if fresh != snapshot or history(db, year)[2] != revision:
        raise ValueError("The roster or rules changed. Refresh and preview again.")
    sheet, audit = db.worksheet("Meetings"), db.worksheet("Audit_Log")
    requests = []
    stamp = datetime.now(ZONE).isoformat(timespec="microseconds")

    def log(action, target, details):
        requests.append(append_request(audit, [generate_id("LOG"), stamp, user["user_id"],
                        action, "Meetings", str(target), json.dumps(details, separators=(",", ":"))]))

    if mode=="plan":
        skip = set(rules["skip"])
        log("HOUSEHOLD_STUDY_OPTOUT","all",sorted(skip))
        fresh = dict(fresh, excluded=skip)
    if changes and not fresh["extended"]:
        if sheet.col_count < 15:
            requests.append({"appendDimension":{"sheetId":sheet.id,"dimension":"COLUMNS",
                                                 "length":15-sheet.col_count}})
        requests.append(patch(sheet, 1, 12, EXTRA))
    for mid, values in changes.items():
        m = fresh["events"][mid]
        old = current(m)
        if not editable(m) or int(m["cycle_year"]) != year or values[5] != old[5]:
            raise ValueError("Meeting changed. Refresh the roster.")
        if mode == "plan" and (pending_decision(m) or issues(fresh, m, values)):
            raise ValueError("Review availability for " + m["meeting_date"])
        requests.extend([patch(sheet, m["_row"], 3, list(values[:3])),
                         patch(sheet, m["_row"], 11, [stamp, *values[3:5]])])
        log("ROTATION_APPLY" if mode == "plan" else "ROTATION_CLEAR", mid,
            dict(year=year, before=old[:5], after=values[:5], owned=ownership[mid]))
    log("ROTATION_RULES", year, {k:v for k,v in rules.items() if k!="replace"})
    db.batch_update({"requests":requests})