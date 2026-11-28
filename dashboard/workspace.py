"""Workspace logic for ProcureLens: identities, CSV import, batching, retries and case state.

No Streamlit here, so everything can be tested on its own.

Three identities are kept apart:
  scoring fingerprint  SHA-256 of the 9 fields that reach the model, in API form (historical matching)
  case key             fingerprint, ocid, currency and the optional contract_ref (workspace identity)
  frozen row_id        position in the frozen test-period bundle (historical identity)
An OCID alone identifies none of them: one OCID can hold several awards.

Missing and empty text: an empty CSV cell or form field means "not reported" (null). The token
[empty] means text that is present but empty (""). Spaces are kept exactly.
"""
import csv
import hashlib
import io
import json
import math
import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

# the 11 request fields of serving/schema.py, in schema order
API_FIELDS = ["ocid", "buyer_id", "buyer_name", "supplier_name", "value_amount", "value_currency",
              "tender_mainProcurementCategory", "tender_procurementMethod", "status",
              "tender_tenderPeriod_endDate", "dateSigned"]
# ocid is echoed and value_currency is not used, so 9 fields decide the score
SCORING_FIELDS = [f for f in API_FIELDS if f not in ("ocid", "value_currency")]
TEMPLATE = ["contract_ref"] + API_FIELDS
REQUIRED = ["buyer_id", "buyer_name", "value_amount", "tender_procurementMethod", "tender_tenderPeriod_endDate"]
MAX_LEN = {"contract_ref": 100, "ocid": 200, "buyer_id": 200, "buyer_name": 300, "supplier_name": 300,
           "value_currency": 10, "tender_mainProcurementCategory": 50, "tender_procurementMethod": 50,
           "status": 50}
DATES = ("tender_tenderPeriod_endDate", "dateSigned")
EMPTY = "[empty]"  # explicit empty text, as opposed to an empty cell (not reported)
# fields where the API accepts empty text; elsewhere [empty] is refused, as the API would
EMPTY_OK = ("ocid", "supplier_name", "value_currency")
EARLIEST_CLOSING = datetime(2018, 1, 1, tzinfo=timezone.utc)
DATE_MIN, DATE_MAX = datetime(1990, 1, 1, tzinfo=timezone.utc), datetime(2100, 1, 1, tzinfo=timezone.utc)

# The frozen pipeline reads buyer_id with pandas.to_numeric and casts it to int64
# (serving/core.py prepare_rows, buyer_kind "int64" in models/serving_bundle.json). Only plain ASCII
# digits are accepted here: they convert exactly. Text such as EXAMPLE-01 is refused by the API, and
# forms like 7.5 or 1e3 would be converted silently (7.5 becomes 7), so they are refused here too.
BUYER_ID = re.compile(r"[0-9]{1,18}")
BUYER_ID_HELP = ("a whole number of digits only, as in the PPRA release, for example 1024. The scoring "
                 "model reads it as a number, so leading zeros are ignored: 0042 is the same buyer as 42")

MAX_ROWS = 500
MAX_UPLOAD_BYTES = 1_000_000
MAX_BATCH = 20            # serving/schema.py MAX_BATCH
API_MAX_BYTES = 64_000    # serving/schema.py MAX_BODY_BYTES
RETRY_PAUSE = 2.0
STATUSES = ["new", "under review", "cleared", "escalated"]
OPEN = ("new", "under review")


class FileProblem(ValueError):
    """The whole file is refused (size, encoding, header, row count)."""


class Conflict(Exception):
    """Someone else changed the case since this reviewer last saw it."""

    def __init__(self, latest):
        super().__init__("case changed since it was opened")
        self.latest = latest


# ---------- canonical values ----------

def parse_date(text):
    """ISO 8601 text to an aware UTC datetime. Dates without a time zone are UTC, as in the API."""
    d = datetime.fromisoformat(str(text).strip())
    return d.replace(tzinfo=timezone.utc) if d.tzinfo is None else d.astimezone(timezone.utc)


def iso(d):
    return d.isoformat()


def _missing(v):
    if v is None:
        return True
    try:
        return bool(v != v)  # nan, NaT
    except (TypeError, ValueError):
        return True  # pandas NA


