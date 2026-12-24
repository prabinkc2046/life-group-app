"""Read existing plans and generate a template from actual scheduled dates."""
import csv
import io
import re
from datetime import date,datetime
from zipfile import ZipFile
from collections import defaultdict
from modules.roster import ROLE, DUTIES, label, current, issues, editable, options

COLUMNS = ("Date",*DUTIES)
ALIASES = [
    ("date","meeting date","saturday","meeting","day"),
    ("host","hosting","hosting family","venue","host household","location","host family"),
    ("leader","leading","lead","group leader","discussion leader","facilitator"),
    ("food","food family","bringing food","food household","catering","meal","refreshments","food 1","first food household"),
    ("co-leader","co leader","coleader","leader 2","second leader"),
    ("second food household","food 2","second food","food household 2"),
    ("notes","roster notes","availability","availability notes")
]


def clean(x):
    return " ".join(str(x or "").replace("_"," ").split()).casefold()


def csv_template(meetings):
    """Blank assignments, with just the editable dates for the selected year."""
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    for m in meetings:
        if editable(m):
            writer.writerow([date.fromisoformat(m["meeting_date"]).strftime("%d/%m/%Y")] + [""]*6)
    return out.getvalue().encode("utf-8-sig")


def columns_for(names):
    indexes = []
    for title, aliases in zip(COLUMNS, ALIASES):
        matches = [j for j, name in enumerate(names) if clean(name) in aliases]
        if len(matches)>1:
            raise ValueError(f"Keep just one {title} column.")
        indexes.append(matches[0] if matches else None)
    if indexes[0] is None or not any(k is not None for k in indexes[1:]):
        raise ValueError("Use the template headers in the first row, including Date.")
    return indexes


def template(data, meetings):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    book = Workbook()
    ws = book.active
    ws.title = "Roster"
    ws.append(list(COLUMNS))
    for m in meetings:
        if editable(m):
            ws.append([date.fromisoformat(m["meeting_date"])] +
                      [label(data,i,k) if k else "" for i,k in enumerate(current(m))])
    ws.freeze_panes = "B2"
    ws.sheet_view.showGridLines = False
    ws.auto_filter.ref = ws.dimensions
    for col,width in enumerate([20,32,42,32,42,32,55],1):
        ws.column_dimensions[get_column_letter(col)].width = width
    for row in ws:
        for cell in row:
            if cell.row==1:
                cell.fill = PatternFill("solid",fgColor="185C4A")
                cell.font = Font(color="FFFFFF",bold=True)
            elif cell.column==1:
                cell.number_format = "dd/mm/yyyy"
            else:
                cell.font = Font(color="185DA6")
                if cell.data_type in ("f","e"):
                    cell.data_type="s"
    # Give planners unambiguous names without exporting member emails.
    from openpyxl.worksheet.datavalidation import DataValidation
    names = book.create_sheet("Names")
    names.sheet_view.showGridLines = False
    names.freeze_panes = "A2"
    pools = options(data, None)
    for i,pool in enumerate(pools):
        letter = get_column_letter(i+1)
        names.column_dimensions[letter].width = 44
        heading = names.cell(1,i+1,DUTIES[i])
        heading.fill = PatternFill("solid",fgColor="185C4A")
        heading.font = Font(color="FFFFFF",bold=True)
        names_list = sorted(label(data,i,k) for k in pool)
        for r,value in enumerate(names_list,2):
            cell = names.cell(r,i+1,value)
            cell.data_type = "s"
        if names_list and ws.max_row>1:
            formula = f'INDIRECT("Names!${letter}$2:${letter}${len(names_list)+1}")'
            validation = DataValidation(type="list",formula1=formula,allow_blank=True)
            ws.add_data_validation(validation)
            for j,role in enumerate(ROLE):
                if role==i:
                    col = get_column_letter(j+2)
                    validation.add(f"{col}2:{col}{ws.max_row}")
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def decode(raw, is_excel, sheet=None):
    if len(raw)>5_000_000:
        raise ValueError("Use a file under 5 MB.")
    if is_excel:
        from openpyxl import load_workbook
        with ZipFile(io.BytesIO(raw)) as archive:
            if sum(f.file_size for f in archive.infolist())>32_000_000:
                raise ValueError("Workbook too large. Export the roster sheet as CSV.")
        wb = load_workbook(io.BytesIO(raw),read_only=True,data_only=False,keep_links=False)
        try:
            if sheet is None:
                return wb.sheetnames
            ws = wb[sheet]
            if (ws.max_row or 0)>1000 or (ws.max_column or 0)>80:
                raise ValueError("Use up to 1,000 rows and 80 columns.")
            lines = ws.iter_rows()
            return limited(([c.value if c.data_type not in ('f','e') else '=INVALID' for c in row]
                            for row in lines))
        finally:
            wb.close()
    text = raw.decode("utf-8-sig")
    try:
        sep = csv.Sniffer().sniff(text[:4096],delimiters=",;\t").delimiter
    except csv.Error:
        sep = ","
    return limited(csv.reader(io.StringIO(text),delimiter=sep))


