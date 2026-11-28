"""Checks for the ProcureLens workspace logic and store. Run: python tests/test_workspace.py

Synthetic data only. No project data, no network except a local fake server.
"""
import sys, pathlib, tempfile, json, threading, os, warnings
from http.server import BaseHTTPRequestHandler, HTTPServer
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
warnings.simplefilter("ignore")
from dashboard import workspace as ws, api_client, content
from dashboard.store import LocalStore

ok = lambda cond, msg: print(("PASS " if cond else "FAIL ") + msg) or cond
results = []


def row(**kw):
    base = {"contract_ref": "", "ocid": "ocds-1", "buyer_id": "7", "buyer_name": "County A", "supplier_name": "Acme Ltd",
            "value_amount": "1250000", "value_currency": "KES", "tender_mainProcurementCategory": "goods",
            "tender_procurementMethod": "open", "status": "active", "tender_tenderPeriod_endDate": "2025-03-14",
            "dateSigned": "2025-04-02"}
    base.update(kw)
    return base


def csv_bytes(rows, header=None):
    header = header or ws.TEMPLATE
    out = [",".join(header)]
    for r in rows:
        out.append(",".join('"' + str(r.get(h, "")).replace('"', '""') + '"' for h in header))
    return ("\n".join(out) + "\n").encode()


def fp_of(**kw):
    p, _, e = ws.validate(row(**kw))
    assert not e, e
    return ws.fingerprint(p)


# 1 field reconciliation with the API schema and the frozen vocabulary
try:
    from serving.schema import Contract, MAX_BATCH, MAX_BODY_BYTES
    results.append(ok(list(Contract.model_fields) == ws.API_FIELDS and len(ws.API_FIELDS) == 11
                      and len(ws.SCORING_FIELDS) == 9, "11 API fields as in serving/schema.py; 9 are fingerprinted"))
    results.append(ok(MAX_BATCH == ws.MAX_BATCH and MAX_BODY_BYTES == ws.API_MAX_BYTES == 64_000,
                      "batch size and 64,000-byte limit match the API"))
except ImportError:
    print("SKIP serving.schema not installed here (needs pydantic)")
from src.constants import METHOD_LEVEL
results.append(ok(set(content.METHODS) == set(METHOD_LEVEL), "form methods equal the frozen method vocabulary"))

# 2 canonical values follow the API: UTC dates, exact text, numbers by value
results.append(ok(fp_of(tender_tenderPeriod_endDate="2025-03-14") == fp_of(tender_tenderPeriod_endDate="2025-03-14T03:00:00+03:00")
                  == fp_of(tender_tenderPeriod_endDate="2025-03-14T00:00:00Z"), "same instant in any ISO form: same fingerprint"))
results.append(ok(fp_of(supplier_name="Acme Ltd") != fp_of(supplier_name="Acme Ltd "), "trailing space is kept and matters"))
results.append(ok(fp_of(supplier_name="") != fp_of(supplier_name=" "), "empty cell (not reported) differs from a space"))
results.append(ok(fp_of(value_amount="100") == fp_of(value_amount="100.0") != fp_of(value_amount="100.5"),
                  "values compared as numbers"))
results.append(ok(fp_of(buyer_id="007") == fp_of(buyer_id="7") and ws.validate(row(buyer_id="007"))[0]["buyer_id"] == "007",
                  "buyer id: sent exactly as typed; fingerprinted as the number the model reads (007 is 7)"))
pa = {"buyer_id": 7, "buyer_name": "B", "supplier_name": None, "value_amount": 5.0, "tender_mainProcurementCategory": None,
      "tender_procurementMethod": "open", "status": None, "tender_tenderPeriod_endDate": "2024-01-01 00:00:00+00:00",
      "dateSigned": float("nan")}
pb = {**pa, "buyer_id": "7", "tender_tenderPeriod_endDate": "2024-01-01T00:00:00+00:00", "dateSigned": None}
pc = {**pa, "buyer_id": 7.0}
results.append(ok(ws.fingerprint(pa) == ws.fingerprint(pb) == ws.fingerprint(pc),
                  "bundle forms (int or 7.0 id, spaced dates, NaN) match the API form"))
results.append(ok(fp_of(ocid="x") == fp_of(ocid="y") and fp_of(value_currency="USD") == fp_of(),
                  "ocid and currency are not scoring inputs"))
