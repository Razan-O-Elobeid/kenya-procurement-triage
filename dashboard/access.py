"""Passphrase gate. When hosted (TRIAGE_HOSTED=1) it fails closed: no valid passphrase, no access.
Locally it is off unless TRIAGE_DASHBOARD_PASSPHRASE is set.

One shared passphrase, compared in constant time. Failed attempts are slowed down, and after
MAX_FAILS failures in WINDOW seconds (from anyone) the gate locks for LOCK seconds.
"""
import hmac
import os
import threading
import time

import streamlit as st

MAX_FAILS, WINDOW, LOCK, DELAY = 10, 300, 300, 1.0


@st.cache_resource
def _state():
    return {"fails": [], "locked_until": 0.0, "lock": threading.Lock()}


def require_passphrase():
    """Stops the page until the passphrase is entered. Does nothing when no passphrase is set."""
    secret = os.environ.get("TRIAGE_DASHBOARD_PASSPHRASE", "")
    hosted = os.environ.get("TRIAGE_HOSTED") == "1"
    if not secret:
        if hosted:  # fail closed: a hosted app never opens without a passphrase
            st.title("ProcureLens")
            st.error("Access is closed: no passphrase is configured for this hosted service. "
                     "Ask the administrator to set one.")
            st.stop()
        return  # local development only
    if st.session_state.get("authenticated"):
        return
    if len(secret.strip()) < 12:
        st.title("ProcureLens")
        st.error("Access is closed: the configured passphrase is too short to be used. "
                 "Ask the administrator to set a longer one.")
        st.stop()
    s = _state()
    st.title("ProcureLens")
    st.caption("Kenya procurement risk triage. Restricted access for course evaluators. "
               "Enter the passphrase you were given.")
    with st.form("login"):
        given = st.text_input("Passphrase", type="password", key="passphrase")
        sent = st.form_submit_button("Open the dashboard", key="login_button")
    if sent:
        now = time.time()
        with s["lock"]:
            s["fails"] = [t for t in s["fails"] if now - t < WINDOW]
            locked = now < s["locked_until"]
        if locked:
            st.error("Too many failed attempts. Try again in a few minutes.")
        elif hmac.compare_digest(given.encode(), secret.encode()):
            st.session_state["authenticated"] = True
            st.session_state.pop("passphrase", None)
            st.rerun()
        else:
            time.sleep(DELAY)
            with s["lock"]:
                s["fails"].append(now)
                if len(s["fails"]) >= MAX_FAILS:
                    s["locked_until"] = now + LOCK
            st.error("That passphrase is not correct.")
    st.stop()
