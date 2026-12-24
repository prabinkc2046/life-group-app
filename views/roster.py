"""views/roster.py — Streamlit interface for the shared roster."""
from datetime import date
from html import escape
from hashlib import sha256
import streamlit as st
from modules import page_cache
from modules.authentication import require_permission, has_permission
from modules.database import get_database
from modules.schedule import events, today
from modules.roster import (pending_decision, ROLE, read, DUTIES, current, editable, label, options, issues,
                            household, overlap, suggest, commit)
from modules.roster_import import COLUMNS, columns_for, clean, decode, review, csv_template
from views.meeting_schedule import CSS, fmt

HEIGHT = 680

STYLE = """
<style>
.sc-stats{display:grid!important;grid-template-columns:repeat(4,minmax(0,1fr))!important;gap:10px!important}
.sc-stat{min-width:0}
.ro-card{display:grid;grid-template-columns:62px minmax(0,1fr);gap:14px;background:#fff;color:#183b32;
border:1px solid #dfe8e2;border-radius:16px;padding:14px;margin-bottom:10px;overflow-wrap:anywhere}
.ro-date{align-self:start;text-align:center;background:#e4f0e9;border-radius:12px;padding:8px 0;
font:600 13px system-ui;color:#185c4a}
.ro-date b{display:block;font-size:25px;line-height:1.2}
.ro-meta{display:flex;flex-wrap:wrap;gap:8px;align-items:center;font-weight:700;margin-bottom:8px}
.ro-review{background:#fbf1da;color:#67491c;border-radius:20px;padding:2px 10px;font-size:12px}
.ro-duties{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px}
.ro-duty{background:#f7f8f5;border:1px solid transparent;border-radius:10px;padding:7px 10px;font-weight:600}
.ro-duty small{display:block;font-weight:500;color:#6b7c75}
.ro-duty.mine{background:#e4f0e9;border-color:#185c4a}
.ro-duty.open{background:#fffaf0;border:1px dashed #d69b39}
.ro-note{margin-top:8px;font-size:13px;color:#6b7c75}
.st-key-ro_filter [role="radiogroup"]{gap:8px;flex-wrap:wrap}
.st-key-ro_filter label{background:#fff;border:1px solid #dfe8e2;border-radius:24px;padding:6px 14px;margin:0}
.st-key-ro_filter label:has(input:checked){background:#e4f0e9;border-color:#185c4a}
@media(max-width:640px){
.sc-stats{grid-template-columns:repeat(2,minmax(0,1fr))!important}
.st-key-sc_panel,.ro-skel{height:auto!important;max-height:none!important;overflow:visible!important}
.ro-card{grid-template-columns:50px minmax(0,1fr);gap:10px;padding:10px}
.ro-duties{grid-template-columns:repeat(2,minmax(0,1fr))}}
</style>"""


def heading(items=None):
    active = [m for m in items or [] if editable(m)]
    counts = [len(active),sum(all(current(m)[:3]) for m in active),
              sum(not m["host_household_id"] for m in active),
              sum(sum(not k for k in current(m)[:3]) for m in active)]
    cards = ""
    for title,n in zip(["Upcoming","Complete","Host gaps","Open duties"],counts):
        value = (f"<b>{n}</b>" if items is not None else
                 '<div class="sc-line" style="width:50%;margin:10px auto 0"></div>')
        cards += f'<div class="sc-stat">{title}{value}</div>'
    return CSS + STYLE + f"""<div class="sc-head"><small>MAIN MENU / ROSTER</small>
    <h1>Group roster</h1><p>Upcoming duties for the selected year · Brisbane time</p></div>
    <div class="sc-stats">{cards}</div>"""