f = fp_of()
P0 = ws.validate(row())[0]
results.append(ok(ws.case_key(f, P0, None) != ws.case_key(f, P0, "A") != ws.case_key(f, P0, "B")
                  and ws.case_key(f, P0, "") == ws.case_key(f, P0, None)
                  and ws.case_key(f, P0, None) != ws.case_key(f, {**P0, "ocid": "other"}, None)
                  and ws.case_key(f, P0, None) != ws.case_key(f, {**P0, "value_currency": "USD"}, None),
                  "case key = fingerprint, OCID, currency and contract_ref; empty ref means none"))

# 3 validation
p, ref, e = ws.validate(row(contract_ref="  R-1 ", supplier_name="", status="", dateSigned=""))
results.append(ok(not e and ref == "R-1" and p["supplier_name"] is None and p["status"] is None and p["dateSigned"] is None
                  and p["tender_tenderPeriod_endDate"] == "2025-03-14T00:00:00+00:00" and p["value_amount"] == 1250000.0,
                  "empty optional cells become not reported; dates canonical; value a number"))
bad = {f for f, _ in ws.validate(row(buyer_name="  ", value_amount="1,250,000", tender_tenderPeriod_endDate="2017-12-31",
                                     dateSigned="soon", buyer_id=""))[2]}
results.append(ok(bad == {"buyer_name", "value_amount", "tender_tenderPeriod_endDate", "dateSigned", "buyer_id"},
                  "blank name, commas, pre-2018 closing, bad date and missing id refused"))
results.append(ok({f for f, _ in ws.validate(row(value_amount="-1"))[2]} == {"value_amount"}
                  and {f for f, _ in ws.validate(row(value_amount="nan"))[2]} == {"value_amount"}, "negative or nan value refused"))
results.append(ok(ws.validate(row(supplier_name="NA"))[0]["supplier_name"] == "NA", "the text NA is a name, not a gap"))

# 4 reading files
parsed = ws.read_csv(b"\xef\xbb\xbf" + csv_bytes([row(), row(ocid="ocds-2")]) + b"\n\n")
results.append(ok(len(parsed) == 2 and parsed[0][1]["buyer_id"] == "7", "UTF-8 BOM read, blank lines skipped"))
refused = []
for data in (csv_bytes([row()], header=ws.TEMPLATE + ["extra"]), b"buyer_id,buyer_id\n1,1\n",
             csv_bytes([row()], header=["buyer_id", "buyer_name"]), csv_bytes([row()] * 501),
             b"x" * (ws.MAX_UPLOAD_BYTES + 1), "buyer_id\né".encode("latin-1"), b"", csv_bytes([])):
    try:
        ws.read_csv(data); refused.append(False)
    except ws.FileProblem:
        refused.append(True)
results.append(ok(all(refused), "unknown or repeated columns, missing required, 501 rows, >1 MB, non-UTF-8, empty: refused"))
short = ws.read_csv(csv_bytes([row()]) + b'"1","2"\n')
results.append(ok(short[1][1] is None and short[1][0] == 2, "row with the wrong number of cells reported, not guessed"))

# 5 planning: distinct OCIDs kept, exact repeats skipped with a warning, contract_ref separates
rows_ = [row(), row(supplier_name="Other Ltd"), row(), row(ocid="ocds-9"), row(ocid="ocds-9", contract_ref="R-9"),
         row(value_amount="x"), row(value_currency="USD")]
plan = ws.plan_import(ws.read_csv(csv_bytes(rows_)), {})
keys = [it.row for it in plan["items"]]
results.append(ok(keys == [1, 2, 4, 5, 7], "distinct OCID, contract_ref or currency: separate cases; exact repeat skipped"))
results.append(ok(len({it.fp for it in plan["items"] if it.row in (1, 4, 5, 7)}) == 1,
                  "those separations leave the scoring fingerprint unchanged"))
results.append(ok([s["row"] for s in plan["skipped"]] == [3] and [i["row"] for i in plan["invalid"]] == [6],
                  "skipped and invalid rows listed by row number"))
w = {x["row"]: x["message"] for x in plan["warnings"]}
results.append(ok(3 in w and "identical to row 1" in w[3] and "skipped" in w[3]
                  and all(r in w and "kept as a separate case" in w[r] for r in (4, 5, 7)),
                  "ambiguity warnings: exact repeat in the file, and identical inputs kept apart by identifiers"))
