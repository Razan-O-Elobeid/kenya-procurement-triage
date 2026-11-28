"""Checks for the Blob Storage backend against an in-memory append blob. Run: python tests/test_blob_store.py

No Azure account is used. The fake follows the append-blob rules that matter here: creation only if
missing, appends conditional on the current length (412 otherwise), ranged reads and a block count.
"""
import sys, pathlib, os, threading, warnings
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
warnings.simplefilter("ignore")
from azure.core.exceptions import HttpResponseError, ResourceExistsError, ResourceNotFoundError
from dashboard import workspace as ws
from dashboard.store import BlobStore, LocalStore, make_store

ok = lambda cond, msg: print(("PASS " if cond else "FAIL ") + msg) or cond
results = []


def http(code):
    e = HttpResponseError(message=f"status {code}")
    e.status_code = code
    return e


class Props:
    def __init__(self, size, blocks):
        self.size, self.append_blob_committed_block_count = size, blocks


class Reader:
    def __init__(self, b):
        self.b = b

    def readall(self):
        return self.b


class FakeBlob:
    def __init__(self):
        self.data, self.exists, self.blocks, self.lock = bytearray(), False, 0, threading.Lock()
        self.lose_next_reply = self.fail_next = False
        self.creates = 0

    def create_append_blob(self, match_condition=None):
        with self.lock:
            if self.exists:
                raise ResourceExistsError(message="exists")
            self.exists, self.creates = True, self.creates + 1

    def get_blob_properties(self):
        if not self.exists:
            raise ResourceNotFoundError(message="missing")
        return Props(len(self.data), self.blocks)

    def download_blob(self, offset=None, length=None):
        if not self.exists:
            raise ResourceNotFoundError(message="missing")
        start = offset or 0
        end = len(self.data) if length is None else start + length
        return Reader(bytes(self.data[start:end]))

    def append_block(self, data, length=None, appendpos_condition=None):
        if self.fail_next:
            self.fail_next = False
            raise ConnectionError("network down")
        with self.lock:
            if appendpos_condition is not None and appendpos_condition != len(self.data):
                raise http(412)
            self.data += data
            self.blocks += 1
        if self.lose_next_reply:  # the write happened, the caller never hears
            self.lose_next_reply = False
            raise ConnectionError("reply lost")
        return {}


blob = FakeBlob()
s1 = BlobStore(blob)
results.append(ok(s1.events() == [] and s1.raw() == b"" and not blob.exists, "reading a missing blob: empty, nothing created"))
results.append(ok(s1.append({"event_id": "a", "type": "x"}) == "written" and blob.creates == 1, "first write creates the blob once"))
results.append(ok(s1.append({"event_id": "a", "type": "x"}) == "exists" and blob.blocks == 1, "same event id: not written twice"))

# lost reply: retry with the same event id finds it
blob.lose_next_reply = True
try:
    s1.append({"event_id": "b", "type": "x"}); raised = False
except OSError:
    raised = True
results.append(ok(raised and s1.append({"event_id": "b", "type": "x"}) == "exists" and blob.blocks == 2,
                  "lost storage reply: OSError, then the retry finds the event (stored once)"))
blob.fail_next = True
try:
    s1.append({"event_id": "c", "type": "x"}); raised = False
except OSError:
    raised = True
results.append(ok(raised and "c" not in {e["event_id"] for e in s1.events()}, "network failure surfaces as OSError"))

# a second reader sees new events incrementally; a lost race is retried after a fresh check
s2 = BlobStore(blob)
results.append(ok([e["event_id"] for e in s2.events()] == ["a", "b"], "another instance reads the record"))
s1.append({"event_id": "d", "type": "x"})
results.append(ok(len(s2.events()) == 3, "and sees later events"))