def skeleton(slot):
    def bar(width,height=14,extra=""):
        return f'<div class="sc-line" style="width:{width};height:{height}px;margin:0 0 10px;{extra}"></div>'
    pills = "".join(bar(w,34,"border-radius:24px") for w in ("100px","90px","110px"))
    duties = "".join(bar("100%",46) for _ in range(3))
    card = (f'<div class="ro-card">{bar("100%",62)}<div>{bar("45%")}'
            f'<div class="ro-duties">{duties}</div></div></div>')
    slot.html(heading()+f'<div class="sc-panel ro-skel" role="status" aria-label="Loading roster" '
              f'style="height:{HEIGHT}px;overflow:hidden">{bar("110px",12)}{bar("100%",40)}'
              f'{bar("55%",28)}<div style="display:flex;gap:8px">{pills}</div>{card*4}</div>')


def show_list(data,items,user):
    view = st.radio("Filter",["Upcoming","My duties","Open duties","All dates"],
                    horizontal=True,label_visibility="collapsed",key="ro_filter")
    rows = []
    for m in items:
        day = date.fromisoformat(m["meeting_date"])
        values = current(m)
        mine = [bool(k and k==(user["user_id"] if ROLE[i]==1 else data["people"][user["user_id"]]["household_id"]))
                for i,k in enumerate(values[:5])]
        if view!="All dates" and not editable(m):
            continue
        if view=="My duties" and not any(mine) or view=="Open duties" and all(values[:3]):
            continue
        if m["status"]!="Scheduled":
            body = escape(m["status"])
            tag = "No gathering"
        else:
            boxes = []
            for i,k in enumerate(values[:5]):
                if i>=3 and not k:
                    continue
                kind = " mine" if mine[i] else "" if k else " open"
                you = " · You ✓" if mine[i] else ""
                boxes.append(f'<div class="ro-duty{kind}"><small>{DUTIES[i]}{you}</small>'
                             f'{escape(label(data,i,k))}</div>')
            body = '<div class="ro-duties">'+"".join(boxes)+'</div>'
            if values[5] and user["role"] in ("Admin","Editor"):
                body += '<div class="ro-note">Planner note · '+escape(values[5])+'</div>'
            tag = fmt(m["meeting_time"])
            if editable(m) and issues(data,m,values):
                tag += ' <span class="ro-review">Review</span>'
        rows.append(f'<div class="ro-card"><div class="ro-date">{day:%b}<b>{day.day}</b></div>'
                    f'<div><div class="ro-meta">{day:%A} · {tag}</div>{body}</div></div>')
    if rows:
        st.html("".join(rows))
    else:
        st.info("No matching dates in this year.",icon=":material/event_busy:")


def confirmation(data,changes,source):
    if not changes:
        st.caption("No changes to save.")
        return
    report,shared = [],[]
    for mid,values in changes.items():
        m = data["events"][mid]
        row = {"Date":m["meeting_date"]}
        for i,(before,after) in enumerate(zip(current(m),values)):
            text = label(data,i,after)
            if before!=after:
                text = label(data,i,before)+" → "+text
            row[DUTIES[i]] = text
        report.append(row)
        if overlap(data,values):
            shared.append(m["meeting_date"])
    st.divider()
    st.write(f"**Review changes · {len(report)} meeting(s)**")
    st.dataframe(report,hide_index=True,width="stretch",height=min(245,40+36*len(report)))
    if any(v[5] for v in changes.values()):
        st.caption("Planner notes are included in admin and editor exports. Review free text manually.")
    if shared:
        st.warning("The same household has multiple duties on "+", ".join(shared))
    token = source+sha256(repr((changes,report)).encode()).hexdigest()[:14]
    with st.form("confirm_"+token,border=False):
        ok = st.checkbox("I reviewed these assignments and want to publish them.",key="ok_"+token)
        button = st.empty()
        with button:
            clicked = st.form_submit_button("Save roster",key="save_"+token,type="primary",
                                            width="stretch",icon=":material/check:")
        if clicked:
            if not ok:
                st.toast("Confirm the preview first.",icon="⚠️")
                return
            with button:
                st.form_submit_button("Saving…",key="saving_"+token,type="primary",disabled=True,width="stretch")
            return changes,source