ws_cases = {it.key: {"fingerprint": it.fp, "payload": it.payload, "contract_ref": it.contract_ref}
            for it in plan["items"]}
again = ws.plan_import(ws.read_csv(csv_bytes(rows_)), ws_cases)
results.append(ok(not again["items"] and [x["row"] for x in again["skipped"]] == [1, 2, 3, 4, 5, 7]
                  and [x["row"] for x in again["warnings"]] == [1, 2, 3, 4, 7]
                  and all(x["kind"] == "re-import" for x in again["warnings"])
                  and "the same OCID" in again["warnings"][0]["message"],
                  "exact re-import skipped; rows without a contract_ref (same OCID included) flagged as ambiguous"))
anon = [row(ocid="")] * 2
p2 = ws.plan_import(ws.read_csv(csv_bytes(anon[:1])), {})
again = ws.plan_import(ws.read_csv(csv_bytes(anon[1:])), {it.key: {"fingerprint": it.fp, "payload": it.payload}
                                                           for it in p2["items"]})
results.append(ok(again["warnings"] and "no OCID and no contract_ref" in again["warnings"][0]["message"],
                  "no OCID and no contract_ref: matching a case is flagged as ambiguous"))

# 5b missing, empty and spaces stay distinct up to the request
pe, _, e1 = ws.validate(row(supplier_name="[empty]"))
pn, _, e2 = ws.validate(row(supplier_name=""))
ps, _, e3 = ws.validate(row(supplier_name="  "))
results.append(ok(not (e1 or e2 or e3) and pe["supplier_name"] == "" and pn["supplier_name"] is None
                  and ps["supplier_name"] == "  " and len({ws.fingerprint(x) for x in (pe, pn, ps)}) == 3,
                  "supplier: [empty] is empty text, empty cell is not reported, spaces kept; three fingerprints"))
csv_p = ws.plan_import(ws.read_csv(csv_bytes([row(supplier_name="[empty]", ocid="[empty]"),
                                              row(supplier_name="", ocid="b")])), {})["items"]
results.append(ok(csv_p[0].payload["supplier_name"] == "" and csv_p[0].payload["ocid"] == ""
                  and csv_p[1].payload["supplier_name"] is None, "the distinction survives the CSV path"))
results.append(ok({f for f, _ in ws.validate(row(status="[empty]", buyer_name="[empty]"))[2]} == {"status", "buyer_name"},
                  "[empty] refused where the API refuses empty text"))

# 6 batching by the encoded request size
items = [ws.Item(i, {**ws.validate(row(ocid=f"o{i}"))[0], "buyer_name": "B" * 290}, None, f"{i}", f"{i}") for i in range(45)]
bs = ws.batches(items)
results.append(ok(all(len(b) <= 20 for b in bs) and sum(len(b) for b in bs) == 45, "at most 20 per request"))
big = [ws.Item(i, {**ws.validate(row())[0], "buyer_name": "B" * 300, "supplier_name": "S" * 300, "ocid": "O" * 200,
                    "buyer_id": "I" * 200}, None, f"{i}", f"{i}") for i in range(40)]
bs = ws.batches(big, limit=8000)
results.append(ok(all(len(ws.encode({"contracts": [x.payload for x in b]})) <= 8000 for b in bs) and len(bs) > 2
                  and sum(len(b) for b in bs) == 40, "requests split so the encoded body stays within the limit"))
huge = ws.Item(0, {**ws.validate(row())[0], "buyer_name": "é" * 300}, None, "h", "h")
ws.batches([huge], limit=500)
results.append(ok(huge.state == "failed", "a contract too large on its own is refused, not sent"))


# 7 retry policy with a scripted service
THR = dict(content.EXPECTED_THRESHOLDS)
MODEL = {"deployed_model": "eif", "comparison_model": "if", "artifact_sha256": content.EXPECTED_ARTIFACT_SHA256,
         "git_commit": "42d73ef", "freeze_commit": "737d16d", "thresholds": THR}
SHA = content.EXPECTED_ARTIFACT_SHA256
EXP = content.EXPECTED


