"""Session-only household editor for extracted rosters."""
from copy import deepcopy
from datetime import date
from html import escape
from uuid import uuid4
import streamlit as st
from streamlit.errors import StreamlitAPIException
from modules.roster_review import match, household, replace, duties, preview

KEY = "_roster_review"


def start(result, directory=None):
    st.session_state[KEY] = dict(data=match(result, directory or {}), original=result, history=[],
                                 version=uuid4().hex, directory=directory or {}, stage="homes")


def refresh():
    """Redraw only the roster panel, so the page never blanks."""
    try:
        st.rerun(scope="fragment")
    except StreamlitAPIException:
        st.rerun()


def change(state, new=None):
    """Apply new data, or undo when new is None."""
    if new is None:
        state["data"] = state["history"].pop()
    else:
        state["history"].append(state["data"])
        state["data"] = new
    state["version"] = uuid4().hex
    state.pop("edit", None)


def open_editor(s, action, target):
    s["edit"] = (action, target)


def close_editor(s):
    s.pop("edit", None)


def go(s, stage):
    s["stage"] = stage
    if stage == "homes":
        s.pop("snapshot", None)


def discard():
    st.session_state.pop(KEY, None)


def editor(s, selected, action):
    data, version = s["data"], s["version"]
    ids = [h["id"] for h in selected]
    members = [p for h in selected for p in h["members"]]
    directory = s["directory"]
    affected = list(duties(data, ids))
    st.subheader(action + " household" + ("s" if action == "Merge" else ""))
    choices = {}
    fields = []
    target = None
    ready = True
    label = {"Edit": "Apply changes", "Add": "Add household"}.get(action, action)

    def keys(h):
        return {p.strip().casefold() for p in h["members"] if p.strip()}

    keeper = max(selected, key=lambda h: len(keys(h)), default=None)
    if action == "Merge":
        names = {}
        for h in [keeper, *selected]:
            for p in h["members"]:
                names.setdefault(p.strip().casefold(), p.strip())
        if len(names) < len(members):
            st.caption("Repeated first names appear once. Check the names before merging.")
        members = list(names.values())
    if action == "Remove":
        st.text(selected[0]["name"])
        if affected:
            others = [h for h in data["households"] if h["id"] not in ids]
            people = keys(selected[0])
            matches = [i for i, h in enumerate(others) if people and people <= keys(h)]
            labels = [h["name"] for h in others] + ["Leave duties unassigned"]
            pick = st.selectbox("Transfer duties to", range(len(labels)),
                                index=matches[0] if len(matches) == 1 else None,
                                format_func=labels.__getitem__, placeholder="Choose a household",
                                key=f"transfer_{version}_{ids[0]}")
            ready = pick is not None
            if pick is not None and pick < len(others):
                target = others[pick]
                label = "Transfer and remove"
                st.caption("Only duties move. The receiving household keeps its members.")
            elif pick is not None:
                ready = st.checkbox("I want to clear these duties", key=f"clear_{version}_{ids[0]}")
            for _, role, e in affected:
                st.text(f"{e['date'] or e['raw_date']} · {role.title()} → "
                        + (target["name"] if target else "Unassigned" if pick is not None else "…"))
            if target and any(r == "snacks" and target["id"] in e[r] for _, r, e in affected):
                st.warning("Both entries share snack duty. Review the second snack slot after transfer.")
        else:
            st.caption("No duties are assigned to this household.")
    else:
        split = action == "Split"
        if split:
            st.caption("Move names between the two groups using commas. Confirm each affected duty.")
        if action == "Merge":
            st.caption(f"{len(affected)} duties will follow the merged household.")
            if any(h.get("existing_id") for h in selected):
                st.info("Choose which directory household to keep linked.")
        prefix = version + action + str(ids)
        for j in range(2 if split else 1):
            people = (members[:1] if j == 0 else members[1:]) if split else members
            default = selected[0]["name"] if action == "Edit" else " & ".join(people)
            if action == "Merge" and keys(keeper) == set(names):
                default = keeper["name"]
            with st.container(border=split):
                name = st.text_input("Household name", default, key=prefix + f"name{j}")
                text = st.text_input("First names, separated by commas", ", ".join(people),
                                     key=prefix + f"people{j}")
                link = None
                if directory:
                    options = [None, *directory]
                    old = selected[0].get("existing_id") if action == "Edit" else None
                    if action == "Merge":
                        links = {h["existing_id"] for h in selected if h.get("existing_id")}
                        old = next(iter(links)) if len(links) == 1 else None
                    link = st.selectbox("Directory match", options,
                                        index=options.index(old) if old in options else 0,
                                        format_func=lambda k: directory.get(k, "No match selected"),
                                        key=prefix + f"link{j}")
                fields.append((name, text.split(","), link))
        if split:
            for i, role, e in affected:
                labels = [x[0] or f"Group {j+1}" for j, x in enumerate(fields)]
                labels.append("Both households")
                both = role == "snacks" and set(e[role]) <= set(ids)
                choices[i, role] = st.selectbox(
                    f"{e['date'] or e['raw_date']} · {role.title()} · {e['raw_'+role]}",
                    [0, 1, 2] if both else [0, 1], index=None, format_func=labels.__getitem__,
                    key=prefix + f"{i}{role}")
    with st.container(horizontal=True, horizontal_alignment="right"):
        st.button("Cancel", key="riCancel", on_click=close_editor, args=(s,))
        save = st.button(label, key="riApply", type="primary", disabled=not ready)
    if save:
        try:
            if target is not None:
                new = replace(data, [*ids, target["id"]], [target])
            else:
                homes = [household(*args) for args in fields]
                if action == "Edit":
                    homes[0]["id"] = ids[0]
                if action == "Merge":
                    homes[0]["id"] = keeper["id"]
                new = replace(data, ids, homes, choices)
        except ValueError as exc:
            st.error(str(exc))
        else:
            change(s, new)
            refresh()


