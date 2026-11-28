"""Frozen-against-live comparison for historical records, and the scoring-service status.

The comparison sends a historical record to the scoring service exactly as stored and shows both
results. It writes nothing: historical cases stay read-only and nothing enters the workspace.
"""
from datetime import datetime, timezone

import streamlit as st

from dashboard import api_client, content
from dashboard import workspace as ws

MATCH_TOL = 1e-9


def compare_panel(r, row_id):
    if api_client.settings()[0] is None:
        st.caption("The live scoring service is not configured here.")
        return
    st.caption("Sends this record, unchanged, to the live scoring service and compares the result with the "
               "frozen run. Nothing is stored.")
    if st.button("Compare with the live scoring service", icon=":material/compare_arrows:", key="hc_compare"):
        with st.spinner("Scoring. If the service was idle it may need up to a minute to wake."):
            try:
                prov = ws.provenance(api_client.call, content.EXPECTED)
                status, body = api_client.call("/score", {"contracts": [api_client.payload_from_row(r)]})
            except ws.Stop as e:
                prov, status, body = None, -1, {"detail": e.reason}
        st.session_state["hc_live"] = {"row": row_id, "status": status, "body": body, "prov": prov,
                                       "at": datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")}
    res = st.session_state.get("hc_live")
    if not res or res["row"] != row_id:
        return
    if res["status"] != 200:
        st.error(f"The scoring service did not return a result ({res['body'].get('detail', res['status'])}).")
        return
    try:
        ws.check_reply(res["body"], res["prov"])
    except ws.Stop as e:
        st.error(f"Not compared: {e.reason}.")
        return
    out = res["body"]["results"][0]
    lines, same = [], True
    for m, name in (("eif", "EIF (deployed)"), ("if", "IF (comparison)")):
        f, lv = float(r[f"score_{m}"]), float(out[f"score_{m}"])
        ok = abs(f - lv) <= MATCH_TOL and bool(r[f"flag_{m}"]) == bool(out[f"flag_{m}"])
        same &= ok
        lines.append(f"- {name}: frozen {f:.6f}, live {lv:.6f}: {'match' if ok else 'differ'}")
    st.markdown("\n".join(lines))
    st.caption(f":material/verified: Model artefact {res['prov']['artifact_sha256'][:12]}, verified against the "
               "frozen artefact.")
    (st.success if same else st.error)(
        f"Live result at {res['at']}: " + ("matches the frozen run." if same else "differs from the frozen run. "
                                            "Please report this."))


def status_panel():
    """Scoring-service health and provenance, fetched through the server."""
    if api_client.settings()[0] is None:
        st.caption("Scoring service: not configured here.")
        return
    h, hb = api_client.call("/health")
    m, mb = api_client.call("/model")
    if h == 200 and m == 200:
        st.success("Scoring service is up.", icon=":material/check_circle:")
        st.json({k: mb.get(k) for k in ("deployed_model", "comparison_model", "thresholds", "artifact_sha256",
                                        "git_commit", "freeze_commit", "history", "parity")}, expanded=False)
    else:
        st.warning(f"Scoring service check failed (health {h}, model {m}): {hb.get('detail') or mb.get('detail')}")