def limited(lines):
    out = []
    for line in lines:
        if len(out)>=1000 or len(line)>80:
            raise ValueError("Use up to 1,000 rows and 80 columns.")
        out.append(line)
    if not out:
        raise ValueError("The selected file is empty.")
    return out


def parse_day(value):
    if isinstance(value,datetime):
        return value.date()
    if isinstance(value,date):
        return value
    for fmt in ("%Y-%m-%d","%d/%m/%Y","%d-%m-%Y","%d %b %Y","%d %B %Y"):
        try:
            return datetime.strptime(str(value).strip(),fmt).date()
        except ValueError:
            pass
    raise ValueError("Use DD/MM/YYYY or YYYY-MM-DD.")


def family_name(text):
    return sorted(part.strip() for part in re.split(r"&|/| and ",clean(text)))


def resolve(data,i,value):
    if i==5:
        return str(value).strip()
    i = ROLE[i]
    wanted = clean(value)
    source = data["people"] if i==1 else data["homes"]
    if i!=1:
        wanted = re.sub(r"\s+and\s+"," & ",wanted)
    matches = []
    for key,p in source.items():
        choices = {clean(key),clean(label(data,i,key))}
        if i==1:
            choices.add(clean(p["first_name"]))
        if wanted in choices or (i!=1 and family_name(value)==family_name(p["display_name"])):
            matches.append(key)
    text = str(value)[:65]
    if i==1:
        active = [k for k in matches if source[k]["is_active"] and
                  source[k]["role"] in ("Admin","Editor","Member")]
        if len(active)==1:
            return active[0]
        if not active:
            raise ValueError(f"Add or check ‘{text}’ as an active adult in Households & Members.")
    if len(matches)>1:
        raise ValueError(f"Several matches for ‘{text}’. Use the directory ID or full roster label.")
    if not matches:
        raise ValueError(f"Check the household name ‘{text}’ in Households & Members.")
    home = source[matches[0]]
    if not home["is_active"]:
        raise ValueError(f"Household ‘{text}’ is inactive.")
    if i==0 and not home["can_host"]:
        raise ValueError(f"‘{text}’ must agree to host. Check hosting availability or choose another host.")
    if matches[0] not in options(data,None)[2]:
        raise ValueError(f"Link an active adult to ‘{text}’ in Households & Members.")
    return matches[0]


def review(data,year,lines,header,columns,overwrite):
    if columns[0] is None or all(i is None for i in columns[1:]):
        return {},["Map Date and at least one duty."]
    used = [i for i in columns if i is not None]
    if len(set(used))!=len(used):
        return {},["Choose a different column for each field."]
    dates = defaultdict(list)
    for m in data["events"].values():
        dates[m["meeting_date"]].append(m)
    changes,errors,seen = {},[],set()
    for number,row in enumerate(lines[header:],header+1):
        vals = [row[i] if i is not None and i<len(row) else "" for i in columns]
        if not any(clean(v) for v in vals[1:]):
            continue
        if not any(clean(v) for v in vals[1:6]) and clean(vals[6]) in ("break","week off"):
            continue
        try:
            if any(str(v).startswith("=") for v in vals[:6]) or vals[6]=="=INVALID":

                raise ValueError("Replace formulas or Excel errors with plain values.")
            day = parse_day(vals[0]).isoformat()
            if day in seen:
                raise ValueError("Duplicate date "+day)
            seen.add(day)
            if len(dates[day])!=1 or str(dates[day][0]["cycle_year"])!=str(year):
                raise ValueError(f"{day} needs one matching date in the selected year's schedule.")
            m = dates[day][0]
            if not editable(m):
                raise ValueError(f"{day} is past, off or cancelled.")
            proposed = list(current(m))
            problems = []
            for i,v in enumerate(vals[1:]):
                if not clean(v):
                    continue
                try:
                    k = resolve(data,i,v)
                except ValueError as exc:
                    problems.append(str(exc))
                    continue
                if proposed[i] and proposed[i]!=k and not overwrite:
                    problems.append(f"{DUTIES[i]} already filled. Enable replacements or leave that CSV cell blank.")
                proposed[i] = k
            if not problems:
                problems = issues(data,m,proposed)
                for i,key in enumerate(proposed[:5]):
                    msg = f"{DUTIES[i]} is unavailable or ineligible"
                    if msg in problems:
                        problems[problems.index(msg)] = (
                            f"{DUTIES[i]} · {label(data,i,key)} unavailable. Check RSVPs, away notes and active adults.")
            if problems:
                errors.extend(f"Row {number} · {msg}" for msg in dict.fromkeys(problems))
                continue
            if tuple(proposed)!=current(m):
                changes[m["meeting_id"]] = tuple(proposed)
        except ValueError as exc:
            errors.append(f"Row {number} · {exc}")
    grouped = defaultdict(list)
    for error in errors:
        row, _, message = error.partition(" · ")
        grouped[message].append(row[4:])
    return changes, [("Row " if len(rows)==1 else "Rows ")+", ".join(rows)+" · "+msg
                     for msg,rows in grouped.items()]
