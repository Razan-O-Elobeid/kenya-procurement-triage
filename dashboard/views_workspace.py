"""Current Review Workspace pages: review queue, case, import and single-contract scoring.

Every number on these pages comes from cases stored in the workspace. Nothing is borrowed from
the historical bundle except the overlap check, which is labelled as such.
"""
import hashlib
import json
from datetime import date

import pandas as pd
import streamlit as st

from dashboard import api_client, content, theme
from dashboard import workspace as ws
from dashboard.indicators import FLAGS, checks, sentences, tags

W = theme.WORKSPACE
NOT_REPORTED = "(not reported)"
# shown in the queue only when there is something to say
OVERLAP = {"exact": "Identical record", "related": "Same OCID", "none": "", "unavailable": ""}
PCT = "More unusual than"
HISTORY_COL = "In historical data"


def go(page, **state):
    st.session_state["page"] = page
    st.session_state.update(state)


def indicator_record(c):
    """Scores from the API plus two completeness checks read from the submitted record."""
    p = c["payload"]
    return {**c["scores"], "supplier_missing": int(p.get("supplier_name") is None),
            "signing_date_missing": int(p.get("dateSigned") is None),
            "tender_tenderPeriod_endDate": p.get("tender_tenderPeriod_endDate"), "dateSigned": p.get("dateSigned")}


def text_value(v):
    """Display form that keeps not reported, empty text and spaces apart."""
    if v is None:
        return NOT_REPORTED
    if v == "":
        return "(empty text)"
    return v if v.strip() else f"(spaces only: {len(v)})"


def reference(c):
    p = c["payload"]
    return c.get("contract_ref") or p.get("ocid") or f"case {c['case_key'][:8]}"


ORDER = ["Priority", "Review status", "Reference", "Buyer", "Supplier", "Indicators", "Value", "Currency",
         "Tender closed", PCT, "Category", "Method", HISTORY_COL, "Added (UTC)", "Added by"]
TINT = {"Prioritised": "background-color: #FEF3C7; color: #92400E; font-weight: 600",
        "Completed: escalated": "background-color: #FDE8E8; color: #9B1C1C; font-weight: 600"}


def styled(df):
    """Cell tints for priority and escalation. The words carry the meaning; the tint only helps scanning."""
    cols = [c for c in ("Priority", "Review status") if c in df]
    return df.style.map(lambda v: TINT.get(v, ""), subset=cols) if cols and len(df) else df


def case_table(ctx):
    rows = []
    for k, c in ctx.cases.items():
        p, s = c["payload"], c["scores"]
        ov = ws.overlap(p, c["fingerprint"], ctx.index)
        rows.append({"_key": k, "_flag": bool(s.get("flag_eif")), "_score": float(s.get("score_eif", 0)),
                     "_status": c["status"], "_closed": str(p.get("tender_tenderPeriod_endDate"))[:10],
                     "_added": str(c["at"])[:10], "Added (UTC)": theme.when(c["at"]), "Added by": c.get("imported_by") or "",
                     "Currency": text_value(p.get("value_currency")),
                     "Priority": theme.priority_label(s.get("flag_eif")),
                     PCT: f"{s.get('pct_eif', 0):.0%}",
                     "Reference": reference(c), "Buyer": p.get("buyer_name"),
                     "Supplier": text_value(p.get("supplier_name")),
                     "Category": p.get("tender_mainProcurementCategory") or NOT_REPORTED,
                     "Method": p.get("tender_procurementMethod"), "Value": p.get("value_amount"),
                     "Tender closed": str(p.get("tender_tenderPeriod_endDate"))[:10],
                     "Indicators": tags(indicator_record(c)),
                     "Review status": theme.status_label(c["status"]), HISTORY_COL: OVERLAP[ov["kind"]]})
    t = pd.DataFrame(rows)
    if len(t):
        order = ORDER if t[HISTORY_COL].astype(bool).any() else [c for c in ORDER if c != HISTORY_COL]
        t = t[[c for c in t.columns if c.startswith("_")] + order]
        t = t.sort_values(["_flag", "_score"], ascending=[False, False], kind="stable").reset_index(drop=True)
    return t


