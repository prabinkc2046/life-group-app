import streamlit as st

from pathlib import Path
from html import escape
from datetime import datetime
from zoneinfo import ZoneInfo


# ==================================================
# CONFIGURATION
# ==================================================

PROJECT_DIR = Path(__file__).resolve().parent.parent

CSS_PATH = PROJECT_DIR / "assets" / "style.css"

TIMEZONE = ZoneInfo("Australia/Brisbane")


# ==================================================
# APPLICATION THEME
# ==================================================

def load_theme():

    if not CSS_PATH.exists():

        st.warning(
            "Application stylesheet could not be found."
        )

        return

    css = CSS_PATH.read_text(
        encoding="utf-8"
    )

    st.html(
        f"<style>{css}</style>"
    )


# ==================================================
# PAGE HEADER
# ==================================================

def page_header(title, description=""):

    st.html(f"""
    <div class="page-header">

        <div class="page-title">
            {escape(str(title))}
        </div>

        <div class="page-description">
            {escape(str(description))}
        </div>

    </div>
    """)


# ==================================================
# WELCOME BANNER
# ==================================================

def welcome_banner(first_name):

    current_time = datetime.now(TIMEZONE)

    hour = current_time.hour

    if hour < 12:

        greeting = "Good morning"

    elif hour < 18:

        greeting = "Good afternoon"

    else:

        greeting = "Good evening"

    formatted_date = current_time.strftime(
        "%A, %d %B %Y"
    )

    st.html(f"""
    <div class="welcome-banner">

        <h1>
            {greeting}, {escape(str(first_name))} 👋
        </h1>

        <p>
            Welcome to your Life Group.
        </p>

        <div class="welcome-date">
            {formatted_date}
        </div>

    </div>
    """)


# ==================================================
# SIDEBAR SECTION LABEL
# ==================================================

def sidebar_section(title):

    st.html(f"""
    <div class="sidebar-section">

        {escape(str(title))}

    </div>
    """)