def edit_duty(s, index):
    data = deepcopy(s["data"])
    e = data["events"][index]
    st.subheader("Edit duties · " + (e["date"] or e["raw_date"]))
    names = {h["id"]: h["name"] for h in data["households"]}
    opts = sorted(names, key=lambda k: names[k].casefold())

    def label(k):
        name = names[k]
        if list(names.values()).count(name) > 1:
            return f"{name} (entry {opts.index(k)+1})"
        return name

    prefix = f"{s['version']}_{index}"
    with st.expander("From the upload"):
        for role in ("host", "study", "snacks"):
            st.text(role.title() + " · " + (e["raw_" + role] or "—"))
    for role, title in (("host", "Hosting"), ("study", "Leading the study")):
        current = e[role]
        pos = opts.index(current[0]) if len(current) == 1 and current[0] in opts else None
        selected = st.selectbox(title, opts, index=pos, format_func=label,
                                key=prefix + role, placeholder="Choose a household")
        e[role] = [selected] if selected else []
    snacks = list(dict.fromkeys(k for k in e["snacks"] if k in names))
    e["snacks"] = st.multiselect("Snacks · two households", opts,
                                 default=snacks if len(snacks) <= 2 else [], max_selections=2,
                                 key=prefix + "snacks", format_func=label)
    e["note"] = st.text_input("Note", e["note"], key=prefix + "note")
    e["skip"] = st.checkbox("Leave this date out of the import", e.get("skip", False),
                            key=prefix + "skip")
    complete = e["skip"] or bool(e["host"] and e["study"] and len(e["snacks"]) == 2)
    with st.container(horizontal=True, horizontal_alignment="right"):
        st.button("Cancel", key="riCancel", on_click=close_editor, args=(s,))
        save = st.button("Apply changes", key="riApply", type="primary", disabled=not complete)
    if save:
        change(s, data)
        refresh()


def duty_list(s):
    events = s["data"]["events"]
    clean_data = dict(s["data"], events=[dict(e, review=[]) for e in events])
    rows = list(preview(clean_data))
    count = sum(bool(r["Check"]) for r in rows)
    meetings = sum(r["Event"] == "meeting" for r in rows)
    st.html(f'<div class="riTitle">Review duties</div><div class="riSub">{meetings} meetings · {count} to check</div>')
    with st.container(horizontal=True, vertical_alignment="center"):
        checks = st.toggle("Needs review only", key="riIssues") if count else False
        if s["history"]:
            st.button("Undo", icon=":material/undo:", type="tertiary", on_click=change, args=(s,))
    with st.container(border=True, gap="small", key="riDutyRows",
                      height=340 if len(rows) > 4 else "content"):
        shown = 0
        for i, r in enumerate(rows):
            if checks and not r["Check"]:
                continue
            if shown:
                st.html('<div class="riLine"></div>')
            shown += 1
            day = escape(r["Date"] or "Check date")
            try:
                d = date.fromisoformat(r["Date"])
                if d.year == s["data"]["selected_year"]:
                    day = f'<small>{d:%b}</small>{d.day}'
            except ValueError:
                pass
            warning = escape(r["Check"])
            note = escape(r["Note"])
            if events[i].get("skip"):
                note = "Left out of import" + (" · " + note if note else "")
            with st.container(key=f"riRowD{i}", horizontal=True, vertical_alignment="center"):
                with st.container(width="stretch"):
                    if r["Event"] == "meeting":
                        cells = "".join(f'<div><small>{title}</small>{escape(r[k])}</div>'
                                        for k, title in (("Host", "Hosting"), ("Study", "Study"), ("Snacks", "Snacks")))
                        line = f'<div class="riDuty"><div class="riDate">{day}</div>{cells}</div>'
                    else:
                        line = f'<div class="riMinor">{escape(r["Date"])} · {escape(r["Event"].title())}</div>'
                        note += " ".join(" · " + escape(r[k]) for k in ("Host", "Study", "Snacks") if r[k] != "—")
                    st.html(line + f'<div class="riMinor">{note}</div><div class="riWarn">{warning}</div>')
                if r["Event"] == "meeting":
                    st.button("", icon=":material/edit:", help="Edit duties for " + r["Date"],
                              key=f"duty_{i}", on_click=open_editor, args=(s, "duty", i))
        if not shown:
            st.caption("No entries to show.")