def export_frames(ctx):
    cases, reviews = [], []
    for c in ctx.cases.values():
        s = c["scores"]
        cases.append({"case_key": c["case_key"], "contract_ref": c.get("contract_ref"), **c["payload"],
                      "prioritised_eif": s.get("flag_eif"), "score_eif": s.get("score_eif"),
                      "training_percentile_eif": s.get("pct_eif"), "score_if": s.get("score_if"),
                      "prioritised_if": s.get("flag_if"), "review_status": c["status"], "scored_at_utc": c["at"],
                      "imported_by_self_declared": c.get("imported_by"), "source": c.get("source"),
                      "model_artifact_sha256": ((c.get("meta") or {}).get("provenance") or {}).get("artifact_sha256")})
        for r in c["reviews"]:
            reviews.append({"case_key": c["case_key"], "reference": reference(c), "at_utc": r["at"],
                            "status": r["status"], "reviewer_self_declared": r["reviewer"], "note": r["note"]})
    safe = lambda df: df.map(ws.safe_cell) if len(df) else df  # noqa: E731
    return safe(pd.DataFrame(cases)), safe(pd.DataFrame(reviews))


def storage_note(ctx):
    st.caption(f":material/history: {content.HISTORY_NOTE}")
    if not ctx.store.persistent:
        st.caption(":material/info: Temporary storage: records are cleared when the service restarts. "
                   "Export them to keep a copy.")


# ---------- review queue ----------

