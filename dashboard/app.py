"""ProcureLens: Kenya procurement risk triage. Two separate areas:

  Review                    contracts imported or scored through the live API, with reviews
  Research and evaluation   the frozen bundle, model comparison and methodology, read-only
The split is a convenience, not access control.

The app never fits or explains anything. Live scores come from the scoring API (key kept on
the server); historical records come from a frozen bundle whose file hashes are checked.

Run from the repo root:  streamlit run dashboard/app.py
Bundle:        TRIAGE_BUNDLE (default results/dashboard/dev_fold5)
Workspace:     TRIAGE_STORE=local (default): TRIAGE_WORKSPACE_DIR (default workspace_data/), one JSON-lines file
               TRIAGE_STORE=blob: TRIAGE_BLOB_ACCOUNT_URL, TRIAGE_BLOB_CONTAINER, TRIAGE_BLOB_NAME (managed identity)
Live scoring:  TRIAGE_API_URL and TRIAGE_API_KEY
Hosted use:    TRIAGE_DASHBOARD_PASSPHRASE (login gate), TRIAGE_HOSTED=1 (temporary-storage notes)
Display mode:  TRIAGE_MODE=auditor (default: review pages and Help & About) or research (adds the
               research and evaluation pages). A display setting, not access control.
"""
import os
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dashboard import api_client, content, theme  # noqa: E402
from dashboard import views_history as vh  # noqa: E402
from dashboard import views_workspace as vw  # noqa: E402
from dashboard import workspace as ws  # noqa: E402
from dashboard.access import require_passphrase  # noqa: E402
from dashboard.bundle import load_bundle  # noqa: E402
from dashboard.store import make_store  # noqa: E402

BUNDLE = Path(os.environ.get("TRIAGE_BUNDLE", ROOT / "results" / "dashboard" / "dev_fold5"))
STORE = Path(os.environ.get("TRIAGE_WORKSPACE_DIR", ROOT / "workspace_data")) / "events.jsonl"
HOSTED = os.environ.get("TRIAGE_HOSTED") == "1"
MODE = os.environ.get("TRIAGE_MODE", "auditor").strip().lower() or "auditor"
RESEARCH_PAGES = {"hist", "hist_case", "compare", "about"}

NAV = {theme.WORKSPACE: [("workspace", "Review queue", ":material/assignment:"),
                         ("import", "Import contracts", ":material/upload_file:"),
                         ("score", "Score one contract", ":material/calculate:"),
                         ("help", "Help & About", ":material/help:")],
       theme.HISTORY: [("hist", "Historical cases", ":material/history_edu:"),
                       ("compare", "Model comparison", ":material/compare:"),
                       ("about", "Methodology and limitations", ":material/info:")]}
PARENT = {"case": "workspace", "hist_case": "hist"}  # detail pages sit under their list

st.set_page_config(page_title=theme.APP, page_icon=":material/policy:", layout="wide")
if MODE not in ("auditor", "research"):
    st.error("TRIAGE_MODE must be auditor or research.")
    st.stop()
require_passphrase()
RESEARCH = MODE == "research"
if not RESEARCH:
    NAV.pop(theme.HISTORY)


@st.cache_resource
def get_store(path, hosted, kind):
    return make_store(path, hosted)


@st.cache_data(show_spinner="Loading the research bundle")
def get_bundle(path, stamp):
    return load_bundle(path)


@st.cache_data(show_spinner="Indexing historical records")
def get_index(path, stamp):
    _, T = load_bundle(path)
    cols = ["row_id", "ocid"] + [f for f in ws.SCORING_FIELDS if f in T["contracts"].columns]
    return ws.frozen_index(T["contracts"][cols].to_dict("records"))


def stamp(path):
    """Changes whenever any bundle file changes, so the hashes are checked again."""
    return tuple(sorted((p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in Path(path).iterdir()))


class Ctx:
    def __init__(self):
        try:
            self.store = get_store(str(STORE), HOSTED, os.environ.get("TRIAGE_STORE", "local"))
        except (ValueError, ImportError) as e:
            st.error(f"Workspace storage is not configured correctly: {e}")
            st.stop()
        self.hosted = HOSTED
        self.research = RESEARCH
        self.api_ready = api_client.settings()[0] is not None
        self.manifest = self.T = self.index = self.stamp = None
        self.bundle_error = None
        try:
            self.stamp = stamp(BUNDLE)
            self.manifest, self.T = get_bundle(str(BUNDLE), self.stamp)
            if set(ws.SCORING_FIELDS) <= set(self.T["contracts"].columns):
                self.index = get_index(str(BUNDLE), self.stamp)
        except (FileNotFoundError, ValueError, KeyError) as e:
            self.bundle_error = str(e) or type(e).__name__
        self.cases = self.refresh()

    def refresh(self):
        return ws.fold(self.store.events())

    @property
    def bad_lines(self):
        return self.store.bad_lines


def nav(page):
    st.session_state["page"] = page


page = st.session_state.setdefault("page", "workspace")
if page in RESEARCH_PAGES and not RESEARCH:  # every route to a research page ends here in auditor mode
    page = st.session_state["page"] = "workspace"
with st.sidebar:
    st.title(theme.APP)
    st.caption(theme.SUBTITLE)
    current = PARENT.get(page, page)
    for area, items in NAV.items():
        st.subheader(area, divider="gray")
        for key, title, icon in items:
            st.button(title, icon=icon, key=f"nav_{key}", on_click=nav, args=(key,), width="stretch",
                      type="primary" if key == current else "tertiary")
    st.divider()
    st.caption(content.DISCLAIMER)
    if RESEARCH:
        st.caption(":material/science: Research demonstration mode")

ctx = Ctx()
if ctx.bundle_error and page in ("workspace", "import", "score", "case"):
    st.caption(f":material/warning: Historical comparison unavailable: {ctx.bundle_error}")
{"workspace": vw.queue_page, "case": vw.case_page, "import": vw.import_page, "score": vw.score_page,
 "help": vw.help_page,
 "hist": vh.cases_page, "hist_case": vh.case_page, "compare": vh.comparison_page,
 "about": vh.about_page}.get(page, vw.queue_page)(ctx)