def manual(data,upcoming):
    by_id = {m["meeting_id"]:m for m in upcoming}
    mid = st.selectbox("Meeting",list(by_id),format_func=lambda k:
        date.fromisoformat(by_id[k]["meeting_date"]).strftime("%a %d %b %Y")+" · "+fmt(by_id[k]["meeting_time"]),
        key="ro_meeting")
    m = by_id[mid]
    selected = []
    values = current(m)
    note = st.text_input("Planner notes · Admins and editors only",values[5],
                         key=f"ro_note_{mid}_{m['updated_at']}",max_chars=1000,
                         placeholder="e.g. Steph away",
                         help="Use ‘Mel/Ant away’ or ‘Steph away’ for unique first names. Separate groups with a semicolon.")
    pools = options(data,mid,note)
    st.markdown("**Who’s doing what**")
    for i,column in enumerate([*st.columns(3),*st.columns(2)]):
        pool,old = pools[ROLE[i]],values[i]
        choices = [""]+sorted(pool,key=lambda k:label(data,i,k).casefold())
        if old not in choices:
            choices.append(old)
        def display(k,i=i,pool=pool):
            return label(data,i,k)+(" · unavailable" if k and k not in pool else "")
        selected.append(column.selectbox(DUTIES[i],choices,index=choices.index(old),format_func=display,
                          key=f"ro_{mid}_{m['updated_at']}_{i}"))
    selected.append(note)
    st.caption("Choose Unassigned to clear a duty. Only volunteer households can host. "
               "All active adults can lead unless marked away.")
    problems = issues(data,m,selected)
    if problems:
        st.warning(", ".join(problems))
        return
    return confirmation(data,{mid:tuple(selected)} if tuple(selected)!=current(m) else {},"MANUAL")


def rotation(data,year,upcoming):
    st.info("Fills empty duties only, sharing turns fairly. Nothing is saved until you review it.",
            icon=":material/autorenew:")
    with st.expander("How suggestions are chosen"):
        st.write("Prefers separate households, fewer annual turns per duty, then a longer break "
                 "since the last turn. Unanswered RSVPs count as available.")
    a,b = st.columns(2)
    dates = [date.fromisoformat(m["meeting_date"]) for m in upcoming]
    start = a.date_input("From",dates[0],min_value=dates[0],max_value=dates[-1],format="DD/MM/YYYY")
    end = b.date_input("Through",dates[-1],min_value=dates[0],max_value=dates[-1],format="DD/MM/YYYY")
    if not start or not end or start>end:
        st.warning("Choose a valid date range.")
        return
    chosen = {m["meeting_id"]:m for m in upcoming if start.isoformat()<=m["meeting_date"]<=end.isoformat()}
    held = [m["meeting_date"] for m in chosen.values() if pending_decision(m)]
    if held:
        st.info("Excluded from rotation pending confirmation · "+", ".join(held))
    chosen = {k:m for k,m in chosen.items() if not pending_decision(m)}
    co = st.checkbox("Suggest a co-leader")
    second = st.checkbox("Suggest a second food household",True)
    changes = suggest(data,year,chosen,co,second)
    blocked = [m["meeting_date"] for mid,m in chosen.items() if issues(data,m,current(m))]
    if blocked:
        st.warning("Fix unavailable assignments in Assign first. "+", ".join(blocked))
        return
    gaps = sum(sum(not changes.get(mid,current(m))[i] for i in [0,1,2]+([3] if co else [])+([4] if second else [])) for mid,m in chosen.items())
    if gaps:
        st.warning(f"{gaps} duties have no eligible candidate and will stay open.")
    return confirmation(data,changes,"ROTATION")