def queue_page(ctx):
    theme.area_header(W, "Review queue", "Most unusual first.")
    storage_note(ctx)
    if ctx.bad_lines:
        st.warning(f"{ctx.bad_lines} unreadable line(s) in the workspace store were skipped.")
    n = ws.counts(ctx.cases)
    m = st.columns(4)
    m[0].metric(":gray-background[:material/inbox: Awaiting review]", n["awaiting"], border=True)
    m[1].metric(":orange-background[:material/flag: Prioritised]", n["prioritised"], border=True,
                help="Contracts not yet completed that are above the review threshold.")
    m[2].metric(":blue-background[:material/pending: In progress]", n["in_progress"], border=True)
    m[3].metric(":green-background[:material/check_circle: Completed]", n["completed"], border=True)

    if ctx.cases:
        a, b, _ = st.columns([1, 1, 3])
        a.button("Import contracts", icon=":material/upload_file:", type="primary", on_click=go, args=("import",),
                 key="top_import", width="stretch")
        b.button("Score one contract", icon=":material/calculate:", on_click=go, args=("score",), key="top_score",
                 width="stretch")
    else:
        with st.container(border=True):
            st.subheader("No contracts yet")
            st.markdown("Import a CSV file or score a single contract to start. Each contract you add appears here "
                        "for review.")
            a, b, _ = st.columns([1, 1, 2])
            a.button("Import contracts", icon=":material/upload_file:", type="primary", on_click=go,
                     args=("import",), key="empty_import")
            b.button("Score one contract", icon=":material/calculate:", on_click=go, args=("score",),
                     key="empty_score")
        return

    t = case_table(ctx)
    view = st.radio("Show", ["Pending", "Completed", "All"], horizontal=True, key="ws_view",
                    help="Completed cases stay stored and can be shown at any time.")
    with st.expander("Filters", expanded=False, icon=":material/filter_list:"):
        search = st.text_input("Search", placeholder="Reference, buyer or supplier", key="ws_search")
        a, b = st.columns(2)
        d_from = a.date_input("Tender closed on or after", value=None, key="ws_from")
        d_to = b.date_input("Tender closed on or before", value=None, key="ws_to")
        a, b = st.columns(2)
        i_from = a.date_input("Added on or after (UTC)", value=None, key="ws_added_from")
        i_to = b.date_input("Added on or before (UTC)", value=None, key="ws_added_to")
        a, b, c = st.columns(3)
        buyers = a.multiselect("Buyer", sorted(t["Buyer"].dropna().unique()), key="ws_buyer")
        meths = b.multiselect("Method", sorted(t["Method"].dropna().unique()), key="ws_method")
        cats = c.multiselect("Category", sorted(t["Category"].dropna().unique()), key="ws_cat")
        a, b, c = st.columns(3)
        stats = a.multiselect("Review status", [theme.status_label(s) for s in ws.STATUSES], key="ws_status")
        inds = b.multiselect("Indicator", [tag for tag, _ in FLAGS.values()], key="ws_ind",
                             help="Cases where all selected indicators fired.")
        only = c.checkbox("Prioritised only", key="ws_prio")

    if view == "Pending":
        t = t[t["_status"].isin(ws.OPEN)]
    elif view == "Completed":
        t = t[~t["_status"].isin(ws.OPEN)]
    if search.strip():
        q = search.strip().lower()
        hit = t[["Reference", "Buyer", "Supplier"]].astype(str).apply(lambda col: col.str.lower().str.contains(
            q, regex=False)).any(axis=1)
        t = t[hit]
    if d_from:
        t = t[t["_closed"] >= d_from.isoformat()]
    if d_to:
        t = t[t["_closed"] <= d_to.isoformat()]
    if i_from:
        t = t[t["_added"] >= i_from.isoformat()]
    if i_to:
        t = t[t["_added"] <= i_to.isoformat()]
    for col, sel in (("Buyer", buyers), ("Method", meths), ("Category", cats), ("Review status", stats)):
        if sel:
            t = t[t[col].isin(sel)]
    for tag in inds:
        t = t[t["Indicators"].apply(lambda xs, tag=tag: tag in xs)]
    if only:
        t = t[t["_flag"]]

    st.caption(f"{len(t)} contract(s). Select a row to open it.")
    shown = t[[c for c in t.columns if not c.startswith("_")]]
    st.session_state["ws_ids"] = t["_key"].tolist()
    st.dataframe(styled(shown), hide_index=True, width="stretch", key="ws_table", on_select=_open_selected,
                 selection_mode="single-row",
                 column_config={"Value": st.column_config.NumberColumn(format="localized", width="small"),
                                "Currency": st.column_config.TextColumn(width="small"),
                                "Tender closed": st.column_config.TextColumn(**theme.DATE_COLUMN),
                                "Indicators": theme.indicator_column(tag for tag, _ in FLAGS.values()),
                                "Buyer": st.column_config.TextColumn(width="medium"),
                                "Supplier": st.column_config.TextColumn(width="medium"),
                                PCT: st.column_config.TextColumn(help="Share of reference contracts that looked "
                                                                 "less unusual. " + content.PERCENTILE_NOTE)})
    if len(t):
        a, b = st.columns([3, 1], vertical_alignment="bottom")
        pick = a.selectbox("Or choose a contract", t["_key"].tolist(), key="ws_pick",
                           format_func=lambda k: f"{reference(ctx.cases[k])} | {ctx.cases[k]['payload']['buyer_name'][:40]}")
        b.button("Open", on_click=go, args=("case",), kwargs={"case_key": pick}, key="ws_open")
    with st.expander("How to read the queue", icon=":material/help:"):
        st.markdown(content.QUEUE_GUIDE)

    cases, reviews = export_frames(ctx)
    a, b, c = st.columns(3)
    a.download_button("Export cases (CSV)", cases.to_csv(index=False), f"procurelens_cases_{date.today()}.csv",
                      icon=":material/download:", key="ws_export_cases")
    b.download_button("Export reviews (CSV)", reviews.to_csv(index=False),
                      f"procurelens_reviews_{date.today()}.csv", icon=":material/download:", key="ws_export_reviews")
    c.download_button("Export all records (JSON lines)", ctx.store.raw(), f"procurelens_events_{date.today()}.jsonl",
                      icon=":material/download:", key="ws_export_events")


def _open_selected():
    rows = st.session_state["ws_table"].selection.rows
    ids = st.session_state.get("ws_ids", [])
    if rows and rows[0] < len(ids):
        go("case", case_key=ids[rows[0]])


# ---------- case ----------