def service(script, model=MODEL, thr=THR):
    calls = []
    def call(path, body):
        if path == "/model":
            return 200, dict(model)
        calls.append([c["ocid"] for c in body["contracts"]])
        step = script.pop(0) if script else "ok"
        if step == "ok":
            return 200, {"results": [{"ocid": c["ocid"], "score_eif": 0.6, "flag_eif": True, "pct_eif": 0.97}
                                     for c in body["contracts"]], "thresholds": thr, "deployed_model": "eif",
                         "comparison_model": "if",
                         "note": "n"}
        if isinstance(step, tuple):
            return step
        return step, {"detail": "x"}
    return call, calls


def fresh(n, **kw):
    return ws.plan_import(ws.read_csv(csv_bytes([row(ocid=f"o{i}", value_amount=str(1000 + i), **kw)
                                                 for i in range(n)])), {})["items"]


stored = []
its = fresh(3)
call, calls = service([(422, {"detail": "invalid request", "errors": [{"field": "contracts.1.tender_procurementMethod",
                                                                      "message": "unknown method"}]})])
r = ws.run_import(its, call, stored.append, EXP, sleep=lambda s: None)
results.append(ok(r["added"] == 2 and its[1].state == "failed" and calls == [["o0", "o1", "o2"], ["o0", "o2"]]
                  and its[1].errors[0][0] == "tender_procurementMethod", "422 with an index: that row dropped, rest resent once"))
its = fresh(3)
call, calls = service([(422, {"detail": "invalid request", "errors": [{"field": "contracts", "message": "bad"}]}),
                       "ok", (422, {"detail": "invalid request", "errors": [{"field": "contracts", "message": "bad"}]}), "ok"])
r = ws.run_import(its, call, lambda it: None, EXP, sleep=lambda s: None)
results.append(ok(calls[1:] == [["o0"], ["o1"], ["o2"]] and r["added"] == 2 and its[1].state == "failed",
                  "422 without an index: resent one contract at a time"))
its = fresh(3)
call, calls = service([401])
r = ws.run_import(its, call, lambda it: None, EXP, sleep=lambda s: None)
results.append(ok(r["pending"] == 3 and "refused" in r["stopped"] and len(calls) == 1, "401: stop at once, nothing lost"))
its = fresh(2)
pauses = []
call, calls = service([503, "ok"])
r = ws.run_import(its, call, lambda it: None, EXP, sleep=pauses.append)
results.append(ok(r["added"] == 2 and len(calls) == 2 and pauses == [ws.RETRY_PAUSE], "5xx: one retry after a pause"))

