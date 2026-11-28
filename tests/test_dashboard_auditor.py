"""Checks for the ProcureLens app: the two areas, workspace queue, cases, reviews, single scoring,
historical comparison with the live service, login gate. Run: python tests/test_dashboard_auditor.py

Synthetic bundle only. The scoring API is a small fake server on a local port. File upload cannot
be driven by Streamlit's test runner, so imports are made with the same functions the import page
calls, through the real HTTP client, and the app is then checked on the stored result.
"""
import sys, pathlib, tempfile, os, json, threading, warnings
from http.server import BaseHTTPRequestHandler, HTTPServer
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd
warnings.simplefilter("ignore")
from streamlit.testing.v1 import AppTest
from dashboard.bundle import contract_table, history_tables, write_bundle
from dashboard import workspace as ws, api_client, content
from dashboard.store import LocalStore

ok = lambda cond, msg: print(("PASS " if cond else "FAIL ") + msg) or cond
results = []
ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = str(ROOT / "dashboard" / "app.py")
KEY = "fake-key-0123456789"
rng = np.random.default_rng(3)


def frame(n, start):
    return pd.DataFrame({
        "ocid": [f"ocds-{start + i}" for i in range(n)], "buyer_id": rng.integers(0, 4, n),
        "buyer_name": [f"BUYER {b}" for b in rng.integers(0, 4, n)], "supplier_name": [f"SUP {i % 7}" for i in range(n)],
        "tender_title": [f"Supply of item {i}" for i in range(n)],
        "tender_mainProcurementCategory": rng.choice(["goods", "works", "services"], n),
        "tender_procurementMethod": rng.choice(["open", "direct"], n), "value_amount": rng.lognormal(12, 1, n).round(2),
        "value_currency": "KES", "tender_tenderPeriod_endDate": "2024-01-01 00:00:00+00:00",
        "dateSigned": "2024-02-01 00:00:00+00:00", "status": None, "days_to_signing": 31.0, "method_level": 0,
        "f1_direct_award": 0, "f3_decision_period": rng.random(n), "f4_supplier_concentration": rng.random(n),
        "f5_benford_deviation": rng.random(n), "benford_mad": rng.random(n), "n_prior_awards": 3,
        "is_signed_pre_closure": 0, "zero_value_award": 0, "above_p99": 0, "below_p1": 0, "is_terminated": 0,
        "supplier_missing": 0, "signing_date_missing": 0, "R": rng.random(n)})


Ftr, Fva = frame(40, 0), frame(30, 100)
SCORING = ["buyer_id", "buyer_name", "supplier_name", "value_amount", "tender_mainProcurementCategory",
           "tender_procurementMethod", "status", "tender_tenderPeriod_endDate", "dateSigned"]
Fva.loc[3, SCORING] = Fva.loc[2, SCORING]  # two frozen rows with identical inputs, different OCIDs
Fva.loc[10, ["f1_direct_award", "above_p99", "is_terminated"]] = 1  # one historical row with three flags
s_va, s_tr = {"if": rng.random(30), "eif": rng.random(30)}, {"if": rng.random(40), "eif": rng.random(40)}
s_va["eif"][[2, 5]] = [0.99, 0.98]
s_va["eif"][3], s_va["if"][3] = s_va["eif"][2], s_va["if"][2]
thr = {m: float(np.quantile(s, 0.95)) for m, s in s_tr.items()}
thr["eif"] = 0.95
C = contract_table(Fva, Fva["supplier_name"], s_va, s_tr, thr)
buyers, cats = history_tables(Ftr)
FROZEN = {}  # fingerprint -> frozen row, so the fake service reproduces frozen scores exactly
FROZEN_THR = dict(content.EXPECTED_THRESHOLDS)  # what the service reports; flags here use the synthetic thr