def case_page(ctx):
    key = st.session_state.get("case_key")
    c = ctx.cases.get(key)
    st.button("Back to the review queue", icon=":material/arrow_back:", on_click=go, args=("workspace",),
              key="case_back")
    if c is None:
        st.info("Choose a contract from the review queue.")
        return
    p, s = c["payload"], c["scores"]
    who = f" by {c['imported_by']} (self-declared)" if c.get("imported_by") else ""
    theme.area_header(W, reference(c), f"Added on {theme.when(c['at'])}{who}.")
    theme.badges(s.get("flag_eif"), c["status"])
    flash = st.session_state.pop("flash", None)
    if flash:
        st.success(flash)

    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.subheader("Review priority")
            pct = f"{s.get('pct_eif', 0):.0%}"
            if s.get("flag_eif"):
                st.markdown(f"**Prioritised for review.** More unusual than {pct} of reference contracts.")
            else:
                st.markdown(f"**Not prioritised.** More unusual than {pct} of reference contracts.")
            st.caption(content.PERCENTILE_NOTE + " Prioritisation is a reason to look, not a finding.")
        st.subheader("Screening checks")
        st.caption("Simple rules on the record, separate from the model.")
        fired = checks(indicator_record(c))
        if fired:
            st.markdown("\n".join(f"- **{tag}.** {action}" for tag, action in fired))
        else:
            st.markdown("No screening rule fired. Review the record as usual.")
        st.markdown("**What the record shows**")
        st.markdown("\n".join(f"- {x}" for x in sentences(indicator_record(c), plain=True)) or "Nothing further to note.")
    with right:
        st.subheader("Contract record")
        cur = p.get("value_currency")
        rec = {"Contract reference": c.get("contract_ref") or "(none)", "OCID": text_value(p.get("ocid")),
               "Buyer": f"{p.get('buyer_name')} (id {p.get('buyer_id')})",
               "Supplier": text_value(p.get("supplier_name")),
               "Category": p.get("tender_mainProcurementCategory") or NOT_REPORTED,
               "Method": p.get("tender_procurementMethod"),
               "Value": f"{p.get('value_amount'):,.2f} {cur if cur else '(currency ' + text_value(cur) + ')'}",
               "Tender closed": str(p.get("tender_tenderPeriod_endDate"))[:10],
               "Signed": str(p.get("dateSigned"))[:10] if p.get("dateSigned") else NOT_REPORTED,
               "Contract status": p.get("status") or NOT_REPORTED}
        st.dataframe(pd.DataFrame({"Field": list(rec), "Value": [str(v) for v in rec.values()]}),
                     hide_index=True, width="stretch")
        ov = ws.overlap(p, c["fingerprint"], ctx.index)
        if ov["kind"] in ("exact", "related"):
            with st.container(border=True):
                st.subheader("In historical data")
                _overlap_panel(ctx, c, ov)

    _review_panel(ctx, c)
    _technical(ctx, c, key)
    st.session_state.setdefault("seen", {})[key] = c["latest_review"]  # what this reviewer has now seen


def _match_rows(ctx, c, ov):
    """Frozen against live for every matching earlier record; True only if every score was compared and equal."""
    C = ctx.T["contracts"].set_index("row_id")
    live, tab, all_same = c["scores"], [], True
    for rid, r in C.loc[ov["rows"]].iterrows():
        line = {"Row id": int(rid), "OCID": r.get("ocid")}
        for m, name in (("eif", "EIF"), ("if", "IF")):
            f, lv = float(r[f"score_{m}"]), float(live.get(f"score_{m}", float("nan")))
            ok = abs(f - lv) <= 1e-9 and bool(r[f"flag_{m}"]) == bool(live.get(f"flag_{m}"))
            all_same &= ok
            line.update({f"{name} earlier": round(f, 6), f"{name} today": round(lv, 6),
                         f"{name}": "match" if ok else "differ"})
        tab.append(line)
    return tab, all_same


def _overlap_panel(ctx, c, ov):
    C = ctx.T["contracts"].set_index("row_id")
    if ov["kind"] == "related":
        st.markdown(f"{len(ov['rows'])} contract(s) with the same OCID appear in the historical data with different "
                    "details, so their scores are not shown. One OCID can cover several awards.")
        return
    _, all_same = _match_rows(ctx, c, ov)
    st.markdown(f"A contract with identical details appears in the historical data ({len(ov['rows'])} "
                "record(s)). Identical details do not prove it is the same award.")
    if all_same:
        st.success("Its recorded score was compared with today's score and matches.")
    else:
        st.error("Its recorded score differs from today's score. Please report this.")
    if not ctx.research:  # the historical pages exist only in research mode
        return
    a, b = st.columns([2, 1], vertical_alignment="bottom")
    pick = a.selectbox("Earlier record", [int(x) for x in ov["rows"]], key="case_hist_pick",
                       format_func=lambda i: f"row {i} | {C.loc[i, 'ocid']}")
    b.button("Open", icon=":material/history_edu:", on_click=go, args=("hist_case",),
             kwargs={"hist_row": int(pick)}, key="case_to_hist")