def canonical(field_name, v):
    """One value as fingerprinted. Text is kept exactly, spaces included; missing is None."""
    if _missing(v):
        return None
    if hasattr(v, "item"):  # numpy scalar
        v = v.item()
    if field_name in DATES:
        return iso(parse_date(v))
    if field_name == "value_amount":
        return repr(float(v))
    if field_name == "buyer_id":
        # as the model sees it: the number, so 0042 and 42 are the same buyer
        if isinstance(v, float) and v.is_integer():
            return str(int(v))  # a pandas column with gaps turns 7 into 7.0
        if isinstance(v, int) or (isinstance(v, str) and BUYER_ID.fullmatch(v)):
            return str(int(v))
    return v if isinstance(v, str) else str(v)


def fingerprint(payload):
    body = json.dumps([canonical(f, payload.get(f)) for f in SCORING_FIELDS], ensure_ascii=False,
                      separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def case_key(fp, payload, contract_ref):
    """Workspace identity. Adds award-level metadata to the fingerprint; none of it reaches the model."""
    body = json.dumps([fp, payload.get("ocid"), payload.get("value_currency"), contract_ref or None],
                      ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def frozen_index(rows):
    """Fingerprint -> frozen row_ids, and ocid -> row_ids, from bundle records (dicts with row_id)."""
    by_fp, by_ocid = {}, {}
    for r in rows:
        by_fp.setdefault(fingerprint(r), []).append(int(r["row_id"]))
        if not _missing(r.get("ocid")):
            by_ocid.setdefault(str(r["ocid"]), []).append(int(r["row_id"]))
    return by_fp, by_ocid


def overlap(payload, fp, index):
    """Historical overlap label. A frozen score is offered only for identical scoring inputs."""
    if index is None:
        return {"kind": "unavailable", "rows": []}
    by_fp, by_ocid = index
    if fp in by_fp:
        return {"kind": "exact", "rows": by_fp[fp]}
    same = by_ocid.get(str(payload.get("ocid"))) if payload.get("ocid") else None
    if same:
        return {"kind": "related", "rows": same}
    return {"kind": "none", "rows": []}


# ---------- validating one contract ----------

def validate(raw):
    """Text cells (or form fields) to an API payload in canonical form, plus (field, message) errors.

    An empty cell means 'not reported' for optional fields. Other text is kept exactly.
    """
    p, errs = {}, []
    ref = (raw.get("contract_ref") or "").strip() or None
    for f in API_FIELDS:
        v = raw.get(f)
        v = None if v is None or v == "" else str(v)
        if v == EMPTY:
            if f not in EMPTY_OK:
                errs.append((f, f"{EMPTY} is not allowed here"))
                p[f] = None
                continue
            v = ""
        if f in REQUIRED and v is None:
            errs.append((f, "required"))
        elif v is not None and f in MAX_LEN and len(v) > MAX_LEN[f]:
            errs.append((f, f"at most {MAX_LEN[f]} characters"))
        p[f] = v
    if ref and len(ref) > MAX_LEN["contract_ref"]:
        errs.append(("contract_ref", f"at most {MAX_LEN['contract_ref']} characters"))
    if p["buyer_name"] is not None and not p["buyer_name"].strip():
        errs.append(("buyer_name", "must not be blank"))
    if p["buyer_id"] is not None and not BUYER_ID.fullmatch(p["buyer_id"]):
        errs.append(("buyer_id", BUYER_ID_HELP))
    if p["value_amount"] is not None:
        try:
            x = float(p["value_amount"])
            if not math.isfinite(x) or x < 0:
                raise ValueError
            p["value_amount"] = x
        except ValueError:
            errs.append(("value_amount", "a number of 0 or more, without commas, for example 1250000"))
    for f, lo in (("tender_tenderPeriod_endDate", EARLIEST_CLOSING), ("dateSigned", DATE_MIN)):
        if p[f] is None:
            continue
        try:
            d = parse_date(p[f])
            if not lo <= d < DATE_MAX:
                raise ValueError
            p[f] = iso(d)
        except ValueError:
            errs.append((f, "an ISO date such as 2025-03-14" + (", from 2018-01-01" if f != "dateSigned" else "")))
    return p, ref, errs


# ---------- reading a CSV file ----------

def template_csv():
    return ",".join(TEMPLATE) + "\n"


def example_csv(rows):
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=TEMPLATE, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue()


def read_csv(data):
    """Bytes of an uploaded file to a list of (row number, cells). Refuses the whole file on any
    structural problem, so nothing is half-imported by accident."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise FileProblem(f"the file is larger than {MAX_UPLOAD_BYTES // 1000} KB")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise FileProblem("the file is not UTF-8 text; save it as CSV UTF-8")
    rows = list(csv.reader(io.StringIO(text, newline="")))
    if not rows:
        raise FileProblem("the file is empty")
    header = [h.strip() for h in rows[0]]
    unknown = [h for h in header if h not in TEMPLATE]
    if unknown:
        raise FileProblem(f"unknown columns: {', '.join(unknown)}. Use the template's column names")
    if len(set(header)) != len(header):
        raise FileProblem("a column name appears twice")
    missing = [h for h in REQUIRED if h not in header]
    if missing:
        raise FileProblem(f"missing required columns: {', '.join(missing)}")
    out = []
    for n, cells in enumerate(rows[1:], start=1):
        if not any(c != "" for c in cells):
            continue  # blank line
        if len(cells) != len(header):
            out.append((n, None))
            continue
        out.append((n, dict(zip(header, cells))))
    if len(out) > MAX_ROWS:
        raise FileProblem(f"{len(out)} rows; at most {MAX_ROWS} per file. Split the file and import each part")
    if not out:
        raise FileProblem("the file has a header but no contracts")
    return out


# ---------- planning an import ----------

@dataclass
class Item:
    row: int
    payload: dict
    contract_ref: object
    fp: str
    key: str
    event_id: str = field(default_factory=lambda: uuid.uuid4().hex)  # fixed before the first write
    state: str = "pending"   # pending, done, failed
    errors: list = field(default_factory=list)
    result: object = None


def _who(x):
    return f"row {x}" if isinstance(x, int) else "a contract already in the queue"


def plan_import(parsed, cases):
    """Sorts parsed rows into new items, invalid rows, duplicates and warnings.

    cases: existing workspace cases (dict case key -> case). Nothing is sent or stored here.
    A row is a duplicate only if fingerprint, ocid, currency and contract_ref all match.
    Rows with identical scoring inputs but other award identifiers are kept, with a warning.
    """
    items, invalid, skipped, warnings = [], [], [], []
    seen_keys, fps = {}, {}
    for c in cases.values():
        fps.setdefault(c["fingerprint"], []).append(("case", c["payload"], c.get("contract_ref")))
    for n, cells in parsed:
        if cells is None:
            invalid.append({"row": n, "field": "(row)", "message": "wrong number of cells"})
            continue
        p, ref, errs = validate(cells)
        if errs:
            invalid += [{"row": n, "field": f, "message": m} for f, m in errs]
            continue
        fp = fingerprint(p)
        key = case_key(fp, p, ref)
        if key in seen_keys:
            skipped.append({"row": n, "reason": f"same as row {seen_keys[key]} in this file"})
            if not ref:
                warnings.append({"row": n, "kind": "in file",
                                 "message": f"identical to row {seen_keys[key]}, including OCID and "
                                 "currency; skipped. If it is a different award, add a contract_ref"})
            continue
        if key in cases:
            skipped.append({"row": n, "reason": "already in the review queue"})
            if not ref:
                why = "the same OCID" if p.get("ocid") else "no OCID"
                warnings.append({"row": n, "kind": "re-import",
                                 "message": f"identical to a contract already in the queue, with {why} and no contract_ref; skipped "
                                 "as a re-import. If it is a different award, add a contract_ref"})
            continue
        others = fps.get(fp, [])
        if others:
            warnings.append({"row": n, "kind": "kept apart",
                             "message": f"identical scoring inputs to {_who(others[0][0])} with a different "
                             "OCID, currency or contract_ref; kept as a separate case. The scores will be identical"})
        seen_keys[key] = n
        fps.setdefault(fp, []).append((n, p, ref))
        items.append(Item(n, p, ref, fp, key))
    return {"items": items, "invalid": invalid, "skipped": skipped, "warnings": warnings}


# ---------- batching and sending ----------

def encode(body):
    """The exact bytes sent to the API (api_client uses this too)."""
    return json.dumps(body).encode("utf-8")


def batches(items, limit=API_MAX_BYTES, max_n=MAX_BATCH):
    """Groups of at most max_n whose encoded request is at most limit bytes.
    A contract too large on its own is marked failed."""
    out, cur = [], []
    for it in items:
        if len(encode({"contracts": [it.payload]})) > limit:
            it.state, it.errors = "failed", [("(contract)", "too large for one request")]
            continue
        trial = cur + [it]
        if len(trial) <= max_n and len(encode({"contracts": [x.payload for x in trial]})) <= limit:
            cur = trial
        else:
            out.append(cur)
            cur = [it]
    if cur:
        out.append(cur)
    return out


def _row_errors(body, n):
    """422 body -> {index: [(field, message)]}, plus errors without an index."""
    by_i, general = {}, []
    for e in body.get("errors", []) if isinstance(body, dict) else []:
        parts = str(e.get("field", "")).split(".")
        if len(parts) >= 2 and parts[0] == "contracts" and parts[1].isdigit() and int(parts[1]) < n:
            by_i.setdefault(int(parts[1]), []).append((".".join(parts[2:]) or "(contract)", e.get("message", "")))
        else:
            general.append(e.get("message", "invalid"))
    return by_i, general


class CaseExists(Exception):
    """Another import stored this case first."""


PROVENANCE = ("deployed_model", "comparison_model", "artifact_sha256", "git_commit", "freeze_commit", "thresholds")


def provenance(call, expected):
    """Model provenance from the authenticated /model endpoint. Every field must be present, the
    artefact hash and both thresholds must equal the frozen values; otherwise nothing is scored."""
    status, m = call("/model", None)
    if status != 200 or not isinstance(m, dict):
        raise Stop("the scoring service's model information could not be read")
    missing = [k for k in PROVENANCE if not m.get(k)]
    if missing:
        raise Stop(f"the scoring service's model information is incomplete ({', '.join(missing)}); nothing was scored")
    if m["artifact_sha256"] != expected["artifact_sha256"]:
        raise Stop("the scoring service reports a different model artefact than the frozen one; nothing was scored")
    if m["deployed_model"] != "eif" or m["comparison_model"] != "if":
        raise Stop("the scoring service does not report EIF as deployed and IF as comparison")
    if m["thresholds"] != expected["thresholds"]:
        raise Stop("the scoring service reports thresholds that differ from the frozen ones; nothing was scored")
    return {k: m[k] for k in PROVENANCE}


def check_reply(reply, prov):
    """A scoring reply must carry the same model metadata as the verified /model answer."""
    for k in ("deployed_model", "comparison_model", "thresholds"):
        if reply.get(k) != prov[k]:
            raise Stop("the scoring reply does not match the verified model information; nothing was used")


class Stop(Exception):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def _post(call, items, sleep):
    """One request with one retry on 5xx or no answer. Stops on configuration errors."""
    body = {"contracts": [it.payload for it in items]}
    status, reply = call("/score", body)
    if status == 0 or status >= 500:
        sleep(RETRY_PAUSE)
        status, reply = call("/score", body)
        if status == 0 or status >= 500:
            raise Stop("the scoring service did not answer; the remaining contracts are kept for a retry")
    if status in (401, 403):
        raise Stop("the dashboard's access to the scoring service was refused (configuration)")
    if status in (411, 413):
        raise Stop(f"the scoring service refused the request size (status {status}, configuration)")
    if status not in (200, 422):
        raise Stop(f"unexpected answer from the scoring service (status {status})")
    return status, reply


def _score(call, items, sleep, prov, singles=False):
    """Scores items. 422 with indices: drop those, resend the rest once. 422 without an index:
    one contract at a time."""
    status, reply = _post(call, items, sleep)
    if status == 200:
        res = reply.get("results", [])
        if len(res) != len(items):
            raise Stop("the scoring service returned a different number of results")
        check_reply(reply, prov)
        meta = {**{k: reply.get(k) for k in ("deployed_model", "comparison_model", "thresholds", "note",
                                               "latency_ms")}, "provenance": prov}
        for it, r in zip(items, res):
            it.result = {"scores": r, "meta": meta}
        return
    by_i, general = _row_errors(reply, len(items))
    if by_i and not singles:
        for i, errs in by_i.items():
            items[i].state, items[i].errors = "failed", errs
        rest = [it for i, it in enumerate(items) if i not in by_i]
        if rest:
            _score(call, rest, sleep, prov, singles=True)
    elif len(items) == 1:
        items[0].state = "failed"
        items[0].errors = [e for errs in by_i.values() for e in errs] or [("(contract)", m) for m in general] \
            or [("(contract)", "not accepted")]
    else:
        for it in items:
            _score(call, [it], sleep, prov, singles=True)


def run_import(items, call, store_case, expected, sleep=time.sleep, progress=None):
    """Scores pending items and stores each as a case. Safe to run again on the same items:
    stored items are skipped, scored-but-unstored items are stored without rescoring, and
    every item keeps its event id, so a lost storage reply cannot create a second event.
    A case stored first by another import is counted as a duplicate, not as added."""
    todo = [it for it in items if it.state == "pending"]
    reason = None
    done = 0
    try:
        need = [it for it in todo if it.result is None]
        prov = provenance(call, expected) if need else None
        for b in batches(need):
            _score(call, b, sleep, prov)
            for it in b:
                if it.state == "pending" and it.result is not None:
                    _store(store_case, it, sleep)
            done += len(b)
            if progress:
                progress(done, len(need))
        for it in todo:  # scored earlier, storage failed then
            if it.state == "pending" and it.result is not None:
                _store(store_case, it, sleep)
    except Stop as e:
        reason = e.reason
    n = lambda st: sum(it.state == st for it in items)  # noqa: E731
    return {"added": n("done"), "failed": n("failed"), "pending": n("pending"), "duplicate": n("duplicate"),
            "stopped": reason}


def _store(store_case, it, sleep):
    for attempt in (1, 2):
        try:
            store_case(it)
            it.state = "done"
            return
        except CaseExists:
            it.state = "duplicate"
            return
        except OSError:
            if attempt == 2:
                raise Stop("the workspace store could not be written; the remaining contracts are kept for a retry")
            sleep(RETRY_PAUSE)


# ---------- events and case state ----------

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def case_event(it, source, imported_by):
    return {"type": "case", "v": 2, "event_id": it.event_id, "at": now(), "case_key": it.key,
            "fingerprint": it.fp, "contract_ref": it.contract_ref, "payload": it.payload,
            "scores": it.result["scores"], "meta": it.result["meta"], "source": source,
            "imported_by": imported_by}


def case_check(key):
    """For store.append: refuse a case event if another import already stored this case."""
    def check(events):
        if any(e.get("type") == "case" and e.get("case_key") == key for e in events):
            raise CaseExists()
    return check


def review_event(key, status, reviewer, note, based_on, event_id=None):
    if status not in STATUSES:
        raise ValueError("unknown status")
    reviewer = (reviewer or "").strip()
    if not reviewer or len(reviewer) > 80:
        raise ValueError("reviewer name is required (at most 80 characters)")
    note = (note or "").strip()
    if len(note) > 2000:
        raise ValueError("note is limited to 2000 characters")
    return {"type": "review", "v": 1, "event_id": event_id or uuid.uuid4().hex, "at": now(), "case_key": key,
            "status": status, "reviewer": reviewer, "note": note, "based_on": based_on}


def fold(events):
    """Events in file order -> cases with their reviews and current status.
    The first case event for a case key wins; later copies are ignored."""
    cases, reviews = {}, {}
    for e in events:
        if e.get("type") == "case" and e.get("case_key") and e["case_key"] not in cases:
            cases[e["case_key"]] = {**e, "reviews": []}
        elif e.get("type") == "review":
            reviews.setdefault(e.get("case_key"), []).append(e)
    for k, c in cases.items():
        c["reviews"] = reviews.get(k, [])
        c["status"] = c["reviews"][-1]["status"] if c["reviews"] else "new"
        c["latest_review"] = c["reviews"][-1]["event_id"] if c["reviews"] else None
    return cases


def review_check(key, based_on):
    """For store.append: refuse the review if the case's latest review is not the one seen."""
    def check(events):
        latest = None
        for e in events:
            if e.get("type") == "review" and e.get("case_key") == key:
                latest = e
        if (latest["event_id"] if latest else None) != based_on:
            raise Conflict(latest)
    return check


def counts(cases):
    """Operational summary from stored cases only."""
    st = [c["status"] for c in cases.values()]
    return {"awaiting": st.count("new"),
            "prioritised": sum(1 for c in cases.values() if c["status"] in OPEN and c["scores"].get("flag_eif")),
            "in_progress": st.count("under review"),
            "completed": st.count("cleared") + st.count("escalated")}


# ---------- export ----------

def safe_cell(v):
    """Stops spreadsheet programs reading text as a formula."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v
