"""Rotation planning and atomic Sheets writes. Audit records store yearly settings."""
import json
from datetime import datetime
from random import Random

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


def assign_leads(data, v, adults, rules, used, rng):
    """Choose a complete eligible pair first, retaining fixed assignments."""
    host = v[0]
    def home(k):
        return data["people"].get(k, {}).get("household_id", "")

    excluded = bool(host and host in rules.get("except", []))
    prefer = bool(host and rules["lead"] and not excluded)
    mode = rules.get("pairing", "either")
    together = set(rules.get("together", []))
    separate = set(rules.get("separate", []))
    def allowed(a, b):
        x, y = home(a), home(b)
        if not x or not y:
            return mode == "either" and x not in together and y not in together
        if mode == "same":
            return x == y
        if mode == "different":
            return x != y
        if mode == "mixed":
            if x in together or y in together:
                return x == y
            if x in separate or y in separate:
                return x != y
        return True

    if excluded and any(k and home(k) == host for k in (v[1], v[3])):
        return "Saved lead belongs to an excluded host. Edit this meeting manually."
    if v[3]:
        if not rules["two_leads"] or not allowed(v[1], v[3]):
            return "Saved pair kept. Edit this meeting to change the pairing."
        return ""
    candidates = sorted(k for k in adults if k != v[1] and not (excluded and home(k) == host))
    def score(pair):
        return (int(prefer and not any(home(k) == host for k in pair)),
                sum(used.get(k, 0) for k in pair) if rules["lead"] else 0,
                rng.random())

    if rules["two_leads"]:
        first = [v[1]] if v[1] else candidates
        pairs = ((a,b) for a in first for b in candidates if a != b and allowed(a,b))
        best = min(pairs, key=score, default=None)
        if best:
            v[1], v[3] = best
            if prefer and home(v[3]) == host and v[1] in candidates:
                v[1], v[3] = v[3], v[1]
            if prefer and host not in map(home, best):
                return "No eligible host pair. Other adults selected."
            return ""
    if not v[1] and candidates:
        v[1] = min(candidates, key=lambda k: score((k,)))
    if rules["two_leads"]:
        return "No eligible pair. The second place is open."
    if prefer and v[1] and home(v[1]) != host:
        return "Host unavailable or an existing lead was retained."
    return ""


def plan(data, meetings, rules, owned, mode):
    rng = Random(rules.get("seed", 0))
    pools = {m["meeting_id"]: options(data, m["meeting_id"]) for m in meetings}
    hosts = sorted(set().union(*(p[0] for p in pools.values())), key=lambda k: str(k))
    snacks = sorted(set().union(*(p[2] for p in pools.values())))
    rng.shuffle(snacks)
    changes, ownership, warnings = {}, {}, []
    leads_used = {}
    previous = sorted((m for m in data["events"].values()
                       if m["meeting_date"] < meetings[0]["meeting_date"]
                       and m["status"] == "Scheduled" and current(m)[0] in hosts),
                      key=lambda m: m["meeting_date"])
    if previous:
        n = hosts.index(current(previous[-1])[0]) + 1
        hosts = hosts[n:] + hosts[:n]

    def take(queue, available, rotate):
        candidates = [k for k in queue if k in available]
        if not candidates:
            return ""
        return candidates[0] if rotate else rng.choice(candidates)

    def advance(queue, key):
        if key in queue:
            queue.remove(key)
            queue.append(key)

    for m in meetings:
        mid = m["meeting_id"]
        before = current(m)
        v = list(before)
        tracked = owned.get(mid, {})
        keep = {}
        for group in GROUPS:
            for i in group:
                if mode == "all" or (v[i] and tracked.get(str(i)) == v[i]):
                    v[i] = ""
            if len(group) == 2 and not v[group[0]] and v[group[1]]:
                v[group[0]], v[group[1]] = v[group[1]], ""
        fixed = v.copy()
        if mode == "plan":
            host_pool, adults, families = pools[mid]
            if not v[0]:
                v[0] = take(hosts, host_pool, rules["hosts"])
            advance(hosts, v[0])
            notice = assign_leads(data, v, adults, rules, leads_used, rng)
            if notice:
                warnings.append(m["meeting_date"] + " · " + notice)
            for k in (v[1], v[3]):
                if k:
                    leads_used[k] = leads_used.get(k, 0) + 1
            for i in (2, 4):
                if not v[i] and (i == 2 or rules["two_snacks"]):
                    v[i] = take(snacks, families - {v[2], v[4]}, rules["snacks"])
                advance(snacks, v[i])
            keep = {str(i): v[i] for i in range(5) if v[i] and not fixed[i]}
            if not all(v[:3]) or (rules["two_leads"] and not v[3]) or (rules["two_snacks"] and not v[4]):
                warnings.append(m["meeting_date"] + " · Some duties remain open.")
        if tuple(v) != tuple(before):
            if mode == "plan" and issues(data, m, v):
                raise ValueError("Check unavailable assignments on " + m["meeting_date"] + " before planning.")
            changes[mid] = tuple(v)
            ownership[mid] = keep
    return changes, ownership, warnings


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
    log("ROTATION_RULES", year, rules)
    db.batch_update({"requests":requests})