class Fake(BaseHTTPRequestHandler):
    calls, mode = [], {"status": 200}

    def log_message(self, *a):
        pass

    def _send(self, code, body):
        b = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.headers.get("X-API-Key") != KEY:
            return self._send(401, {"detail": "missing or invalid API key"})
        self._send(200, {"status": "ok"} if self.path == "/health" else
                   {"deployed_model": "eif", "comparison_model": "if", "thresholds": FROZEN_THR, "git_commit": "42d73ef",
                    "freeze_commit": "737d16d", "artifact_sha256": content.EXPECTED_ARTIFACT_SHA256})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.headers.get("X-API-Key") != KEY:
            return self._send(401, {"detail": "missing or invalid API key"})
        Fake.calls.append(body)
        if Fake.mode["status"] == 422:
            return self._send(422, {"detail": "invalid request",
                                    "errors": [{"field": "contracts.0.tender_procurementMethod", "message": "unknown method"}]})
        out = []
        for c in body["contracts"]:
            r = FROZEN.get(ws.fingerprint(c))
            if r is not None:
                se, si = float(r["score_eif"]), float(r["score_if"])
            else:
                se, si = (0.99, 0.7) if c.get("supplier_name") == "Flag Me" else (0.10, 0.2)
            out.append({"ocid": c.get("ocid"), "score_eif": se, "pct_eif": 0.97 if se > thr["eif"] else 0.4,
                        "flag_eif": se > thr["eif"], "score_if": si, "pct_if": 0.5, "flag_if": si > thr["if"],
                        "R": 0.2, "f1_direct_award": 1, "f3_decision_period": 0.4, "f4_supplier_concentration": None,
                        "f5_benford_deviation": 0.3, "days_to_signing": 31.0, "method_level": 2.0,
                        "is_signed_pre_closure": 0, "zero_value_award": 0,
                        "above_p99": int(c.get("supplier_name") == "Flag Me"), "below_p1": 0,
                        "is_terminated": int(c.get("supplier_name") == "Flag Me")})
        thr_reply = {**FROZEN_THR, "eif": 0.1} if Fake.mode.get("bad_meta") else FROZEN_THR
        self._send(200, {"deployed_model": "eif", "comparison_model": "if", "thresholds": thr_reply,
                         "note": "historical reference", "latency_ms": 12.0, "results": out})


server = HTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=server.serve_forever, daemon=True).start()
FAKE_URL = f"http://127.0.0.1:{server.server_port}"


def texts(at):
    parts = [x.value for kind in ("markdown", "caption", "header", "subheader", "title", "info", "success",
                                  "warning", "error") for x in getattr(at, kind)]
    return " ".join(str(p) for p in parts)


def metrics(at):
    """Metric labels without their colour and icon markup."""
    import re
    return {re.sub(r":[a-z]+-background\[|:material/[a-z_]+: |\]", "", m.label): m.value for m in at.metric}


def frozen_csv_row(i, **kw):
    r = C.iloc[i]
    d = {"contract_ref": "", "ocid": r["ocid"], "buyer_id": str(int(r["buyer_id"])), "buyer_name": r["buyer_name"],
         "supplier_name": r["supplier_name"], "value_amount": repr(float(r["value_amount"])), "value_currency": "KES",
         "tender_mainProcurementCategory": r["tender_mainProcurementCategory"],
         "tender_procurementMethod": r["tender_procurementMethod"], "status": "",
         "tender_tenderPeriod_endDate": "2024-01-01", "dateSigned": "2024-02-01"}
    d.update(kw)
    return d


def csv_bytes(rows):
    out = [",".join(ws.TEMPLATE)]
    for r in rows:
        out.append(",".join('"' + str(r.get(h, "")).replace('"', '""') + '"' for h in ws.TEMPLATE))
    return ("\n".join(out) + "\n").encode()