def _technical(ctx, c, key):
    """Model scores, thresholds, provenance and the audit record, collapsed by default."""
    s = c["scores"]
    meta = c.get("meta") or {}
    thr, prov = meta.get("thresholds") or {}, meta.get("provenance") or {}
    with st.expander("Technical details and audit record", icon=":material/description:"):
        st.markdown(
            f"- Deployed model (Extended Isolation Forest): score {s.get('score_eif', 0):.4f}, review threshold "
            f"{thr.get('eif', float('nan')):.4f}, more unusual than {s.get('pct_eif', 0):.0%} of training awards, "
            f"{theme.priority_label(s.get('flag_eif')).lower()}.\n"
            f"- Comparison model (Isolation Forest): score {s.get('score_if', 0):.4f}, threshold "
            f"{thr.get('if', float('nan')):.4f}, more unusual than {s.get('pct_if', 0):.0%}, "
            f"{theme.priority_label(s.get('flag_if')).lower()}.")
        if prov.get("artifact_sha256"):
            st.caption(f":material/verified: Model artefact {prov['artifact_sha256'][:12]}, verified against the "
                       f"frozen artefact; freeze commit {str(prov.get('freeze_commit'))[:7]}.")
        else:
            st.caption("Model provenance was not recorded for this case.")
        ov = ws.overlap(c["payload"], c["fingerprint"], ctx.index)
        if ov["kind"] == "exact":
            tab, _ = _match_rows(ctx, c, ov)
            st.dataframe(pd.DataFrame(tab), hide_index=True, width="stretch")
        elif ov["kind"] == "unavailable":
            st.caption("The research bundle is not loaded, so earlier records were not checked.")
        elif ov["kind"] == "none":
            st.caption("No contract in the 2024 to 2026 historical evaluation data has these details or this OCID.")
        st.json({"case_key": c["case_key"], "scoring_fingerprint": c["fingerprint"], "scores": s,
                 "service": meta, "source": c.get("source")}, expanded=False)
        events = [e for e in ctx.store.events() if e.get("case_key") == key]
        st.download_button("Download audit record (JSON)", json.dumps(events, indent=2), f"case_{key[:12]}.json",
                           key="case_audit")


def _review_panel(ctx, c):
    key = c["case_key"]
    st.subheader("Review")
    gen = st.session_state.setdefault("note_gen", 0)
    k = key[:12]
    with st.form(f"review_{k}"):
        a, b = st.columns(2)
        status = a.selectbox("Status", ws.STATUSES, index=ws.STATUSES.index(c["status"]),
                             format_func=theme.status_label, key=f"review_status_{k}")
        reviewer = b.text_input("Reviewer name", value=st.session_state.get("reviewer_name", ""), key="reviewer",
                                help="Self-declared. Recorded with the review.")
        note = st.text_area("Note", key=f"review_note_{k}_{gen}", max_chars=2000)
        sent = st.form_submit_button("Record review", type="primary", key=f"add_review_{k}")
    if sent:
        seen = st.session_state.get("seen", {}).get(key, c["latest_review"])
        try:
            ev = ws.review_event(key, status, reviewer, note, seen)
        except ValueError as e:
            st.error(str(e).capitalize() + ".")
        else:
            try:
                _append_review(ctx.store, ev, key, seen)
                st.session_state["reviewer_name"] = reviewer.strip()
                st.session_state["note_gen"] = gen + 1
                st.session_state["flash"] = f"Review recorded: {theme.status_label(status)}."
                st.rerun()
            except ws.Conflict as e:
                lt = e.latest or {}
                st.error(f"Not saved: this case changed since you opened it. Latest review by "
                         f"{lt.get('reviewer', 'someone')} at {theme.when(lt.get('at', '?'))}: "
                         f"{theme.status_label(lt.get('status', ''))}. Read it below, then submit again.")
            except OSError:
                st.error("Not saved: the workspace store could not be written. Try again.")
    hist = pd.DataFrame([{"At": theme.when(r["at"]), "Status": theme.status_label(r["status"]),
                          "Reviewer (self-declared)": r["reviewer"],
                          "Note": r["note"]} for r in reversed(c["reviews"])])
    if len(hist):
        st.dataframe(hist, hide_index=True, width="stretch")
    else:
        st.caption("No reviews yet.")


