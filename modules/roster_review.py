"""Pure transformations for a proposed roster. Directory IDs are separate from local IDs."""
from copy import deepcopy
from uuid import uuid4

ROLES = {"host":1, "study":1, "snacks":2}


def household(name, members, existing=None):
    people = [p.strip() for p in members if p.strip()]
    if not name.strip() or not people:
        raise ValueError("Enter a household name and at least one member.")
    return dict(id=uuid4().hex, name=name.strip(), members=people,
                existing_id=existing, review=[])


def duties(data, ids):
    for i, event in enumerate(data["events"]):
        for role in ROLES:
            if set(ids).intersection(event[role]):
                yield i, role, event


def replace(data, ids, homes, choices=None):
    """Replace selected rows. Split decisions are keyed by event index and duty."""
    out = deepcopy(data)
    rows = out["households"]
    if not set(ids).issubset({h["id"] for h in rows}):
        raise ValueError("Selection changed. Reopen the editor.")
    index = next((i for i,h in enumerate(rows) if h["id"] in ids), len(rows))
    rows[:] = [h for h in rows if h["id"] not in ids]
    for h in homes:
        if any(h["name"].casefold() == x["name"].strip().casefold() for x in rows):
            raise ValueError("That household name already exists. Merge or rename it.")
        if h.get("existing_id") and any(x.get("existing_id")==h["existing_id"] for x in rows):
            raise ValueError("That directory household is already linked. Merge the rows first.")
        rows.insert(index, h)
        index += 1
    for i,role,event in duties(out, ids):
        targets = homes
        if len(homes) > 1:
            pick = (choices or {}).get((i,role))
            if pick is None:
                raise ValueError("Choose a household for each duty.")
            targets = homes if pick == 2 else [homes[pick]]
        refs = []
        for old in event[role]:
            refs.extend([x["id"] for x in targets] if old in ids else [old])
        event[role] = list(dict.fromkeys(refs))
    return out


def preview(data):
    names = {h["id"]:h["name"] for h in data["households"]}
    for e in data["events"]:
        row = {"Date":e["date"] or e["raw_date"], "Event":e["kind"]}
        checks = [s for s in e["review"] if s not in
                  {f"Check {role} assignments." for role in ROLES}]
        for role,n in ROLES.items():
            refs = e[role]
            row[role.title()] = " · ".join(names.get(k,"Unknown") for k in refs) or "—"
            if set(refs)-names.keys() or (e["kind"]=="meeting" and
                    (len(set(refs))!=n or len(refs)!=n)):
                checks.append(f"Check {role}")
        row.update(Note=e["note"], Check=" · ".join(checks))
        yield row


def match(data, directory):
    """Suggest only unique full household matches in either name order."""
    import re
    def norm(name):
        parts = re.split(r"\s*(?:&|/|\+|\band\b)\s*", name.casefold())
        return tuple(sorted(" ".join(p.split()) for p in parts if p.strip()))
    out = deepcopy(data)
    for h in out["households"]:
        key = norm(h["name"])
        matches = [k for k,v in directory.items() if key and norm(v)==key]
        if len(matches)==1 and sum(norm(x["name"])==key for x in out["households"])==1:
            h["existing_id"] = matches[0]
            h["suggested"] = True
    return out


def live_admin():
    import streamlit as st
    from modules.database import get_user_by_email, is_true
    if not st.user.is_logged_in or st.user.get("email_verified") is not True:
        raise PermissionError
    email = str(st.user.get("email") or "").strip().lower()
    actor = get_user_by_email(email) if email else None
    if not actor or actor["role"] != "Admin" or not is_true(actor["is_active"]):
        raise PermissionError
    return actor["user_id"]


def read_live():
    from modules.database import get_database, is_true
    owner = live_admin()
    rows = get_database().worksheet("Households").get_all_values()
    directory = {}
    for i,values in enumerate(rows[1:],2):
        row = dict(zip(rows[0],values))
        if not is_true(row.get("is_active","")):
            continue
        key, name = row["household_id"].strip(), row["display_name"].strip()
        if not key or not name or key in directory:
            raise ValueError("Check household IDs and names.")
        directory[key] = name
    labels = list(directory.values())
    return owner, {k:(f"{v} (entry {i})" if labels.count(v)>1 else v)
                   for i,(k,v) in enumerate(directory.items(),1)}