with tempfile.TemporaryDirectory() as tmp:
    out = pathlib.Path(tmp) / "bundle"
    manifest = {"bundle": "test", "mode": "deployment", "banner": "Final held-out evaluation banner text.",
                "deployment_status": "deployed model: EIF", "git_commit": "abc1234",
                "contracts": "test period (30 contracts)", "history_reference": "training rows",
                "queue_models": ["eif", "if"],
                "models": {m: {"threshold": thr[m], "threshold_rule": "95th percentile of training scores",
                               "n_flagged": int(C[f"flag_{m}"].sum())} for m in ("if", "eif")},
                "explanations": {m: {"passed": False, "reason": "not in this test", "method": "x"} for m in ("if", "eif")},
                "inputs": []}
    write_bundle(out, {"contracts.csv.gz": C, "explanations.csv.gz": pd.DataFrame(columns=["row_id", "model"]),
                       "buyers.csv.gz": buyers, "categories.csv.gz": cats}, manifest)
    Cr = pd.read_csv(out / "contracts.csv.gz")  # as the app reads it
    for r in Cr.to_dict("records"):
        FROZEN[ws.fingerprint(r)] = r
    before = {p.name: p.stat().st_mtime_ns for p in out.iterdir()}
    wsdir = pathlib.Path(tmp) / "workspace"
    os.environ.update(TRIAGE_BUNDLE=str(out), TRIAGE_WORKSPACE_DIR=str(wsdir))
    for k in ("TRIAGE_API_URL", "TRIAGE_API_KEY", "TRIAGE_DASHBOARD_PASSPHRASE", "TRIAGE_HOSTED"):
        os.environ.pop(k, None)

    # 1 the workspace starts empty, even with 30 historical contracts loaded
    at = AppTest.from_file(APP, default_timeout=60).run()
    m = metrics(at)
    results.append(ok(not at.exception and set(m.values()) == {"0"} and len(m) == 4 and not at.dataframe,
                      "empty workspace: four zero counts, no table, no historical records"))
    side = " ".join(s.value for s in at.sidebar.subheader)
    labels = {b.key: b.label for b in at.sidebar.button}
    results.append(ok("Review" in side and "Research and evaluation" not in side
                      and list(labels) == ["nav_workspace", "nav_import", "nav_score", "nav_help"]
                      and labels["nav_help"] == "Help & About" and "Review queue" in texts(at),
                      "auditor mode by default: four pages, no research navigation"))
    for pg in ("hist", "hist_case", "compare", "about"):  # every research route falls back to the queue
        at.session_state["page"] = pg
        at.session_state["hist_row"] = 0
        at.run()
        results.append(ok(not at.exception and at.session_state["page"] == "workspace" and "Review queue" in texts(at)
                          and not any("Research and evaluation" in i.value for i in at.info),
                          f"auditor mode: the {pg} route is guarded"))
    at.button(key="nav_help").click().run()
    t = texts(at)
    results.append(ok("2018 to 2023" in t and "August 2026" in t and "never update it" in t
                      and "not a probability of wrongdoing" in t and "not access control or data isolation" in t
                      and "Storage" in t and "EIF" not in t and "SHAP" not in t,
                      "Help & About: reference period, history cutoff, interpretation, storage; no model jargon"))
    os.environ["TRIAGE_MODE"] = "nonsense"
    bad = AppTest.from_file(APP, default_timeout=60).run()
    results.append(ok(any("TRIAGE_MODE" in e.value for e in bad.error) and not bad.metric, "invalid mode refused"))
    os.environ["TRIAGE_MODE"] = "research"
    at.run()
    side = " ".join(s.value for s in at.sidebar.subheader)
    labels = {b.key: b.label for b in at.sidebar.button}
    results.append(ok("Research and evaluation" in side and len(labels) == 7
                      and labels.get("nav_about") == "Methodology and limitations"
                      and "Research demonstration mode" in " ".join(c.value for c in at.sidebar.caption),
                      "research mode: seven pages and a visible mode label"))
    os.environ.pop("TRIAGE_MODE")
    at.button(key="nav_workspace").click().run()
    results.append(ok("ProcureLens" in [t.value for t in at.sidebar.title], "application name in the sidebar"))
    at.button(key="nav_score").click().run()
    results.append(ok(any("not configured" in w.value for w in at.warning), "no service configured: scoring page says so"))

    # 2 import through the real client into the store the app reads
    os.environ.update(TRIAGE_API_URL=FAKE_URL, TRIAGE_API_KEY=KEY)
    store = LocalStore(wsdir / "events.jsonl")
    rows_ = [frozen_csv_row(2),                                     # identical to a frozen record
             frozen_csv_row(5, value_amount="123.0"),               # same OCID, different inputs
             frozen_csv_row(5, value_amount="123.0", ocid="ocds-x"),  # identical inputs, other OCID, no ref
             frozen_csv_row(7, supplier_name="Flag Me", ocid="n-1", contract_ref="R-1"),
             frozen_csv_row(8, ocid="n-2", supplier_name="=HYPERLINK(\"x\")")]
    plan = ws.plan_import(ws.read_csv(csv_bytes(rows_)), ws.fold(store.events()))
    r = ws.run_import(plan["items"], api_client.call,
                      lambda it: store.append(ws.case_event(it, "import test", "Importer A"), ws.case_check(it.key)),
                      content.EXPECTED, sleep=lambda s: None)
    results.append(ok(r["added"] == 5 and [w["row"] for w in plan["warnings"]] == [3]
                      and "kept as a separate case" in plan["warnings"][0]["message"],
                      "import: identical inputs with another OCID kept as a separate case, with a warning"))
    evs = [e for e in store.events() if e["type"] == "case"]
    results.append(ok(all(e["imported_by"] == "Importer A" and e["meta"]["provenance"]["artifact_sha256"]
                          == content.EXPECTED_ARTIFACT_SHA256 for e in evs), "importer and verified artefact hash stored"))

    at = AppTest.from_file(APP, default_timeout=60).run()
    m = metrics(at)
    results.append(ok(m["Awaiting review"] == "5" and m["Prioritised"] == "2" and m["Completed"] == "0",
                      "counts come from the stored cases"))
    results.append(ok("runs to August 2026" in texts(at) and "do not update it" in texts(at)
                      and "2018" not in texts(at) and any(b.key == "top_import" for b in at.button),
                      "queue: history cutoff shown, no training-period jargon; import action above the queue"))
    table = at.dataframe[0].value
    results.append(ok(len(table) == 5 and list(table["Priority"][:2]) == ["Prioritised"] * 2
                      and set(table["Added by"]) == {"Importer A"} and set(table["Currency"]) == {"KES"}
                      and "More unusual than" in table and not table.columns.str.startswith("_").any()
                      and "EIF" not in " ".join(table.columns),
                      "queue: prioritised cases first, labelled in words"))
    results.append(ok(all(not isinstance(x, str) for x in table["Indicators"]) and "Direct award" in list(table["Indicators"].iloc[0]),
                      "indicators kept as separate chips, not one truncated string"))
    multi = list(table.loc[table["Supplier"] == "Flag Me", "Indicators"].iloc[0])
    results.append(ok(multi == ["Direct award", "Very high value", "Terminated"],
                      "workspace row with three active flags shows all three chips"))
    hist = dict(zip(table["Reference"], table["In historical data"]))
    results.append(ok(hist[C.iloc[2]["ocid"]] == "Identical record"
                      and hist[C.iloc[5]["ocid"]] == "Same OCID" and hist["n-2"] == "",
                      "earlier evaluation noted only where relevant"))

    # 3 case page: exact match shows frozen against live; related shows no frozen score
    cases = ws.fold(store.events())
    key_exact = next(k for k, c in cases.items() if c["payload"]["ocid"] == C.iloc[2]["ocid"])
    key_rel = next(k for k, c in cases.items() if c["payload"]["ocid"] == C.iloc[5]["ocid"])
    at.session_state["case_key"] = key_exact
    at.session_state["page"] = "case"
    at.run()
    t = texts(at)
    hist_rows = next((d.value for d in at.dataframe if "Row id" in d.value), pd.DataFrame())
    results.append(ok(not at.exception and "identical details" in t and "compared with today's score and matches" in t
                      and "same award" in t, "exact match: recorded and today's scores compared, with the caveat"))
    results.append(ok("of reference contracts" in t and "2018" not in " ".join(m.value for m in at.markdown)
                      and not any(b.key == "case_to_hist" for b in at.button),
                      "auditor mode: plain percentile wording; no link into the research pages"))
    results.append(ok("Review priority" in t and "not a probability of wrongdoing" in t
                      and any(e.label == "Technical details and audit record" for e in at.expander),
                      "plain priority panel; technical details kept in a collapsed section"))
    os.environ["TRIAGE_MODE"] = "research"
    at.run()
    results.append(ok(sorted(hist_rows.get("Row id", [])) == [2, 3] and {"EIF", "IF"} <= set(hist_rows.columns)
                      and at.selectbox(key="case_hist_pick").options == ["row 2 | ocds-102", "row 3 | ocds-103"]
                      and any(b.key == "case_to_hist" for b in at.button),
                      "every matching historical row listed; openable in research mode; EIF and IF both compared"))
    os.environ.pop("TRIAGE_MODE")
    at.run()
    results.append(ok("verified against the frozen artefact" in t, "case shows the verified model artefact"))
    results.append(ok("separate from the model" in t and not at.get("bar_chart") and KEY not in t,
                      "screening checks kept apart from the model; no live SHAP; API key never shown"))
    at.session_state["case_key"] = key_rel
    at.run()
    t = texts(at)
    results.append(ok("same OCID" in t and "scores are not shown" in t and "and matches" not in t,
                      "same OCID, different inputs: noted, no earlier score"))
    key_none = next(k for k, c in cases.items() if c["payload"]["ocid"] == "n-1")
    at.session_state["case_key"] = key_none
    at.run()
    t = texts(at)
    results.append(ok("In historical data" not in [h.value for h in at.subheader]
                      and "Confirm the justification for direct procurement." in t
                      and "Check why the contract ended." in t,
                      "no earlier record: no panel; each fired check has its suggested action"))
    at.session_state["case_key"] = key_rel
    at.run()

    # 4 review form, conflict detection, completed cases hidden from the pending view
    k = key_rel[:12]
    at.text_input(key="reviewer").input("Auditor A")
    at.selectbox(key=f"review_status_{k}").set_value("under review")
    at.button(key=f"add_review_{k}").click().run()
    c = ws.fold(store.events())[key_rel]
    results.append(ok(not at.exception and c["status"] == "under review" and c["reviews"][0]["reviewer"] == "Auditor A"
                      and any("Review recorded" in s.value for s in at.success), "review recorded once from the form"))
    store.append(ws.review_event(key_rel, "escalated", "Auditor B", "other tab", c["latest_review"]))
    at.selectbox(key=f"review_status_{k}").set_value("cleared")
    at.button(key=f"add_review_{k}").click().run()
    c = ws.fold(store.events())[key_rel]
    results.append(ok(c["status"] == "escalated" and len(c["reviews"]) == 2
                      and any("changed since you opened it" in e.value and "Auditor B" in e.value for e in at.error),
                      "conflicting review refused and the newer review shown"))
    at.button(key=f"add_review_{k}").click().run()
    c = ws.fold(store.events())[key_rel]
    results.append(ok(c["status"] == "cleared" and len(c["reviews"]) == 3, "resubmitted after seeing the latest: accepted"))
    at.button(key="nav_workspace").click().run()
    m = metrics(at)
    results.append(ok(len(at.dataframe[0].value) == 4 and m["Completed"] == "1", "completed case hidden from the pending view"))
    at.radio(key="ws_view").set_value("Completed").run()
    results.append(ok(len(at.dataframe[0].value) == 1, "completed case still stored and shown on request"))
    at.radio(key="ws_view").set_value("All").run()
    at.checkbox(key="ws_prio").check().run()
    results.append(ok(len(at.dataframe[0].value) == 2, "prioritised-only filter"))
    at.checkbox(key="ws_prio").uncheck().run()
    at.multiselect(key="ws_status").set_value(["In progress"]).run()
    results.append(ok(len(at.dataframe[0].value) == 0, "status filter"))
    at.multiselect(key="ws_status").set_value([]).run()
    at.text_input(key="ws_search").input("flag me").run()
    results.append(ok(len(at.dataframe[0].value) == 1, "search by supplier"))
    at.text_input(key="ws_search").input("").run()
    import datetime as dt
    today_utc = dt.datetime.now(dt.timezone.utc).date()  # cases are stamped in UTC; local dates differ near midnight
    at.date_input(key="ws_added_from").set_value(today_utc + dt.timedelta(days=1)).run()
    n_future = len(at.dataframe[0].value)
    at.date_input(key="ws_added_from").set_value(today_utc).run()
    results.append(ok(n_future == 0 and len(at.dataframe[0].value) == 5, "filter by the date a case was added"))

    # 5 exports neutralise formulas
    from dashboard import views_workspace as vw
    class Ctx:
        pass
    cx = Ctx(); cx.cases = ws.fold(store.events())
    exp_cases, exp_rev = vw.export_frames(cx)
    results.append(ok(exp_cases["supplier_name"].astype(str).str.startswith("'=").sum() == 1 and len(exp_rev) == 3
                      and "reviewer_self_declared" in exp_rev and "imported_by_self_declared" in exp_cases
                      and set(exp_cases["model_artifact_sha256"]) == {content.EXPECTED_ARTIFACT_SHA256},
                      "exports: formulas neutralised; names marked self-declared; artefact hash included"))

    # 6 score a single contract; resubmitting the same contract stores nothing new
    at.button(key="nav_score").click().run()
    at.text_input(key="importer").input("").run()
    at.button(key="sf_submit").click().run()
    results.append(ok(any("your name" in e.value for e in at.error), "single scoring needs the user's name"))
    at.text_input(key="importer").input("Importer B").run()
    form = {"sf_buyer_id": "9", "sf_buyer_name": "County Z", "sf_supplier_name": "[empty]", "sf_value_amount": "5000",
            "sf_tender_tenderPeriod_endDate": "2025-05-01", "sf_ocid": "single-1"}
    for kk, v in form.items():
        at.text_input(key=kk).input(v)
    n_calls, n_events = len(Fake.calls), len(store.events())
    at.button(key="sf_submit").click().run()
    new = store.events()[-1]
    results.append(ok(not at.exception and len(store.events()) == n_events + 1 and len(Fake.calls) == n_calls + 1
                      and any(b.key == "sf_open" for b in at.button) and new["imported_by"] == "Importer B"
                      and Fake.calls[-1]["contracts"][0]["supplier_name"] == "" and new["payload"]["supplier_name"] == "",
                      "single contract scored; [empty] sent and stored as empty text; importer recorded"))
    at.button(key="sf_submit").click().run()
    results.append(ok(len(store.events()) == n_events + 1 and len(Fake.calls) == n_calls + 1
                      and "already in the review queue" in texts(at), "same contract again: not sent, not stored twice"))
    at.text_input(key="sf_buyer_id").input("EXAMPLE-01")
    at.button(key="sf_submit").click().run()
    results.append(ok(len(Fake.calls) == n_calls + 1 and any("buyer_id" in e.value and "digits only" in e.value
                                                             for e in at.error), "text buyer id: clear error, nothing sent"))
    at.text_input(key="sf_buyer_id").input("9")
    at.text_input(key="sf_value_amount").input("5,000")
    at.button(key="sf_submit").click().run()
    results.append(ok(len(Fake.calls) == n_calls + 1 and any("value_amount" in e.value for e in at.error),
                      "local validation error: shown, nothing sent"))
    at.text_input(key="sf_value_amount").input("5000")
    at.text_input(key="sf_supplier_name").input("")
    at.button(key="sf_submit").click().run()
    results.append(ok(len(store.events()) == n_events + 2 and Fake.calls[-1]["contracts"][0]["supplier_name"] is None,
                      "empty supplier field: sent as not reported, a different case from [empty]"))
    n_events += 1
    Fake.mode["status"] = 422
    at.text_input(key="sf_value_amount").input("6000")
    at.button(key="sf_submit").click().run()
    Fake.mode["status"] = 200
    results.append(ok(len(store.events()) == n_events + 1 and any("unknown method" in e.value for e in at.error),
                      "service validation error: message shown, nothing stored"))

    # 7 historical area (research mode): read-only, frozen against live
    os.environ["TRIAGE_MODE"] = "research"
    n_events = len(store.events())
    at.session_state["hist_row"] = 2
    at.session_state["page"] = "hist_case"
    at.run()
    results.append(ok(not at.exception and any("Research and evaluation" in i.value for i in at.info)
                      and not any(str(b.key).startswith("add_review") for b in at.button), "historical case is read-only"))
    shown = " ".join(d.value.astype(str).to_string() for d in at.dataframe)
    results.append(ok("nan" not in shown.lower().split() and "Not reported" in shown,
                      "historical record shows missing values as Not reported, never nan"))
    Fake.mode["bad_meta"] = True
    at.button(key="hc_compare").click().run()
    Fake.mode["bad_meta"] = False
    results.append(ok(any("Not compared" in e.value and "does not match" in e.value for e in at.error)
                      and "matches the frozen run" not in texts(at),
                      "historical comparison: scoring reply metadata checked, not only /model"))
    at.button(key="hc_compare").click().run()
    results.append(ok("matches the frozen run" in texts(at) and len(store.events()) == n_events
                      and "verified against the frozen artefact" in texts(at),
                      "historical record matches the live service with a verified artefact; nothing written"))
    at.button(key="nav_hist").click().run()
    hq = at.dataframe[0].value
    results.append(ok(all(not isinstance(x, str) for x in hq["Indicators"]) and "Tender closed" in hq,
                      "historical list: indicator chips and the closing date column"))
    at.selectbox(key="h_scope").set_value("All contracts").run()
    hq = at.dataframe[0].value
    multi = list(hq.loc[hq["OCID"] == C.iloc[10]["ocid"], "Indicators"].iloc[0])
    results.append(ok(multi == ["Direct award", "Very high value", "Terminated"],
                      "historical row with three active flags shows all three chips"))
    at.button(key="nav_compare").click().run()
    t = texts(at)
    results.append(ok(not at.exception and "practically tied" in t and "0.446" in " ".join(
        str(d.value.to_dict()) for d in at.dataframe), "model comparison states the held-out tie"))
    tables = " ".join(str(d.value.to_dict()) for d in at.dataframe)
    results.append(ok("Equal review budget" in t and "Operational flagging" in t and "1,295 (3.6%)" in tables
                      and "No threshold was recalibrated" in t, "equal-budget and operational comparisons kept apart"))
    at.button(key="nav_about").click().run()
    results.append(ok(not at.exception and "Scoring service is up" in texts(at) and KEY not in texts(at),
                      "about page: service status without the key"))
    t = texts(at)
    results.append(ok("JSON-lines" in t and "database rules" not in t and "Two kinds of history" in t
                      and "strictly" in t and "likely" in t and "never added to it" in t,
                      "about page: current storage, fitted references versus serving history, likely data errors"))
    at.button(key="nav_import").click().run()
    results.append(ok(any(b.key == "imp_example" for b in at.get("download_button")),
                      "example CSV offered beside the blank template"))
    after = {p.name: p.stat().st_mtime_ns for p in out.iterdir()}
    results.append(ok(before == after, "bundle files untouched"))

    os.environ.pop("TRIAGE_MODE")
    # 8 hosted mode fails closed; passphrase gate; temporary storage stated
    os.environ["TRIAGE_HOSTED"] = "1"
    for bad in (None, "short", " " * 20):
        if bad is None:
            os.environ.pop("TRIAGE_DASHBOARD_PASSPHRASE", None)
        else:
            os.environ["TRIAGE_DASHBOARD_PASSPHRASE"] = bad
        at = AppTest.from_file(APP, default_timeout=60).run()
        closed = (any("Access is closed" in e.value for e in at.error) and not at.metric and not at.dataframe
                  and not at.button and not at.sidebar.title)
        results.append(ok(closed, f"hosted with passphrase {'missing' if bad is None else repr(bad[:5])}: "
                                  "closed before any record loads"))
    os.environ["TRIAGE_DASHBOARD_PASSPHRASE"] = "correct horse battery"
    at = AppTest.from_file(APP, default_timeout=60).run()
    results.append(ok([t.value for t in at.title] == ["ProcureLens"] and not at.metric, "login page first, nothing else"))
    at.text_input(key="passphrase").input("wrong passphrase").run()
    at.button(key="login_button").click().run()
    results.append(ok(any("not correct" in e.value for e in at.error) and not at.metric, "wrong passphrase refused"))
    at.text_input(key="passphrase").input("correct horse battery")
    at.button(key="login_button").click().run()
    results.append(ok(len(at.metric) == 4 and "Temporary storage" in texts(at),
                      "right passphrase opens the workspace; temporary storage stated"))
    os.environ.pop("TRIAGE_HOSTED")
    os.environ.pop("TRIAGE_DASHBOARD_PASSPHRASE")
    at = AppTest.from_file(APP, default_timeout=60).run()
    results.append(ok(len(at.metric) == 4, "local development without a passphrase stays open"))

server.shutdown()
print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