def restart():
    with st.popover("Start over"):
        st.caption("Discard this draft and choose another roster?")
        st.button("Discard draft", key="ri_discard", on_click=discard)


def render():
    s = st.session_state[KEY]
    data = s["data"]
    homes = data["households"]
    v = s["version"]
    if not s.get("integrated"):
        from views.roster_bulk_upload import STYLE
        st.html(STYLE)
    if s["stage"] == "saved":
        st.success(s.get("message", "Roster saved."), icon=":material/check_circle:")
        st.toast(s.get("message", "Roster saved."), icon="✅")
        discard()  # shown once; the next action starts a fresh upload
        return
    if s.get("edit"):
        action, target = s["edit"]
        with st.container(border=True):
            if action == "duty":
                edit_duty(s, target)
            else:
                editor(s, [h for h in homes if h["id"] in target], action)
        return
    if s["stage"] in ("duties", "final"):
        s["stage"] = "duties"
        with st.container(key="riActions", horizontal=True, vertical_alignment="center", gap="small"):
            restart()
            st.button("Back", key="riPrev", on_click=go, args=(s, "homes"))
            action = st.empty()
        if s.get("owner"):
            from modules.roster_publish import inline_import
            inline_import(s, action)
        duty_list(s)
    else:
        total = sum(len(h["members"]) for h in homes)
        st.html(f'<div class="riTitle">Review households</div><div class="riSub">{len(homes)} households · {total} members</div>')
        selected = [h["id"] for i, h in enumerate(homes) if st.session_state.get(f"pick{v}{i}")]
        with st.container(key="riActions", horizontal=True, vertical_alignment="center", gap="small"):
            restart()
            st.button("Merge", disabled=len(selected) < 2, key="riMerge",
                      on_click=open_editor, args=(s, "Merge", selected))
            st.button("Review duties", type="primary", disabled=not homes, key="riNext",
                      on_click=go, args=(s, "duties"))
        with st.container(horizontal=True, vertical_alignment="center"):
            st.button("Add", icon=":material/add:", key="riAdd",
                      on_click=open_editor, args=(s, "Add", []))
            if s["history"]:
                st.button("Undo", icon=":material/undo:", type="tertiary", on_click=change, args=(s,))
        st.caption("Select households to merge. Tap ⋯ for more options.")
        with st.container(key="rhList", border=True, gap="small", height=350 if len(homes) > 5 else "content"):
            for i, h in enumerate(homes):
                if i:
                    st.html('<div class="riLine"></div>')
                with st.container(key=f"riRowH{i}", horizontal=True, vertical_alignment="center"):
                    st.checkbox("Select " + h["name"], key=f"pick{v}{i}",
                                label_visibility="collapsed", width="content")
                    with st.container(width="stretch"):
                        linked = h.get("existing_id")
                        status = (("Match" if h.get("suggested") else "Linked") if linked
                                  else "New" if s["directory"] else "Unmatched")
                        match_name = s["directory"].get(linked, "")
                        info = " · ".join(h["members"])
                        if match_name and match_name != h["name"]:
                            info += " → " + match_name
                        badge = "riTag" if linked else "riTag riNew"
                        st.html(f'<div class="riPerson"><div><strong>{escape(h["name"])}</strong>'
                                f'<div class="riMinor">{escape(info)}</div></div>'
                                f'<span class="{badge}">{status}</span></div>')
                    with st.popover("⋯", help="Manage " + h["name"]):
                        for action in ("Edit", "Split", "Remove"):
                            st.button(action, key=f"{action}{v}{i}", width="stretch",
                                      on_click=open_editor, args=(s, action, [h["id"]]))
    if not s.get("integrated"):
        with st.expander("Original extraction"):
            st.json(s["original"])