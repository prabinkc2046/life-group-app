"""Short-lived navigation snapshots. Never used for authentication or writes."""
from copy import deepcopy
from datetime import datetime
from time import monotonic
from zoneinfo import ZoneInfo
from uuid import uuid4
import streamlit as st

# Only the revision token is shared across sessions in this Python process.
_revision = uuid4().hex
_KEY = "_life_pages_v3"
TTL = {"dashboard":20, "attendance":20, "schedule":60,
       "roster":30, "households":30, "worship":45}


def clear():
    st.session_state.pop(_KEY, None)


def invalidate():
    global _revision
    _revision = uuid4().hex
    clear()


def observe(marker):
    """Called on each fresh membership lookup, even across separate app servers."""
    if st.session_state.get("_life_marker") != marker:
        clear()
    st.session_state["_life_marker"] = marker


def _identity(user):
    return (st.secrets["google_sheets"]["spreadsheet_id"], _revision,
            st.session_state.get("_life_marker"),
            datetime.now(ZoneInfo("Australia/Brisbane")).date(),
            tuple(sorted((k, str(v)) for k,v in user.items())))


def hit(route, user):
    if route not in TTL:
        return False
    entry = st.session_state.get(_KEY, {}).get(route)
    return bool(entry and entry[0] == _identity(user) and monotonic() < entry[1])


def fetch(route, user, loader):
    if hit(route, user):
        return deepcopy(st.session_state[_KEY][route][2])
    identity = _identity(user)
    value = loader()
    if identity == _identity(user):
        st.session_state.setdefault(_KEY, {})[route] = (
            identity, monotonic() + TTL[route], deepcopy(value))
    return value