# 8 partial import resumes; event ids survive; no duplicates
with tempfile.TemporaryDirectory() as tmp:
    store = LocalStore(pathlib.Path(tmp) / "events.jsonl")
    its = fresh(45)
    ids = [it.event_id for it in its]
    call, calls = service(["ok", 0, 0])  # first batch scored, then the service disappears
    put = lambda it: store.append(ws.case_event(it, "import t", "Tester"), ws.case_check(it.key))  # noqa: E731
    r1 = ws.run_import(its, call, put, EXP, sleep=lambda s: None)
    n1 = len(ws.fold(store.events()))
    call, calls = service([])
    r2 = ws.run_import(its, call, put, EXP, sleep=lambda s: None)
    cases = ws.fold(store.events())
    results.append(ok(r1["added"] == 20 and r1["pending"] == 25 and n1 == 20 and r2["added"] == 45 and len(cases) == 45
                      and [it.event_id for it in its] == ids, "partial import stops cleanly and resumes with the same event ids"))
    again = ws.plan_import(ws.read_csv(csv_bytes([row(ocid=f"o{i}", value_amount=str(1000 + i))
                                                    for i in range(45)])), cases)
    results.append(ok(not again["items"] and len(again["skipped"]) == 45
                      and all(s["reason"] == "already in the review queue" for s in again["skipped"]),
                      "re-importing the same file creates no duplicates"))

    # 9 storage write succeeds but its reply is lost: the retry reuses the event id
    it = fresh(1, buyer_name="Lost Reply")[0]
    it.result = {"scores": {"flag_eif": False}, "meta": {}}
    state = {"n": 0}
    def flaky(x):
        out = store.append(ws.case_event(x, "single", "Tester"), ws.case_check(x.key))
        state["n"] += 1
        if state["n"] == 1:
            raise OSError("reply lost")
        return out
    ws.run_import([it], lambda *a: (_ for _ in ()).throw(AssertionError("must not rescore")), flaky, EXP,
                  sleep=lambda s: None)
    evs = [e for e in store.events() if e["event_id"] == it.event_id]
    results.append(ok(it.state == "done" and len(evs) == 1 and state["n"] == 2,
                      "lost storage reply: retried with the same event id, stored once, not rescored"))

    # 10 review conflicts
    key = next(iter(cases))
    a = ws.review_event(key, "under review", "Reviewer A", "", None)
    b = ws.review_event(key, "cleared", "Reviewer B", "", None)
    first = store.append(a, ws.review_check(key, None))
    try:
        store.append(b, ws.review_check(key, None)); conflict = False
    except ws.Conflict as e:
        conflict = e.latest["event_id"] == a["event_id"]
    b2 = ws.review_event(key, "cleared", "Reviewer B", "", a["event_id"])
    results.append(ok(first == "written" and conflict and store.append(b2, ws.review_check(key, a["event_id"])) == "written",
                      "stale review refused with the latest shown; accepted once based on it"))
    results.append(ok(store.append(b2, ws.review_check(key, "stale")) == "exists", "repeated review event is not stored twice"))
    c = ws.fold(store.events())[key]
    n = ws.counts(ws.fold(store.events()))
    results.append(ok(c["status"] == "cleared" and len(c["reviews"]) == 2 and n["completed"] == 1 and n["awaiting"] == 45
                      and n["prioritised"] == 44 and n["in_progress"] == 0,
                      "status and summary counts come from stored events"))
    for bad_kw in ({"status": "approved"}, {"reviewer": "  "}, {"note": "x" * 2001}):
        try:
            ws.review_event(key, **{"status": "new", "reviewer": "R", "note": "", "based_on": None, **bad_kw}); good = False
        except ValueError:
            good = True
        results.append(ok(good, f"review refused: {list(bad_kw)[0]}"))

    # 11 a second reader sees new events incrementally
    other = LocalStore(store.path)
    before = len(other.events())
    store.append(ws.review_event(key, "escalated", "R", "", b2["event_id"]))
    results.append(ok(len(other.events()) == before + 1, "another process sees appended events"))

# 12 torn lines and concurrent writers
with tempfile.TemporaryDirectory() as tmp:
    pth = pathlib.Path(tmp) / "e.jsonl"
    s1 = LocalStore(pth)
    s1.append({"event_id": "a", "type": "x"})
    with open(pth, "ab") as fh:
        fh.write(b'{"event_id": "torn", "ty')  # crash mid-write
    results.append(ok([e["event_id"] for e in s1.events()] == ["a"], "a partial last line is not read"))
    s1.append({"event_id": "b", "type": "x"})
    s2 = LocalStore(pth)
    results.append(ok([e["event_id"] for e in s2.events()] == ["a", "b"] and s2.bad_lines == 1,
                      "next write isolates the torn line; it is counted and skipped"))
    stores = [LocalStore(pth) for _ in range(4)]
    def writer(st_, i):
        for j in range(25):
            st_.append({"event_id": f"w{i}-{j}", "type": "x"})
            st_.append({"event_id": "shared", "type": "x"})
    th = [threading.Thread(target=writer, args=(s, i)) for i, s in enumerate(stores)]
    [t.start() for t in th]; [t.join() for t in th]
    lines = pth.read_bytes().split(b"\n")
    ids = [json.loads(l)["event_id"] for l in lines if l.strip() and not l.startswith(b'{"event_id": "torn"')]
    results.append(ok(len(ids) == 2 + 100 + 1 and ids.count("shared") == 1, "four concurrent writers: no lost or doubled events"))

# 13 fold: first case event for a key wins
e1 = {"type": "case", "event_id": "1", "case_key": "k", "fingerprint": "f", "payload": {}, "scores": {"flag_eif": True},
      "at": "t1"}
e2 = {**e1, "event_id": "2", "scores": {"flag_eif": False}, "at": "t2"}
results.append(ok(ws.fold([e1, e2])["k"]["at"] == "t1", "a second case event for the same key is ignored"))

# 14 historical overlap labels
frozen = [{"row_id": 0, "ocid": "ocds-1", **pa}, {"row_id": 1, "ocid": "ocds-1", **pa, "value_amount": 9.0},
          {"row_id": 2, "ocid": "ocds-2", **pa}]