def _append_review(store, ev, key, seen):
    """One retry with the same event id, so a lost storage reply cannot duplicate the review."""
    check = ws.review_check(key, seen)
    try:
        return store.append(ev, check)
    except OSError:
        return store.append(ev, check)


# ---------- import ----------

def _status_line(api_ready):
    if not api_ready:
        st.warning("The scoring service is not configured here, so contracts cannot be scored. "
                   "Set TRIAGE_API_URL and TRIAGE_API_KEY on the server.", icon=":material/cloud_off:")


def _importer():
    """Self-declared name recorded with each case this user adds."""
    name = st.text_input("Your name (recorded with each contract you add)",
                         value=st.session_state.get("reviewer_name", ""), key="importer", max_chars=80).strip()
    if name:
        st.session_state["reviewer_name"] = name
    return name


def _store_case(ctx, source, who):
    return lambda it: ctx.store.append(ws.case_event(it, source, who), ws.case_check(it.key))


def import_page(ctx):
    theme.area_header(W, "Import contracts", "Upload a CSV file. Each contract is scored and added to the queue.")
    storage_note(ctx)
    _status_line(ctx.api_ready)
    a, b, _ = st.columns([1, 1, 2], vertical_alignment="center")
    a.download_button("Download template", ws.template_csv(), "procurelens_template.csv",
                      icon=":material/download:", key="imp_template", width="stretch")
    b.download_button("Download example file", ws.example_csv(content.EXAMPLE_ROWS), "procurelens_example.csv",
                      icon=":material/download:", key="imp_example", width="stretch", help=content.EXAMPLE_NOTE)
    with st.expander("Import guidance", icon=":material/rule:"):
        st.dataframe(pd.DataFrame(content.FIELD_GUIDE, columns=["Column", "Required", "Meaning"]),
                     hide_index=True, width="stretch")
        st.markdown(content.IMPORT_RULES)

    up = st.file_uploader("CSV file", type=["csv"], key="imp_file")
    if up is None:
        st.session_state.pop("imp_plan", None)
        return
    data = up.getvalue()
    digest = hashlib.sha256(data).hexdigest()
    plan = st.session_state.get("imp_plan")
    if not plan or plan["digest"] != digest:
        try:
            parsed = ws.read_csv(data)
        except ws.FileProblem as e:
            st.error(f"File refused: {e}.")
            return
        plan = {"digest": digest, "name": up.name, "batch": digest[:12], **ws.plan_import(parsed, ctx.cases),
                "rows": len(parsed), "result": None}
        st.session_state["imp_plan"] = plan
    who = _importer()
    show_plan(ctx, plan, who)


