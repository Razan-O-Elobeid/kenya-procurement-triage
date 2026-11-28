"""Research and evaluation pages. Read-only: frozen bundle records, validated
SHAP attributions, the model comparison and methodology. Nothing here writes anything."""
import json

import numpy as np
import pandas as pd
import streamlit as st

from dashboard import content, live, theme
from dashboard.indicators import FLAGS, GUIDE, sentences
from dashboard.text import LIMITATIONS, MODEL_NAMES, label

H = theme.HISTORY
TOP_N = 5
SHORT = {"eif": "EIF (deployed)", "if": "IF (comparison)"}
NOT_REPORTED = "Not reported"


def go(page, **state):
    st.session_state["page"] = page
    st.session_state.update(state)


def _bundle_or_stop(ctx):
    if ctx.bundle_error:
        st.error(f"Cannot open the research bundle: {ctx.bundle_error}")
        return False
    if ctx.manifest["mode"] != "deployment":  # development and dry-run data must always be labelled
        st.warning(ctx.manifest["banner"])
    return True


def _model(ctx):
    models = ctx.manifest["queue_models"]
    return st.selectbox("Ranking model", models, format_func=lambda m: SHORT.get(m, MODEL_NAMES.get(m, m)),
                        disabled=len(models) == 1, key="model", help="EIF is the deployed model. IF is the comparison.")


@st.cache_data
def _tags(_C, stamp):
    """Every flag that fired, per contract, in FLAGS order."""
    on = {tag: (_C[col].fillna(0).astype(int) == 1).to_numpy() for col, (tag, _) in FLAGS.items() if col in _C}
    return pd.Series([[t for t, m in on.items() if m[i]] for i in range(len(_C))], index=_C["row_id"])


def _shap_chart(top):
    """Horizontal bars with full input names (Streamlit's default chart cuts long labels)."""
    import altair as alt
    d = pd.DataFrame({"Input": top.index, "Contribution": top.values,
                      "Effect": np.where(top.values > 0, "raises the score", "lowers the score")})
    return alt.Chart(d).mark_bar().encode(
        y=alt.Y("Input:N", sort=None, title=None, axis=alt.Axis(labelLimit=240, labelOverlap=False)),
        x=alt.X("Contribution:Q", title="Contribution (teal raises, grey lowers)"),
        color=alt.Color("Effect:N", scale=alt.Scale(domain=["raises the score", "lowers the score"],
                                                    range=["#287D6C", "#7A8A99"]), legend=None),
        tooltip=["Input", alt.Tooltip("Contribution:Q", format=".4f"), "Effect"]).properties(height=36 * len(d))


def _money(v):
    return NOT_REPORTED if pd.isna(v) else f"{v:,.0f}"


def show(v):
    """Display only: missing values read 'Not reported', never 'nan'. The record is unchanged."""
    return NOT_REPORTED if v is None or (not isinstance(v, str) and pd.isna(v)) else str(v)


# ---------- historical cases ----------

