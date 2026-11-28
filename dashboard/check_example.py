"""Real-service check of the built-in example CSV. Writes nothing.

    TRIAGE_API_URL=http://127.0.0.1:8000 TRIAGE_API_KEY=... python -m dashboard.check_example

Runs the same path as the import page: the downloadable CSV is read, validated, planned, checked
against /model and scored by the running API in the same batches. Cases go to a list in memory,
not to any store. Exits 1 unless all seven contracts are accepted and scored with verified provenance.

It also reports whether any example buyer id brings buyer history with it (f4 is computed only when
the buyer has earlier awards in the release), and, if the frozen test-period table is present,
whether any example buyer id appears in it.
"""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dashboard import api_client, content  # noqa: E402
from dashboard import workspace as ws  # noqa: E402


def main():
    url, key = api_client.settings()
    if url is None:
        print("STOPPED: set TRIAGE_API_URL and TRIAGE_API_KEY", file=sys.stderr)
        return 1
    data = ws.example_csv(content.EXAMPLE_ROWS).encode("utf-8")
    plan = ws.plan_import(ws.read_csv(data), {})
    print(f"example CSV: {len(content.EXAMPLE_ROWS)} rows, {len(plan['items'])} ready, "
          f"{len(plan['invalid'])} invalid, {len(plan['skipped'])} skipped")
    stored = []
    res = ws.run_import(plan["items"], api_client.call, stored.append, content.EXPECTED, sleep=lambda s: None)
    print(f"scoring service: added {res['added']}, failed {res['failed']}, pending {res['pending']}"
          + (f", stopped: {res['stopped']}" if res["stopped"] else ""))
    for it in plan["items"]:
        if it.state == "failed":
            print(f"  {it.contract_ref}: refused: " + "; ".join(f"{f}: {m}" for f, m in it.errors))
    ok = res["added"] == len(content.EXAMPLE_ROWS) == len(plan["items"]) and not plan["invalid"]
    history = []
    for it in stored:
        s, prov = it.result["scores"], it.result["meta"]["provenance"]
        f4 = s.get("f4_supplier_concentration")
        has_hist = f4 is not None and not (isinstance(f4, float) and math.isnan(f4))
        history.append(has_hist)
        print(f"  {it.contract_ref:9} prioritised={str(bool(s['flag_eif'])):5} pct_eif={s['pct_eif']:.2f} "
              f"buyer history detected={'yes' if has_hist else 'no'}")
    if stored:
        prov = stored[0].result["meta"]["provenance"]
        print(f"provenance: artefact {prov['artifact_sha256'][:12]} (expected {content.EXPECTED_ARTIFACT_SHA256[:12]}), "
              f"freeze {prov['freeze_commit']}, thresholds {prov['thresholds']}")
    if any(history):
        print("WARNING: an example buyer id has buyer history in the release; choose other ids")
        ok = False
    frozen = ROOT / "results" / "final_test" / "contracts.csv.gz"
    if frozen.exists():
        import pandas as pd
        ids = set(pd.read_csv(frozen, usecols=["buyer_id"])["buyer_id"].dropna().astype("int64").astype(str))
        clash = sorted({r["buyer_id"] for r in content.EXAMPLE_ROWS} & ids)
        print(f"example buyer ids in the frozen test-period table: {len(clash)}")
        ok &= not clash
    print("RESULT: " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