def show_plan(ctx, plan, who):
    items = plan["items"]
    pending = [it for it in items if it.state == "pending"]
    ov = [ws.overlap(it.payload, it.fp, ctx.index)["kind"] for it in pending]
    m = st.columns(4)
    m[0].metric("Rows read", plan["rows"])
    m[1].metric("Ready to score", len(pending))
    m[2].metric("Invalid rows", len({e["row"] for e in plan["invalid"]}))
    m[3].metric("Skipped duplicates", len(plan["skipped"]))
    if ov and ctx.index is not None:
        if ov.count("exact") or ov.count("related"):
            st.caption(f"{ov.count('exact') + ov.count('related')} of these match or share an OCID with a contract "
                       "in the historical data. This is noted on their pages.")
    if plan["invalid"]:
        with st.expander(f"Invalid rows ({len({e['row'] for e in plan['invalid']})}): not imported", expanded=True):
            st.dataframe(pd.DataFrame(plan["invalid"]).rename(columns=str.capitalize), hide_index=True,
                         width="stretch")
    reimp = [w for w in plan["warnings"] if w.get("kind") == "re-import"]
    other = [w for w in plan["warnings"] if w.get("kind") != "re-import"]
    if other:
        with st.expander(f"Possible duplicates ({len(other)})", expanded=True, icon=":material/warning:"):
            st.dataframe(pd.DataFrame(other)[["row", "message"]].rename(columns=str.capitalize), hide_index=True,
                         width="stretch")
    if reimp:
        with st.expander(f"Skipped as re-imports without a contract_ref ({len(reimp)})", icon=":material/info:"):
            st.caption("Each matches a contract already in the queue. If any is a different award under the same OCID, "
                       "add a contract_ref to that row and import it again.")
            st.dataframe(pd.DataFrame(reimp)[["row", "message"]].rename(columns=str.capitalize), hide_index=True,
                         width="stretch")
    if plan["skipped"]:
        with st.expander(f"Skipped rows ({len(plan['skipped'])})"):
            st.dataframe(pd.DataFrame(plan["skipped"]).rename(columns=str.capitalize), hide_index=True,
                         width="stretch")

    if pending:
        label = "Score and add" if not any(it.result or it.state != "pending" for it in items) \
            else "Resume: score and add the remaining"
        if not who:
            st.caption("Enter your name to start the import.")
        if st.button(f"{label} {len(pending)} contract(s)", type="primary", disabled=not (ctx.api_ready and who),
                     icon=":material/play_arrow:", key="imp_run"):
            bar = st.progress(0.0, text="Scoring")
            source = f"import {plan['batch']} ({plan['name'][:60]})"
            plan["result"] = ws.run_import(
                items, api_client.call, _store_case(ctx, source, who), content.EXPECTED,
                progress=lambda d, n: bar.progress(d / max(n, 1), text=f"Scored {d} of {n}"))
            bar.empty()
            st.rerun()
    res = plan.get("result")
    if res:
        if res["added"]:
            st.success(f"{res['added']} contract(s) from this file added to the review queue.")
        if res["duplicate"]:
            st.info(f"{res['duplicate']} contract(s) were added by another import at the same time. They are in "
                    "the queue once and are not counted above.")
        if res["stopped"]:
            st.error(f"Import stopped: {res['stopped']}. {res['pending']} contract(s) not yet added. "
                     "Use the resume button to try again.")
        failed = [{"Row": it.row, "Field": f, "Message": m} for it in items if it.state == "failed"
                  for f, m in it.errors]
        if failed:
            with st.expander(f"Not accepted by the scoring service ({res['failed']})", expanded=True):
                st.dataframe(pd.DataFrame(failed), hide_index=True, width="stretch")
        st.button("Open the review queue", on_click=go, args=("workspace",), key="imp_to_ws",
                  icon=":material/assignment:")
    elif not pending:
        st.info("Every valid contract in this file is already in the review queue.")


# ---------- score one contract ----------

FORM = [("contract_ref", "Contract reference (optional)"), ("ocid", "OCID (optional)"),
        ("buyer_id", "Buyer ID"), ("buyer_name", "Buyer name"),
        ("supplier_name", "Supplier name (empty if not reported; [empty] for empty text)"), ("value_amount", "Award value"),
        ("value_currency", "Currency (optional)"), ("status", "Contract status (optional)"),
        ("tender_tenderPeriod_endDate", "Tender closing date"), ("dateSigned", "Signing date (optional)")]


def score_page(ctx):
    theme.area_header(W, "Score one contract", "Score one contract and add it to the queue.")
    storage_note(ctx)
    _status_line(ctx.api_ready)
    lab = dict(FORM)
    who = _importer()
    st.caption("Leave optional fields empty if not reported. Type `[empty]` if the record shows an empty value.")
    with st.form("score_form"):
        a, b = st.columns(2)
        guide = {f: m for f, _, m in content.FIELD_GUIDE}
        a.text_input(lab["contract_ref"], key="sf_contract_ref", help=guide["contract_ref"])
        b.text_input(lab["ocid"], key="sf_ocid", help=guide["ocid"])
        a, b = st.columns(2)
        a.text_input(lab["buyer_id"], key="sf_buyer_id", help=guide["buyer_id"])
        b.text_input(lab["buyer_name"], key="sf_buyer_name")
        st.text_input(lab["supplier_name"], key="sf_supplier_name")
        a, b, c = st.columns(3)
        a.text_input(lab["value_amount"], placeholder="1250000", key="sf_value_amount")
        b.text_input(lab["value_currency"], value="KES", key="sf_value_currency")
        c.text_input(lab["status"], key="sf_status")
        a, b = st.columns(2)
        a.selectbox("Procurement method", content.METHODS, key="sf_tender_procurementMethod")
        b.selectbox("Category", [NOT_REPORTED] + content.CATEGORIES, key="sf_tender_mainProcurementCategory")
        a, b = st.columns(2)
        a.text_input(lab["tender_tenderPeriod_endDate"], placeholder="2025-03-14", key="sf_tender_tenderPeriod_endDate")
        b.text_input(lab["dateSigned"], placeholder="2025-04-02", key="sf_dateSigned")
        sent = st.form_submit_button("Score this contract", type="primary", disabled=not ctx.api_ready,
                                     key="sf_submit")
    if sent and not who:
        st.session_state["sf_result"] = {"errors": ["your name: required, so the case records who added it"]}
    elif sent:
        raw = {f: st.session_state.get(f"sf_{f}", "") for f in ws.TEMPLATE}
        if raw["tender_mainProcurementCategory"] == NOT_REPORTED:
            raw["tender_mainProcurementCategory"] = ""
        _score_one(ctx, raw, who)
    _score_result(ctx)