idx = ws.frozen_index(frozen)
results.append(ok(ws.overlap({"ocid": "z"}, ws.fingerprint(pb), idx) == {"kind": "exact", "rows": [0, 2]},
                  "identical inputs: every matching frozen row listed"))
results.append(ok(ws.overlap({"ocid": "ocds-1"}, "other", idx)["kind"] == "related"
                  and ws.overlap({"ocid": "new"}, "other", idx)["kind"] == "none", "same OCID only: related, no score"))

# 14b model provenance from /model, checked against the frozen artefact
its = fresh(2)
call, calls = service([], model={**MODEL, "artifact_sha256": "0" * 64})
r = ws.run_import(its, call, lambda it: None, EXP, sleep=lambda s: None)
results.append(ok(r["pending"] == 2 and "different model artefact" in r["stopped"] and not calls,
                  "unexpected artefact hash: nothing scored"))
its = fresh(2)
call, calls = service([], thr={"eif": 0.1, "if": 0.56})
r = ws.run_import(its, call, lambda it: None, EXP, sleep=lambda s: None)
results.append(ok(r["pending"] == 2 and "does not match" in r["stopped"], "score reply with other thresholds: refused"))
its = fresh(1)
call, _ = service([])
ws.run_import(its, call, lambda it: None, EXP, sleep=lambda s: None)
prov = its[0].result["meta"]["provenance"]
results.append(ok(prov["artifact_sha256"] == SHA and prov["freeze_commit"] == "737d16d" and prov["thresholds"] == THR,
                  "provenance stored with each scored case"))
for broken, why in (({**MODEL, "freeze_commit": None}, "incomplete"), ({k: v for k, v in MODEL.items() if k != "thresholds"},
                    "incomplete"), ({**MODEL, "thresholds": {"eif": 0.5, "if": 0.56}}, "thresholds that differ"),
                   ({**MODEL, "comparison_model": "rrf"}, "IF as comparison")):
    its = fresh(1)
    call, calls = service([], model=broken)
    r = ws.run_import(its, call, lambda it: None, EXP, sleep=lambda s: None)
    results.append(ok(r["pending"] == 1 and why in r["stopped"] and not calls, f"model information refused: {why}"))
sb = json.loads((ROOT / "models" / "serving_bundle.json").read_text())
results.append(ok(sb["artifact_sha256"] == SHA and sb["thresholds"] == content.EXPECTED_THRESHOLDS,
                  "expected artefact hash and thresholds equal models/serving_bundle.json"))

# 14e2 buyer ids: the dashboard accepts exactly what the frozen pipeline converts without loss
import pandas as pd
from serving.core import prepare_rows
kind = sb["buyer_kind"]
cases_ = ["7", "0042", "900000001", "123456789012345678", "EXAMPLE-01", "7.5", "7.0", "1e3", " 7", "-5", "+7",
          "\u0663", "", "99999999999999999999"]
agree = []
for v in cases_:
    p_, _, errs = ws.validate(row(buyer_id=v))
    dash_ok = not any(f == "buyer_id" for f, _ in errs)
    try:
        X = prepare_rows(pd.DataFrame([{**ws.validate(row())[0], "buyer_id": v}]), kind)
        pipe = int(X["buyer_id"].iloc[0])
    except (ValueError, OverflowError):
        pipe = None
    # accepted here only if the pipeline accepts it and reads the same number we fingerprint
    agree.append(not dash_ok or (pipe is not None and str(pipe) == ws.canonical("buyer_id", p_["buyer_id"])))
results.append(ok(kind == "int64" and all(agree), "every buyer id accepted here converts exactly in the frozen pipeline"))
results.append(ok([not any(f == "buyer_id" for f, _ in ws.validate(row(buyer_id=v))[2]) for v in cases_] ==
                  [True, True, True, True] + [False] * 10,
                  "refused: text ids, decimals (7.5 would become 7), exponents, spaces, signs, non-ASCII digits, too long"))
exp_rows = pd.DataFrame([it.payload for it in ws.plan_import(ws.read_csv(ws.example_csv(content.EXAMPLE_ROWS).encode()),
                                                                {})["items"]])
try:
    prepare_rows(exp_rows, kind); ex_ok = True
except ValueError:
    ex_ok = False
try:
    prepare_rows(exp_rows.assign(buyer_id="EXAMPLE-01"), kind); old_ok = True
except ValueError:
    old_ok = False
