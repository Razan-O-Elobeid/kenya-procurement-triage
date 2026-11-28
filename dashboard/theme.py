"""ProcureLens look and feel. Colours live in .streamlit/config.toml; this file only uses
Streamlit's own elements (badges, metrics, bordered containers), no custom CSS.

Status is never shown by colour alone: every badge has a word and an icon.
"""
from datetime import datetime

import streamlit as st

APP = "ProcureLens"
SUBTITLE = "Kenya procurement risk triage"
WORKSPACE = "Review"
HISTORY = "Research and evaluation"

PRIORITY = {True: ("Prioritised", "orange", ":material/flag:"),
            False: ("Not prioritised", "gray", ":material/remove:")}
STATUS = {"new": ("Awaiting review", "gray", ":material/inbox:"),
          "under review": ("In progress", "blue", ":material/pending:"),
          "cleared": ("Completed: cleared", "green", ":material/check_circle:"),
          "escalated": ("Completed: escalated", "red", ":material/report:")}


def status_label(s):
    return STATUS.get(s, (s,))[0]


def priority_label(flag):
    return PRIORITY[bool(flag)][0]


def badges(flag=None, status=None, extra=None):
    """A row of badges: priority, review status, then any extra (label, colour, icon)."""
    items = []
    if flag is not None:
        items.append(PRIORITY[bool(flag)])
    if status is not None:
        items.append(STATUS.get(status, (status, "gray", None)))
    items += extra or []
    st.markdown("&nbsp;&nbsp;".join(f":{colour}-badge[{(icon + ' ') if icon else ''}{label}]"
                                    for label, colour, icon in items))


def area_header(area, title, caption=None):
    """Page title with the area it belongs to, so the two areas are never confused."""
    icon = ":material/assignment:" if area == WORKSPACE else ":material/history_edu:"
    st.caption(f"{icon} {area}")
    st.title(title)
    if caption:
        st.caption(caption)


def read_only_notice(manifest=None):
    when = "the final held-out evaluation (19 Nov 2026)" if manifest and manifest.get("mode") == "deployment" \
        else "the loaded research bundle"
    st.info(f"**Research and evaluation.** Read-only results from {when}. Separate from the review queue.",
            icon=":material/lock:")


def indicator_column(tags, label="Indicators"):
    """Indicator tags as amber chips in a table cell (a native, read-only column type). The words are
    the meaning; the colour only helps scanning. Full sentences are on the case page."""
    return st.column_config.MultiselectColumn(label, options=list(tags), color="orange", disabled=True,
                                              width="large", help="All red-flag indicators that fired, one chip "
                                              "each. If a cell is too narrow, widen the column or open the case: "
                                              "the case page lists every indicator in full.")


DATE_COLUMN = {"width": 120}


def when(iso):
    """ISO timestamp to '26 Nov 2026, 15:10 UTC'."""
    try:
        return datetime.fromisoformat(str(iso)).strftime("%d %b %Y, %H:%M UTC")
    except ValueError:
        return str(iso)