# review conflict across instances (stale view refused)
key = "k1"
s1.append(ws.review_event(key, "under review", "A", "", None, event_id="r1"), ws.review_check(key, None))
try:
    s2.append(ws.review_event(key, "cleared", "B", "", None, event_id="r2"), ws.review_check(key, None)); conflict = False
except ws.Conflict:
    conflict = True
results.append(ok(conflict, "stale review refused across instances"))

# concurrent writers: appends conditional on length, so nothing interleaves or doubles
blob2 = FakeBlob()
stores = [BlobStore(blob2) for _ in range(4)]
def writer(st_, i):
    for j in range(25):
        st_.append({"event_id": f"w{i}-{j}", "type": "x"})
        st_.append({"event_id": "shared", "type": "x"})
th = [threading.Thread(target=writer, args=(s, i)) for i, s in enumerate(stores)]
[t.start() for t in th]; [t.join() for t in th]
ids = [e["event_id"] for e in BlobStore(blob2).events()]
results.append(ok(len(ids) == 101 and ids.count("shared") == 1 and blob2.creates == 1,
                  "four concurrent writers: 101 events, the shared one once"))

# concurrent case writes for the same case: one stored, the other told it exists
blob3 = FakeBlob()
a, b = BlobStore(blob3), BlobStore(blob3)
ev = {"type": "case", "case_key": "c", "event_id": "e1"}
a.append(ev, ws.case_check("c"))
try:
    b.append({**ev, "event_id": "e2"}, ws.case_check("c")); dup = False
except ws.CaseExists:
    dup = True
results.append(ok(dup and len(a.events()) == 1, "second import of the same case refused as already stored"))

# append limit
blob4 = FakeBlob()
s4 = BlobStore(blob4)
s4.append({"event_id": "x", "type": "x"})
blob4.blocks = BlobStore.MAX_APPENDS - 1
try:
    s4.append({"event_id": "y", "type": "x"}); full = False
except OSError as e:
    full = "full" in str(e)
results.append(ok(full, "near the 50,000-append limit: refused with a clear message"))

# partial trailing data is isolated, as in the local store
blob5 = FakeBlob()
s5 = BlobStore(blob5)
s5.append({"event_id": "p", "type": "x"})
blob5.data += b'{"event_id": "torn"'
s5.append({"event_id": "q", "type": "x"})
s6 = BlobStore(blob5)
results.append(ok([e["event_id"] for e in s6.events()] == ["p", "q"] and s6.bad_lines == 1, "torn data isolated and skipped"))

# backend selection from the environment
for k in ("TRIAGE_STORE", "TRIAGE_BLOB_ACCOUNT_URL"):
    os.environ.pop(k, None)
st_ = make_store("/tmp/nowhere/events.jsonl", hosted=True)
results.append(ok(isinstance(st_, LocalStore) and not st_.persistent and "temporary" in st_.description,
                  "default: local store, temporary when hosted"))
errs = []
for env in ({"TRIAGE_STORE": "sql"}, {"TRIAGE_STORE": "blob", "TRIAGE_BLOB_ACCOUNT_URL": "http://insecure"}):
    os.environ.update(env)
    try:
        make_store("/tmp/x", True); errs.append(False)
    except ValueError:
        errs.append(True)
    for k in env:
        os.environ.pop(k)
results.append(ok(all(errs), "unknown backend or non-https account URL refused"))
os.environ.update(TRIAGE_STORE="blob", TRIAGE_BLOB_ACCOUNT_URL="https://example.blob.core.windows.net")
bs = make_store("/tmp/x", True)
results.append(ok(isinstance(bs, BlobStore) and bs.persistent and bs.client.container_name == "procurelens"
                  and bs.client.blob_name == "events.jsonl", "blob backend built with a credential, no keys"))
for k in ("TRIAGE_STORE", "TRIAGE_BLOB_ACCOUNT_URL"):
    os.environ.pop(k)

print(f"\n{sum(results)}/{len(results)} tests passed")
sys.exit(0 if all(results) else 1)
