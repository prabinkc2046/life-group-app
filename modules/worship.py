"""One published song per meeting. No audio is downloaded or embedded."""
from datetime import datetime
from threading import Lock
from urllib.parse import urlsplit
from modules.database import get_database
from modules.authentication import has_permission
from modules.database import weekly_read
from modules.schedule import ZONE, patch
from modules.households import append_request, generate_id

TAB = "Weekly_Worship"
HEADER = "meeting_id title artist link lyrics updated_by updated_at".split()
LOCK = Lock()


def valid_link(link):
    if not link:
        return ""
    try:
        parts = urlsplit(link)
        if (parts.scheme == "https" and parts.hostname and "." in parts.hostname
                and not parts.username and not parts.password and parts.port in (None,443)
                and not any(c.isspace() or ord(c)<32 or c in '<>\\\"' for c in link)):
            return link
    except ValueError:
        pass
    raise ValueError("Use a full https:// link or leave the link blank.")


def load(db):
    sheet = next((w for w in db.worksheets() if w.title == TAB), None)
    values = sheet.get_all_values() if sheet is not None else []
    return sheet, bool(values), parse(values)


def parse(values):
    if values and values[0] != HEADER:
        raise ValueError("Check the Weekly_Worship headers. Existing data was left untouched.")
    songs = {}
    for i, row in enumerate(values[1:], 2):
        if not any(row):
            continue
        if not row[0] or row[0] in songs:
            raise ValueError(f"Check the meeting ID on Weekly_Worship row {i}.")
        songs[row[0]] = dict(zip(HEADER, list(row)+[""]*7), row=i)
    return songs


def publish(user, meeting, previous, title, artist, link, lyrics, remove=False):
    if not has_permission(user, "manage_worship"):
        raise PermissionError("Only admins and editors can change songs.")
    if remove:
        title = artist = link = lyrics = ""
    else:
        title, artist, link, lyrics = (s.strip() for s in (title, artist, link, lyrics))
        if not title:
            raise ValueError("Enter a song title.")
        valid_link(link)
        if len(lyrics.encode("utf-16-le")) > 98000:
            raise ValueError("Shorten the lyrics to fit one Google Sheets cell.")
    mid = meeting["meeting_id"]
    with LOCK:
        db = get_database()
        meetings, songs, grid = weekly_read(db, user, TAB, parse)
        if meetings.get(mid) != meeting:
            raise ValueError("The meeting changed. Refresh before editing.")
        if songs.get(mid) != previous:
            raise ValueError("Another editor changed this song. Refresh to review it.")
        initialized = bool(grid)
        sheet = db.worksheet(TAB) if grid is not None else None
        if sheet is None:
            sheet = db.add_worksheet(title=TAB, rows=1000, cols=7)
        stamp = datetime.now(ZONE).isoformat(timespec="microseconds")
        row = [mid, title, artist, link, lyrics, user["user_id"], stamp]
        requests = [] if initialized else [patch(sheet,1,0,HEADER)]
        requests.append(patch(sheet,previous["row"],0,row) if previous else append_request(sheet,row))
        action = "REMOVE_SONG" if remove else "SAVE_SONG"
        log = [generate_id("LOG"),stamp,user["user_id"],action,TAB,mid,"Weekly worship"]
        requests.append(append_request(db.worksheet("Audit_Log"),log))
        db.batch_update({"requests":requests})
        return parse(sheet.get_all_values())
