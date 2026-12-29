"""Bulk upload tab. The roster page supplies its shared confirmation and save flow."""
from hashlib import sha256

import streamlit as st

from modules.authentication import has_permission
from modules.roster_import import clean, columns_for, csv_template, decode, review


def _template(user, data, year, upcoming, *, confirm):
    if not has_permission(user, "manage_meetings"):
        return
    st.download_button("CSV template", csv_template(upcoming), f"Roster-{year}.csv",
                       mime="text/csv", on_click="ignore", key=f"ro_template_{year}",
                       icon=":material/download:", width="content", type="tertiary")
    with st.expander("How to fill in the template"):
        st.write("Keep the original column headings. Use household names for every duty, "
                 "including the study lead and two different snack households. Each household needs an active "
                 "adult. Hosts must have agreed to host.")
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
    return confirm(user, data, changes, "IMPORT")


def _flow(user, data, year, upcoming, *, confirm):
    if not has_permission(user, "manage_meetings"):
        return
    if user.get("role") != "Admin":
        st.subheader("Import a template")
        return _template(user,data,year,upcoming,confirm=confirm)

    from views import roster_household_review as editor
    owner = user["user_id"]
    s = st.session_state.get(editor.KEY)
    if s and s.get("owner") != owner:
        st.session_state.pop(editor.KEY,None)
        s = None
    if s:
        if s["data"]["selected_year"] != year:
            st.info(f"Return to {s['data']['selected_year']} to continue your draft.")
        else:
            editor.render()
        if s["data"]["selected_year"] != year:
            editor.restart()
        return

    st.html(f'<div class="riTitle">Import a roster</div><div class="riSub">Use your own layout or start with the {year} template.</div>')
    mode = st.segmented_control("Import method",["Upload","Paste","Template"],
        default="Upload",key=f"ri_mode_{year}",label_visibility="collapsed",width="stretch")
    if mode=="Template":
        return _template(user,data,year,upcoming,confirm=confirm)
    if not mode:
        return
    if mode=="Upload":
        source = st.file_uploader("Choose your roster",label_visibility="collapsed",
            type=["pdf","png","jpg","jpeg","xlsx","csv","txt","tsv"],key=f"ri_file_{year}")
        if source and source.name.lower().endswith(".xlsx"):
            st.caption("All visible worksheets will be included.")
    else:
        source = st.text_area("Roster text",height=170,key=f"ri_text_{year}",
                              placeholder="Paste dates, households and duties here").strip()
    st.caption("AI reads this source when you continue. Nothing is saved yet.")
    busy = st.empty()
    if not st.button("Review households",type="primary",key="ri_extract",disabled=not source):
        return
    from modules.roster_extractor import extract_roster
    from modules.roster_review import read_live
    from modules.ai_client import AIError
    try:
        with working(busy, "ri_extract"):
            uid,directory = read_live()
            if uid != owner:
                raise PermissionError
            result = extract_roster(source,year)
        if not result["events"]:
            st.warning("No meeting dates found. Try another file or paste the roster.")
            return
        editor.start(result,directory)
        st.session_state[editor.KEY].update(owner=owner,integrated=True)
    except PermissionError:
        st.error("Administrator access required.")
        return
    except (AIError,ValueError) as exc:
        st.error(str(exc))
        return
    except Exception:
        st.error("Could not read the roster or household directory. Check the file and refresh.")
        return
    st.rerun()
