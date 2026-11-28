"""Workspace storage: append-only events, one JSON object per line.

Interface (both backends):
  events()             all readable events, in write order (refreshes first)
  append(event, check) writes the event unless its event_id is already stored ("exists").
                       check(events) runs on the current events just before the write and may
                       raise to refuse it (review conflicts, cases already stored). Returns "written"
                       or "exists". Storage failures are raised as OSError, so callers can retry with
                       the same event id.
  raw()                the whole record, for export
  bad_lines            lines that could not be read (torn writes), skipped
  description          one line for the About page

LocalStore: a file on local disk, locked with flock. In the hosted demo this is temporary storage.
BlobStore: one Azure append blob. Each write is conditional on the blob's current length, so two
writers can never interleave; the one that loses re-reads, checks again and retries.
make_store() picks the backend from TRIAGE_STORE (local by default).
"""
import fcntl
import json
import os
import threading
from pathlib import Path


def _line(event):
    line = json.dumps(event, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if b"\n" in line:
        raise ValueError("event does not fit on one line")
    return line + b"\n"


class _Reader:
    """Incremental reading shared by both backends."""

    def _reset(self):
        self._offset, self._events, self._ids, self.bad_lines = 0, [], set(), 0

    def _consume(self, chunk):
        """Reads complete lines from bytes starting at self._offset; ignores a trailing partial line."""
        end = chunk.rfind(b"\n")
        if end < 0:
            return
        for line in chunk[:end].split(b"\n"):
            if not line.strip():
                continue
            try:
                e = json.loads(line)
                if not isinstance(e, dict) or "event_id" not in e:
                    raise ValueError
            except ValueError:
                self.bad_lines += 1
                continue
            if e["event_id"] in self._ids:
                continue
            self._ids.add(e["event_id"])
            self._events.append(e)
        self._offset += end + 1


class LocalStore(_Reader):
    def __init__(self, path, persistent=True):
        self.path = Path(path)
        self._lock_path = self.path.with_name(self.path.name + ".lock")
        self._mutex = threading.Lock()
        self.persistent = persistent
        self.description = ("local JSON-lines file" if persistent else
                            "temporary JSON-lines file in the container, cleared when it restarts")
        self._reset()

    def _refresh(self):
        if not self.path.exists():  # nothing written yet; the file is created on first append
            return
        size = self.path.stat().st_size
        if size < self._offset:  # file replaced: start again
            self._reset()
        if size == self._offset:
            return
        with open(self.path, "rb") as f:
            f.seek(self._offset)
            self._consume(f.read(size - self._offset))

    def events(self):
        with self._mutex:
            self._refresh()
            return list(self._events)

    def append(self, event, check=None):
        line = _line(event)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._mutex, open(self._lock_path, "a") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            try:
                self._refresh()
                if event["event_id"] in self._ids:
                    return "exists"
                if check:
                    check(list(self._events))
                with open(self.path, "ab") as f:
                    if f.tell() > 0 and not self._ends_with_newline():
                        f.write(b"\n")  # isolate a torn line left by a crash
                    f.write(line)
                    f.flush()
                    os.fsync(f.fileno())
                self._refresh()
                return "written"
            finally:
                fcntl.flock(lk, fcntl.LOCK_UN)

    def _ends_with_newline(self):
        with open(self.path, "rb") as f:
            f.seek(-1, os.SEEK_END)
            return f.read(1) == b"\n"

    def raw(self):
        return self.path.read_bytes() if self.path.exists() else b""


class BlobStore(_Reader):
    MAX_APPENDS = 50_000  # Azure limit per append blob
    RETRIES = 20

    def __init__(self, client):
        """client: an azure.storage.blob.BlobClient for the append blob (or a test double)."""
        from azure.core import MatchConditions
        from azure.core.exceptions import HttpResponseError, ResourceExistsError, ResourceNotFoundError
        self._mc, self._http, self._exists, self._missing = MatchConditions, HttpResponseError, ResourceExistsError, \
            ResourceNotFoundError
        self.client = client
        self._mutex = threading.Lock()
        self._size, self.appends, self._created = 0, 0, False
        self.persistent = True
        self.description = "Azure Blob Storage append blob (persistent)"
        self._reset()

    def _io(self, fn, *a, **k):
        """Storage calls; anything but a missing blob or a lost race becomes OSError."""
        try:
            return fn(*a, **k)
        except (self._missing, self._exists):
            raise
        except self._http as e:
            if getattr(e, "status_code", None) == 412:
                raise
            raise OSError(f"blob storage error ({getattr(e, 'status_code', '?')})") from None
        except Exception as e:  # network errors
            raise OSError(f"blob storage unreachable ({type(e).__name__})") from None

    def _refresh(self):
        try:
            props = self._io(self.client.get_blob_properties)
        except self._missing:
            self._size = 0
            return
        size = props.size
        self.appends = getattr(props, "append_blob_committed_block_count", None) or 0
        if size < self._offset:
            self._reset()
        self._size = size
        if size > self._offset:
            chunk = self._io(self.client.download_blob, offset=self._offset, length=size - self._offset).readall()
            self._consume(chunk)

    def _create(self):
        if self._created:
            return
        try:
            self._io(self.client.create_append_blob, match_condition=self._mc.IfMissing)
        except self._exists:
            pass
        except self._http as e:  # 412 from IfMissing means it exists
            if getattr(e, "status_code", None) != 412:
                raise
        self._created = True

    def events(self):
        with self._mutex:
            self._refresh()
            return list(self._events)

    def append(self, event, check=None):
        line = _line(event)
        with self._mutex:
            self._create()
            for _ in range(self.RETRIES):
                self._refresh()
                if event["event_id"] in self._ids:
                    return "exists"  # also covers a write whose reply was lost
                if check:
                    check(list(self._events))
                if self.appends >= self.MAX_APPENDS - 1:
                    raise OSError("the workspace record is full (Azure append limit); export it and start a new one")
                data = (b"\n" if self._size > self._offset else b"") + line  # isolate a partial line
                try:
                    self._io(self.client.append_block, data, length=len(data), appendpos_condition=self._size)
                except self._http as e:
                    if getattr(e, "status_code", None) == 412:
                        continue  # another writer was first: read again, check again
                    raise
                self._refresh()
                return "written"
            raise OSError("the workspace record is busy; try again")

    def raw(self):
        try:
            return self._io(self.client.download_blob).readall()
        except self._missing:
            return b""


def make_store(local_path, hosted):
    """Backend from the environment. TRIAGE_STORE=blob needs TRIAGE_BLOB_ACCOUNT_URL and a managed
    identity (or az login when run locally); no keys or connection strings are used."""
    kind = os.environ.get("TRIAGE_STORE", "local")
    if kind == "local":
        return LocalStore(local_path, persistent=not hosted)
    if kind != "blob":
        raise ValueError("TRIAGE_STORE must be local or blob")
    url = os.environ.get("TRIAGE_BLOB_ACCOUNT_URL", "")
    if not url.startswith("https://"):
        raise ValueError("TRIAGE_BLOB_ACCOUNT_URL must be the storage account's https URL")
    from azure.identity import DefaultAzureCredential
    from azure.storage.blob import BlobClient
    client = BlobClient(url, os.environ.get("TRIAGE_BLOB_CONTAINER", "procurelens"),
                        os.environ.get("TRIAGE_BLOB_NAME", "events.jsonl"),
                        credential=DefaultAzureCredential(exclude_interactive_browser_credential=True))
    return BlobStore(client)