def cases_page(ctx):
    theme.area_header(H, "Historical cases", "The frozen 2024 to 2026 test-period ranking, with validated "
                      "explanations for flagged contracts.")
    if not _bundle_or_stop(ctx):
        return
    theme.read_only_notice(ctx.manifest)
    C = ctx.T["contracts"]
    with st.columns([1, 2])[0]:
        model = _model(ctx)
    q = C.sort_values(f"rank_{model}").copy()
    q["indicators"] = [list(x) for x in _tags(C, ctx.stamp).reindex(q["row_id"])]
    a, b = st.columns([3, 1])
    search = a.text_input("Search", placeholder="OCID, buyer, supplier or tender title", key="h_search")
    scope = b.selectbox("Show", ["Flagged at the frozen threshold", "All contracts"], key="h_scope")
    a, b, c = st.columns(3)
    cats = a.multiselect("Category", sorted(q["tender_mainProcurementCategory"].dropna().unique()), key="h_cat")
    meths = b.multiselect("Method", sorted(q["tender_procurementMethod"].dropna().unique()), key="h_meth")
    inds = c.multiselect("Indicator", [t for col, (t, _) in FLAGS.items() if col in C], key="h_ind")
    if scope.startswith("Flagged"):
        q = q[q[f"flag_{model}"]]
    if search.strip():
        hay = q[[x for x in ("ocid", "buyer_name", "supplier_name", "tender_title") if x in q]].astype(str)
        hit = np.zeros(len(q), dtype=bool)
        for x in hay:
            hit |= hay[x].str.contains(search.strip(), case=False, regex=False).to_numpy()
        q = q[hit]
    if cats:
        q = q[q["tender_mainProcurementCategory"].isin(cats)]
    if meths:
        q = q[q["tender_procurementMethod"].isin(meths)]
    for t in inds:
        q = q[q["indicators"].apply(lambda xs, t=t: t in xs)]
    st.caption(f"{len(q):,} contracts, highest rank first. Select a row to open it.")
    cols = {f"rank_{model}": "Rank", "ocid": "OCID", "buyer_name": "Buyer", "supplier_name": "Supplier",
            "indicators": "Indicators", "value_amount": "Value (KES)", "tender_tenderPeriod_endDate": "Tender closed",
            "tender_mainProcurementCategory": "Category", "tender_procurementMethod": "Method"}
    shown = q[list(cols)].rename(columns=cols)
    for col in ("Supplier", "Category"):
        shown[col] = shown[col].map(show)
    shown["Tender closed"] = shown["Tender closed"].astype(str).str[:10]
    if scope == "All contracts":
        shown["Flagged"] = np.where(q[f"flag_{model}"], "Flagged", "Not flagged")
    st.session_state["h_ids"] = q["row_id"].astype(int).tolist()
    st.dataframe(shown, hide_index=True, width="stretch", key="h_table", on_select=_open_selected,
                 selection_mode="single-row",
                 column_config={"Value (KES)": st.column_config.NumberColumn(format="localized"),
                                "Tender closed": st.column_config.TextColumn(**theme.DATE_COLUMN),
                                "Indicators": theme.indicator_column(t for col, (t, _) in FLAGS.items())})
    if len(q):
        a, b = st.columns([3, 1], vertical_alignment="bottom")
        pick = a.selectbox("Or choose a contract", q["row_id"].head(500).tolist(), key="h_pick",
                           format_func=lambda i: _label(C, model, i))
        b.button("Open", on_click=go, args=("hist_case",), kwargs={"hist_row": int(pick)}, key="h_open")
    with st.expander("How to read this list"):
        st.markdown(GUIDE)


def _label(C, model, row_id):
    r = C.loc[C["row_id"] == row_id].iloc[0]
    return f"#{int(r[f'rank_{model}'])} | {r['ocid']} | {str(r.get('buyer_name'))[:40]}"


def _open_selected():
    rows = st.session_state["h_table"].selection.rows
    ids = st.session_state.get("h_ids", [])
    if rows and rows[0] < len(ids):
        go("hist_case", hist_row=ids[rows[0]])