results.append(ok(ex_ok and not old_ok, "example CSV passes the frozen pipeline's input preparation (the old ids did not)"))
msg = dict(ws.validate(row(buyer_id="EXAMPLE-01"))[2])["buyer_id"]
results.append(ok("digits only" in msg and "leading zeros" in msg, "buyer id error explains the rule"))

# 14e3 several active flags: every one kept, in order; graded indicators described without cut-offs
from dashboard.indicators import tags as ind_tags, sentences
r3 = {"f1_direct_award": 1, "is_signed_pre_closure": 1, "above_p99": 1, "zero_value_award": 0, "is_terminated": 0,
      "f3_decision_period": 0.9, "f4_supplier_concentration": 0.6, "f5_benford_deviation": 0.7,
      "tender_tenderPeriod_endDate": "2025-03-10", "dateSigned": "2025-03-01", "days_to_signing": -9}
sen = " ".join(sentences(r3))
from dashboard.indicators import checks, ACTIONS, FLAGS as FL
results.append(ok(set(ACTIONS) == set(FL) and [t for t, _ in checks(r3)] == ind_tags(r3)
                  and all(a.endswith(".") and len(a) < 80 for a in ACTIONS.values()),
                  "every screening flag has one short suggested action; actions follow the fired flags"))
plain = " ".join(sentences(r3, plain=True))
results.append(ok("(f" not in plain and "Benford" not in plain and "training" not in plain and "Direct award" not in plain
                  and "before the tender closed" in plain and "60% of the buyer's earlier award value" in plain,
                  "review-page wording: no indicator codes or research terms; flags left to the screening checks"))
results.append(ok(ind_tags(r3) == ["Direct award", "Signed before close", "Very high value"]
                  and all(x in sen for x in ("(f3)", "(f4)", "(f5)", "Direct or specially", "before the tender closed",
                                             "99th percentile")) and "SHAP" not in sen,
                  "three active flags give three tags; f3, f4 and f5 explained in words; no SHAP in the scorecard"))

# 14f historical explanation labels: every frozen input has a readable label; names are unchanged
from dashboard.text import label, INPUT_LABELS
names = sb["input_names"]
results.append(ok(len(names) == 14 and all(label(n) in INPUT_LABELS.values() for n in names)
                  and label("flags__above_p99") == "Value above the training 99th percentile"
                  and label("odd__thing") == "odd__thing", "all 14 frozen input names map to labels; unknown names shown as is"))

# 14g example CSV: fictional, valid, and shows two awards under one OCID
ex = ws.plan_import(ws.read_csv(ws.example_csv(content.EXAMPLE_ROWS).encode()), {})
pl = {it.contract_ref: it.payload for it in ex["items"]}
results.append(ok(len(ex["items"]) == 7 and not ex["invalid"] and not ex["skipped"]
                  and pl["EX-004"]["supplier_name"] is None and pl["EX-005"]["supplier_name"] == ""
                  and pl["EX-006-A"]["ocid"] == pl["EX-006-B"]["ocid"]
                  and all(r["buyer_name"].startswith("Example") for r in content.EXAMPLE_ROWS)
                  and all(ws.BUYER_ID.fullmatch(r["buyer_id"]) for r in content.EXAMPLE_ROWS),
                  "example CSV: 7 valid fictional contracts, missing and empty supplier, shared OCID kept apart"))

# 14c two imports of the same file at the same time: one case each, honest counts
with tempfile.TemporaryDirectory() as tmp:
    pth = pathlib.Path(tmp) / "e.jsonl"
    plans = [fresh(30), fresh(30)]
    outs = [None, None]
    gate = threading.Barrier(2)
    def worker(i):
        st_ = LocalStore(pth)
        call_, _ = service([])
        gate.wait()
        outs[i] = ws.run_import(plans[i], call_, lambda it: st_.append(ws.case_event(it, f"import {i}", "T"),
                                                                        ws.case_check(it.key)), EXP, sleep=lambda s: None)
    th = [threading.Thread(target=worker, args=(i,)) for i in range(2)]
    [t.start() for t in th]; [t.join() for t in th]
    evs = [e for e in LocalStore(pth).events() if e["type"] == "case"]
    results.append(ok(len(evs) == 30 and len({e["case_key"] for e in evs}) == 30
                      and outs[0]["added"] + outs[1]["added"] == 30 and outs[0]["duplicate"] + outs[1]["duplicate"] == 30,
                      "concurrent imports: 30 case events, added counts sum to 30, the rest reported as duplicates"))