def _score_one(ctx, raw, who):
    st.session_state.pop("sf_result", None)
    p, ref, errs = ws.validate(raw)
    if errs:
        st.session_state["sf_result"] = {"errors": [f"{f}: {m}" for f, m in errs]}
        return
    fp = ws.fingerprint(p)
    key = ws.case_key(fp, p, ref)
    others = [c for k, c in ctx.cases.items() if c["fingerprint"] == fp and k != key]
    warn = None
    if key in ctx.cases and not ref:
        warn = (f"This is identical to a contract already in the queue, with {'the same OCID' if p.get('ocid') else 'no OCID'} and no "
                "contract reference. If it is a different award, add a contract reference.")
    elif key not in ctx.cases and others:
        warn = ("A case with identical scoring inputs but a different OCID, currency or contract reference already "
                "exists. This contract is kept as a separate case; the scores will be identical.")
    if key in ctx.cases:
        st.session_state["sf_result"] = {"existing": key, "warn": warn}
        return
    held = st.session_state.get("sf_item")
    it = held if held is not None and held.key == key and held.state == "pending" else ws.Item(0, p, ref, fp, key)
    st.session_state["sf_item"] = it  # keeps the event id if this attempt has to be repeated
    with st.spinner("Scoring. If the service was idle it may need up to a minute to wake."):
        res = ws.run_import([it], api_client.call, _store_case(ctx, "single contract", who),
                            content.EXPECTED)
    if it.state in ("done", "duplicate"):
        st.session_state["sf_result"] = {"added": key, "warn": warn}
        st.session_state.pop("sf_item", None)
    elif it.state == "failed":
        st.session_state["sf_result"] = {"errors": [f"{f}: {m}" for f, m in it.errors]}
        st.session_state.pop("sf_item", None)
    else:
        st.session_state["sf_result"] = {"errors": [res["stopped"] or "not scored"]}


def _score_result(ctx):
    r = st.session_state.get("sf_result")
    if not r:
        return
    if "errors" in r:
        st.error("The contract was not added:\n\n" + "\n".join(f"- {e}" for e in r["errors"]))
        return
    if r.get("warn"):
        st.warning(r["warn"], icon=":material/warning:")
    key = r.get("added") or r.get("existing")
    ctx.cases = ctx.refresh()
    c = ctx.cases.get(key)
    if c is None:
        return
    with st.container(border=True):
        if r.get("existing"):
            st.info("This contract is already in the review queue. Nothing was sent or stored.")
        st.subheader(reference(c))
        theme.badges(c["scores"].get("flag_eif"), c["status"])
        st.markdown(f"More unusual than **{c['scores'].get('pct_eif', 0):.0%}** of reference contracts.")
        st.button("Open the contract", type="primary", on_click=go, args=("case",), kwargs={"case_key": key},
                  key="sf_open", icon=":material/open_in_new:")


# ---------- help & about ----------

def help_page(ctx):
    theme.area_header(W, "Help & About", "How to read ProcureLens.")
    st.markdown(content.HELP)
    st.caption(content.DISPLAY_SETTING)
    st.caption(f"Workspace storage: {ctx.store.description}.")