def case_page(ctx):
    st.button("Back to historical cases", icon=":material/arrow_back:", on_click=go, args=("hist",), key="hc_back")
    if not _bundle_or_stop(ctx):
        return
    C, E, B, K = (ctx.T[k] for k in ("contracts", "explanations", "buyers", "categories"))
    ids = set(C["row_id"].astype(int))
    row_id = st.session_state.get("hist_row")
    if row_id is None or int(row_id) not in ids:
        st.info("Choose a contract from the historical cases.")
        return
    row_id = int(row_id)
    r = C.set_index("row_id").loc[row_id]
    theme.area_header(H, str(r["ocid"]), r.get("tender_title") if pd.notna(r.get("tender_title")) else None)
    theme.read_only_notice(ctx.manifest)
    with st.columns([1, 2])[0]:
        model = _model(ctx)
    theme.badges(extra=[("Flagged at the frozen threshold" if r[f"flag_{model}"] else "Not flagged",
                         "orange" if r[f"flag_{model}"] else "gray",
                         ":material/flag:" if r[f"flag_{model}"] else ":material/remove:"),
                        (f"Rank {int(r[f'rank_{model}'])} by {SHORT.get(model, model)}", "blue", None)])
    exp_rep = ctx.manifest["explanations"].get(model, {})
    left, right = st.columns(2)
    with left:
        st.subheader("What to examine")
        st.markdown("\n".join(f"- {x}" for x in sentences(r)) or "No indicator fired.")
        st.subheader("Compared with the training history")
        b = B[B["buyer_id"] == r.get("buyer_id")]
        k = K[K["tender_mainProcurementCategory"] == r.get("tender_mainProcurementCategory")]
        v = r.get("value_amount")
        lines = []
        if len(b):
            bm = b.iloc[0]["buyer_median_value"]
            lines.append(f"Buyer's median award value: {_money(bm)} ({int(b.iloc[0]['buyer_awards'])} awards)"
                         + (f"; this contract is {v / bm:.1f} times that" if pd.notna(v) and bm > 0 else ""))
        else:
            lines.append("This buyer has no awards in the training history.")
        if len(k):
            lines.append(f"Median award in this category: {_money(k.iloc[0]['category_median_value'])}")
        st.markdown("\n".join(f"- {x}" for x in lines))
        st.subheader("Contract record")
        facts = {"Buyer": r.get("buyer_name"), "Supplier (as published)": r.get("supplier_name"),
                 "Supplier (resolved identity)": r.get("supplier_resolved"),
                 "Category": r.get("tender_mainProcurementCategory"), "Method": r.get("tender_procurementMethod"),
                 "Value": _money(r.get("value_amount")), "Currency": r.get("value_currency"),
                 "Tender closed": show(r.get("tender_tenderPeriod_endDate"))[:10],
                 "Signed": show(r.get("dateSigned"))[:10] if pd.notna(r.get("dateSigned")) else None,
                 "Status": r.get("status")}
        st.dataframe(pd.DataFrame({"Field": list(facts), "Value": [show(v) for v in facts.values()]}),
                     hide_index=True, width="stretch")
    with right:
        with st.container(border=True):
            st.subheader("Why the model ranked it here")
            ex = E[(E["row_id"] == row_id) & (E["model"] == model)]
            if exp_rep.get("passed") and len(ex) == 1:
                attr = [c for c in E.columns if c.startswith("attr__")]
                a = ex.iloc[0][attr].astype(float)
                a.index = [label(c[len("attr__"):]) for c in attr]
                top = a.reindex(a.abs().sort_values(ascending=False).index).head(TOP_N)
                st.altair_chart(_shap_chart(top), width="stretch")
                st.markdown("\n".join(f"- {n}: {'raises' if x > 0 else 'lowers'} the anomaly score"
                                      for n, x in top.items()))
                st.caption(f"{exp_rep['method']}; validated under protocol section 8. Contributions describe the "
                           "model's score, not wrongdoing. An input can move the score whether or not its flag "
                           "is set for this contract.")
            else:
                reason = exp_rep.get("reason", "no explanation in this bundle") if not exp_rep.get("passed") \
                    else "not computed for this contract in this bundle"
                st.info(f"No validated attribution is shown for this contract ({reason}). "
                        "Use the scorecard and the historical comparison.")
        with st.container(border=True):
            st.subheader("Frozen against live")
            live.compare_panel(r, row_id)
    with st.expander("Technical details and audit record"):
        m = ctx.manifest["models"][model]
        st.markdown(f"- Model: {MODEL_NAMES.get(model, model)}\n"
                    f"- Score {r[f'score_{model}']:.4f}; threshold {m['threshold']:.4f} ({m['threshold_rule']})\n"
                    f"- Scores higher than {r[f'pct_{model}']:.0%} of training contracts\n"
                    + (f"- R(c) = {r['R']:.3f} (rank {int(r['rank_R'])}), shown as a scorecard, not a ranking"
                       if pd.notna(r["R"]) else "- R(c): not available for this contract"))
        trail = {"bundle": ctx.manifest["bundle"], "git_commit": ctx.manifest.get("git_commit"), "model": model,
                 "threshold": m["threshold"], "threshold_rule": m["threshold_rule"],
                 "explanation": {k: exp_rep.get(k) for k in ("method", "section8_validated", "passed", "reason")},
                 "contract": {k: (None if pd.isna(x) else x) for k, x in r.items()},
                 "file_hashes": ctx.manifest["files"]}
        st.json(trail, expanded=False)
        st.download_button("Download audit record (JSON)", json.dumps(trail, indent=2, default=str),
                           f"historical_{ctx.manifest['bundle']}_{row_id}.json", key="hc_audit")