STYLE = """
<style>
.st-key-riFlow{container-type:inline-size;--pine:#155946;--ink:#153e34;--line:#dfeae4}
.st-key-riFlow button{min-height:44px}
.st-key-riFlow [data-testid="stFileUploaderDropzone"]{background:#f4f9f6;border:1.5px dashed #92b6a7;border-radius:16px;min-height:138px;padding:20px;justify-content:center;flex-wrap:wrap}
.st-key-riFlow [data-testid="stFileUploaderDropzone"]:hover{border-color:#185c4a;background:#edf6f0}
.st-key-riFlow [data-testid="stFileUploaderDropzone"] button{background:white;border-color:#bfd6ca}
.st-key-riFlow [data-testid="stButtonGroup"]{background:#eef4f0;padding:4px;border-radius:14px}
.st-key-riFlow [data-testid="stButtonGroup"] button{border:0!important;border-radius:11px!important}
.st-key-riFlow [data-testid="stButtonGroup"] button[aria-pressed="true"]{background:#fff!important;color:#165443!important;box-shadow:0 2px 6px #174c3520}
.st-key-riFlow [data-testid="stButtonGroup"] button[aria-pressed="true"] p{color:#165443!important}
.riSteps{display:flex;align-items:center;gap:10px;color:#61796f;font-size:.86rem;font-weight:550;margin:5px 0 12px}
.riSteps i{height:2px;background:#dce8e1;flex:1}
.riSteps span{display:flex;align-items:center;gap:6px}
.riSteps b{display:grid;place-items:center;border-radius:50%;width:26px;height:26px;background:#eff4f1;font-size:.8rem}
.riSteps .now{color:#144e3d;font-weight:750}
.riSteps .now b{background:#185c4a;color:white}
.riSteps .done b{background:#ddf1e6;color:#136448}
.riTitle{font-size:1.3rem;font-weight:750;letter-spacing:-.035em;color:#153e34;line-height:1.35}
.riSub,.riMinor{font-size:.87rem;line-height:1.45;color:#577369;overflow-wrap:anywhere}
.riSub{margin-top:3px}
.riTag{display:inline-block;padding:3px 8px;border-radius:8px;background:#e8f4ed;color:#185d47;font-size:.75rem;font-weight:650;overflow-wrap:anywhere}
.riNew{background:#edf1fa;color:#415887}
.riWarn{color:#875310;font-size:.83rem;line-height:1.45;overflow-wrap:anywhere}
.riPerson{display:flex;align-items:center;justify-content:space-between;gap:6px;color:#183f34;overflow-wrap:anywhere}
.riPerson strong{font-weight:680}
.riLine{height:1px;background:#e1ebe6}
.riDuty{display:grid;grid-template-columns:56px 1fr 1fr 1.35fr;gap:14px;align-items:center;color:#163d32;font-size:.95rem;font-weight:600;overflow-wrap:anywhere}
.riDuty small{display:block;font-size:.76rem;color:#587367;font-weight:500}
.riDate{background:#ecf5ef;border-radius:12px;padding:6px;text-align:center;line-height:1.15;font-size:1.17rem;color:#155946}
.riDate small{font-weight:700;text-transform:uppercase;font-size:.66rem;letter-spacing:.08em;margin-bottom:3px}
.riDetail{padding:12px 0;color:#153e34;overflow-wrap:anywhere}
.riDetail+.riDetail{border-top:1px solid #dce8e1}
.riDetail dl{display:grid;grid-template-columns:minmax(85px,30%) 1fr;margin:6px 0 0;gap:3px 12px;font-size:.9rem}
.riDetail dt{font-weight:500;color:#577369}
.riDetail dd{margin:0}
.st-key-riActions,.element-container:has(> .st-key-riActions),[data-testid="stVerticalBlockBorderWrapper"]:has(> div > .st-key-riActions){
position:sticky!important;top:0!important;z-index:9;background:#fff;padding:7px 0;border-bottom:1px solid #dfeae4}
.st-key-riActions button{min-height:44px!important;white-space:nowrap;padding:6px 11px!important}
.st-key-riFlow :is(.st-key-riActions,.st-key-ri_extract) button,
.st-key-riFlow :is(.st-key-riActions,.st-key-ri_extract) button *{animation:none!important;transform:none!important}
.st-key-riFlow :is(.st-key-riActions,.st-key-ri_extract) button::before,
.st-key-riFlow :is(.st-key-riActions,.st-key-ri_extract) button::after{display:none!important;content:none!important;animation:none!important}
.st-key-riActions button p{font-size:.9rem!important}
@container(max-width:420px){
.st-key-riActions button{padding:5px 7px!important;min-width:0!important}
.st-key-riActions button p{font-size:.8rem!important}
.st-key-riActions [data-testid="stHorizontalBlock"]{gap:4px!important}
}
.st-key-riFlow [class*="st-key-riRow"] [data-testid="stHorizontalBlock"]{flex-wrap:nowrap!important;align-items:center;gap:8px}
.st-key-riFlow [class*="st-key-riRow"] [data-testid="stHorizontalBlock"]>div{min-width:0}
.st-key-riFlow [class*="st-key-riRow"] button{min-width:42px;padding:6px!important;border-radius:12px!important}
.st-key-riFlow [class*="st-key-riRow"]:has(input:checked){background:#eff8f3;border-radius:10px}
@container(max-width:590px){
.riSteps{gap:4px;font-size:.76rem}
.riSteps span{flex-direction:column;gap:4px}
.riSteps i{margin-bottom:20px}
.riPerson{align-items:flex-start;flex-direction:column;gap:3px}
.riDuty{grid-template-columns:44px 1fr;gap:5px 10px;font-size:.9rem}
.riDate{grid-row:span 3;align-self:start}
.riDuty small{display:inline;margin-right:6px}
.riDate small{display:block;margin:0 0 3px}
.st-key-riActions{padding-bottom:6px}
.st-key-riFlow [data-testid="stFileUploaderDropzone"]{padding:12px}
}
</style>"""


def render(user, data, year, upcoming, *, confirm):
    if not has_permission(user,"manage_meetings"):
        return
    st.html(STYLE)
    with st.container(key="riFlow",gap="small"):
        stage = st.session_state.get("_roster_review",{})
        step = 0
        if stage.get("owner")==user.get("user_id") and user.get("role")=="Admin":
            step = {"homes":1,"duties":2,"final":2}.get(stage.get("stage"),0)
        if user.get("role")=="Admin":
            steps = []
            for i,title in enumerate(("Source","Households","Duties")):
                cls = "now" if step==i else "done" if i<step else ""
                mark = "✓" if i<step else str(i+1)
                steps.append(f'<span class="{cls}"><b>{mark}</b>{title}</span>')
            st.html('<div class="riSteps">'+'<i></i>'.join(steps)+'</div>')
        _flow(user,data,year,upcoming,confirm=confirm)

from contextlib import contextmanager

@contextmanager
def working(slot, key):
    """Only mount the busy indicator during the blocking call."""
    try:
        slot.html("""<style>
        @keyframes riWorking{to{transform:rotate(360deg)}}
        .st-key-BUTTON button{pointer-events:none!important}
        .st-key-BUTTON button p::before{display:inline-block!important;content:"";width:12px;height:12px;
        border:2px solid currentColor;border-right-color:transparent;border-radius:50%;
        vertical-align:middle;margin-right:6px;animation:riWorking .75s linear infinite!important}
        </style>""".replace("BUTTON",key))
        yield
    finally:
        slot.empty()