def upload(data,year,upcoming):
    st.markdown("**1 · Get the template** (or use your existing CSV)")
    st.download_button("Download CSV template", csv_template(upcoming),
                       f"Roster-{year}.csv", mime="text/csv", on_click="ignore",
                       key=f"ro_template_{year}", icon=":material/download:", width="stretch")
    st.markdown("**2 · Upload your plan**")
    st.caption("Use household names for hosting and food, and adult first names for leaders. "
               "Each household needs an active adult. Hosts must agree to host. Blank cells keep existing assignments.")
    file = st.file_uploader("Select an existing Excel or CSV plan",type=["xlsx","csv"],
                            key=f"ro_file_{year}_{st.session_state.get('ro_imported',0)}")
    if not file:
        return
    raw = file.getvalue()
    excel = file.name.lower().endswith(".xlsx")
    prefix = sha256(raw).hexdigest()[:12]
    try:
        sheet = None
        if excel:
            sheets = decode(raw,True)
            sheet = sheets[0] if len(sheets)==1 else st.selectbox("Worksheet",sheets,key=prefix+"_sheet")
        lines = decode(raw,excel,sheet)
    except ImportError:
        st.error("Install openpyxl or export your plan as CSV.")
        return
    except Exception:
        st.error("Cannot read this file. Use a plain XLSX or UTF-8 CSV under 5 MB, 1,000 rows and 80 columns.")
        return
    prefix += str(sheet)
    try:
        columns = columns_for(lines[0])
    except ValueError as exc:
        st.error(str(exc))
        return
    ignored = [str(name) for j,name in enumerate(lines[0]) if j not in columns and clean(name)]
    if ignored:
        st.warning("Columns skipped · " + ", ".join(ignored))
    overwrite = st.checkbox("Replace existing assignments where the file has a value",key=prefix+"_replace")
    changes,errors = review(data,year,lines,1,columns,overwrite)
    if errors:
        st.error("Nothing imported. Correct these items and upload again.")
        st.text("\n".join(errors))
        return
    return confirmation(data,changes,"IMPORT")


@st.fragment
def panel(user,data):
    years = sorted({int(m["cycle_year"]) for m in data["events"].values()})
    if not years:
        st.info("Generate a year in Meeting Schedule first.")
        return
    default = next((y for y in years if y>=today().year),years[-1])
    bar = st.empty()
    job = None
    with st.container(key="sc_panel",height=HEIGHT,border=True):
        year = st.selectbox("Roster year",years,index=years.index(default),key="ro_year")
        items = events(data,year)
        bar.html(heading(items))
        upcoming = [m for m in items if editable(m)]
        names = ["Roster"]
        if has_permission(user,"manage_meetings"):
            names.extend(["Assign","Rotation","Bulk upload"])
        for name,tab in zip(names,st.tabs(names,key="ro_tabs")):
            with tab:
                if name=="Roster":
                    show_list(data,items,user)
                elif not upcoming:
                    st.info("No upcoming scheduled meetings. Check Meeting Schedule.")
                elif name=="Assign":
                    job = manual(data,upcoming) or job
                elif name=="Rotation":
                    job = rotation(data,year,upcoming) or job
                else:
                    job = upload(data,year,upcoming) or job
    if not job:
        return
    try:
        commit(user,data,*job)
    except PermissionError:
        st.rerun()
    except ValueError as error:
        st.toast(str(error),icon="⚠️")
    except Exception:
        st.toast("Save unconfirmed. Refresh and check the roster before retrying.",icon="⚠️")
    else:
        if job[1]=="IMPORT":
            st.session_state.ro_imported = st.session_state.get("ro_imported",0)+1
        try:
            data.update(read(get_database(),user))
        except Exception:
            st.rerun()
        st.toast(f"Saved {len(job[0])} meeting(s).",icon="✅")
    st.rerun(scope="fragment")


def render(user,slot):
    require_permission(user,"view_roster")
    try:
        data = page_cache.fetch("roster",user,lambda: read(get_database(),user))
    except (ValueError,PermissionError) as exc:
        slot.error(str(exc))
        return
    except Exception:
        slot.error("Could not load roster. Check the sheet headers and refresh.")
        return
    with slot.container():
        panel(user,data)