# ---------- model comparison ----------

def comparison_page(ctx):
    theme.area_header(H, "Model comparison", "Why the Extended Isolation Forest is deployed, and what the "
                      "held-out test showed.")
    st.markdown(content.COMPARISON_TEXT)
    st.subheader("Held-out evaluation: equal review budget (research)")
    st.dataframe(pd.DataFrame(content.EQUAL_BUDGET), hide_index=True, width="stretch")
    st.caption(f"Each model flags 5% of test contracts at the test-period 95th percentile. Source: {content.SOURCE}.")
    st.subheader("Held-out evaluation: operational flagging at the frozen thresholds")
    st.dataframe(pd.DataFrame(content.OPERATIONAL), hide_index=True, width="stretch")
    st.caption("What the service does: each model's frozen training threshold, never recalibrated. The review sets "
               f"differ in size, so recall here is not an equal-budget comparison. Source: {content.SOURCE}.")
    st.subheader("Validation folds (2018 to 2023, fold means)")
    st.dataframe(pd.DataFrame(content.VALIDATION), hide_index=True, width="stretch")
    st.caption("Source: model_evaluation/MODEL_SELECTION_FREEZE.md.")
    if ctx.bundle_error:
        return
    C = ctx.T["contracts"]
    if {"flag_eif", "flag_if"} <= set(C.columns):
        st.subheader("Flagged sets in the loaded bundle")
        e, i = C["flag_eif"].astype(bool), C["flag_if"].astype(bool)
        m = st.columns(3)
        m[0].metric("Flagged by both", int((e & i).sum()))
        m[1].metric("EIF only", int((e & ~i).sum()))
        m[2].metric("IF only", int((i & ~e).sum()))
        st.caption(f"Counted from the loaded bundle ({ctx.manifest['bundle']}, {len(C):,} contracts).")


# ---------- about ----------

def about_page(ctx):
    theme.area_header(H, "Methodology and limitations")
    st.caption("The research pages are shown only in research demonstration mode (TRIAGE_MODE=research). This is a "
               "display setting, not access control or data isolation.")
    st.markdown(content.ABOUT)
    if not ctx.bundle_error:
        m = ctx.manifest
        st.subheader("Loaded research bundle")
        st.markdown(f"- **Contracts:** {m['contracts']}\n- **Historical reference:** {m['history_reference']}"
                    f"\n- **Deployment status:** {m['deployment_status']}"
                    f"\n- **Bundle:** {m['bundle']}, commit {str(m.get('git_commit'))[:7]}")
        rows = [{"Model": MODEL_NAMES.get(k, k), "Threshold": v["threshold"], "Threshold rule": v["threshold_rule"],
                 "Flagged": v["n_flagged"], "Explanation": m["explanations"].get(k, {}).get("method"),
                 "Validated (section 8)": m["explanations"].get(k, {}).get("section8_validated"),
                 "Integrity": m["explanations"].get(k, {}).get("reason")} for k, v in m["models"].items()]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.subheader("Limitations")
    st.markdown(LIMITATIONS)
    st.subheader("Workspace storage")
    st.markdown(f"Current backend: {ctx.store.description}. Cases and reviews are only ever appended.")
    st.subheader("Scoring service")
    live.status_panel()
