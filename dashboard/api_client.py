"""Server-side client for the scoring API. The key stays on the server; the browser never sees it.

Settings: TRIAGE_API_URL (for example http://triage-api inside Azure, or http://127.0.0.1:8000)
and TRIAGE_API_KEY. If either is missing, live scoring is simply switched off.
"""
import json
import math
import os
import urllib.error
import urllib.request

from dashboard.workspace import API_FIELDS, encode

FIELDS = API_FIELDS  # the 11 request fields of serving/schema.py
TIMEOUT = 120  # a scaled-down service can take a while to wake


def settings():
    url, key = os.environ.get("TRIAGE_API_URL", "").rstrip("/"), os.environ.get("TRIAGE_API_KEY", "")
    return (url, key) if url and key else (None, None)


def call(path, body=None):
    """Returns (status, json). Network problems come back as status 0 with a short message."""
    url, key = settings()
    if not url:
        return 0, {"detail": "live scoring is not configured"}
    data = None if body is None else encode(body)  # same bytes as the size check
    req = urllib.request.Request(url + path, data=data, method="POST" if body is not None else "GET",
                                 headers={"X-API-Key": key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except (ValueError, OSError):
            return e.code, {"detail": "unreadable error from the scoring service"}
    except ValueError:
        return 0, {"detail": "unreadable reply from the scoring service"}
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return 0, {"detail": f"scoring service unreachable ({type(e).__name__})"}


def clean(v):
    """A value as the API expects it: missing -> None, numpy numbers -> plain numbers."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    if hasattr(v, "item"):
        v = v.item()
        if isinstance(v, float) and math.isnan(v):
            return None
    return v


def payload_from_row(r):
    """One frozen contract as the API request, values exactly as stored in the bundle."""
    return {f: clean(r.get(f)) for f in FIELDS}