# 14d signing chronology from the original dates; disagreements reported, not corrected
from dashboard.indicators import chronology, sentences
base = {"tender_tenderPeriod_endDate": "2025-03-01T00:00:00+00:00", "dateSigned": "2025-03-06T00:00:00+00:00"}
results.append(ok(chronology({**base, "days_to_signing": 5, "is_signed_pre_closure": 0}) ==
                  ("Signed 5 days after the tender closed.", None), "consistent record: one plain statement"))
t, n_ = chronology({**base, "dateSigned": "2025-02-20", "days_to_signing": -9, "is_signed_pre_closure": 1})
results.append(ok(t == "Signed 9 days before the tender closed." and n_ is None, "early signing worded from the dates"))
t, n_ = chronology({**base, "days_to_signing": 5, "is_signed_pre_closure": 1})
results.append(ok(n_ and "flag does not match" in n_ and "nothing has been corrected" in n_,
                  "flag contradicting the dates: reported"))
t, n_ = chronology({**base, "days_to_signing": 22, "is_signed_pre_closure": 0})
results.append(ok(n_ and "(22)" in n_ and "(5)" in n_, "recorded days contradicting the dates: reported"))
results.append(ok(chronology({"days_to_signing": 0, "is_signed_pre_closure": 0})[0] ==
                  "Signed on the day the tender closed.", "no dates: the recorded days are used"))
txt = " ".join(sentences({**base, "days_to_signing": 5, "is_signed_pre_closure": 1, "f3_decision_period": 0.8}))
results.append(ok("after the tender closed" in txt and "inconsistent" in txt and "days after close" not in txt,
                  "scorecard never states two chronologies without flagging it"))

# 14e .gitignore keeps every earlier rule
import subprocess
old = subprocess.run(["git", "show", "HEAD:.gitignore"], cwd=ROOT, capture_output=True, text=True)
if old.returncode == 0:
    now_lines = set((ROOT / ".gitignore").read_text().splitlines())
    results.append(ok(set(l for l in old.stdout.splitlines() if l.strip()) <= now_lines and "/workspace_data/" in now_lines,
                      ".gitignore keeps every committed rule and ignores workspace records"))
else:
    print("SKIP .gitignore check (no git history here)")

# 15 export safety
results.append(ok([ws.safe_cell(v) for v in ("=1+1", "+a", "-a", "@a", "\tx", "plain", -5, None)]
                  == ["'=1+1", "'+a", "'-a", "'@a", "'\tx", "plain", -5, None], "spreadsheet formulas neutralised in exports"))


# 16 the client sends exactly the bytes that were measured
class Echo(BaseHTTPRequestHandler):
    got = {}
    def log_message(self, *a):
        pass
    def do_POST(self):
        Echo.got = {"len": int(self.headers["Content-Length"]), "body": self.rfile.read(int(self.headers["Content-Length"]))}
        b = b'{"results": []}'
        self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)


srv = HTTPServer(("127.0.0.1", 0), Echo)
threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ["TRIAGE_API_URL"], os.environ["TRIAGE_API_KEY"] = f"http://127.0.0.1:{srv.server_port}", "k" * 20
body = {"contracts": [ws.validate(row(buyer_name="Nairobi \u00e9\u00e8", supplier_name="[empty]"))[0],
                      ws.validate(row(supplier_name=""))[0], ws.validate(row(supplier_name=" "))[0]]}
api_client.call("/score", body)
sent = json.loads(Echo.got["body"])["contracts"]
results.append(ok(Echo.got["len"] == len(ws.encode(body)) and Echo.got["body"] == ws.encode(body),
                  "Content-Length equals the measured encoded size"))
results.append(ok([c["supplier_name"] for c in sent] == ["", None, " "], "empty text, null and a space reach the API as sent"))
results.append(ok(api_client.FIELDS == ws.API_FIELDS and len(api_client.FIELDS) == 11
                  and "value_currency" in api_client.payload_from_row({"value_currency": "KES"}),
                  "historical payloads use the 11 API fields"))
srv.shutdown()

print(f"\n{sum(results)}/{len(results)} tests passed")
sys.exit(0 if all(results) else 1)
