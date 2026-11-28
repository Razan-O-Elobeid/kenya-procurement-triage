"""Plain-language screening indicators, read from the frozen columns. Nothing here is computed anew.

The yes/no flags are used as short tags in the queue. The graded indicators (f3, f4, f5) are only
described in words on the contract and live pages, because the project never set cut-offs for them.
"""
import pandas as pd

# yes/no indicators: column -> (short tag for the queue, sentence for the contract page)
FLAGS = {
    "f1_direct_award": ("Direct award", "Direct or specially permitted award (f1)."),
    "is_signed_pre_closure": ("Signed before close", "Signed before the tender closed."),
    "zero_value_award": ("Zero value", "Zero-value award."),
    "above_p99": ("Very high value", "Value above the training 99th percentile."),
    "below_p1": ("Very low value", "Value below the training 1st percentile."),
    "is_terminated": ("Terminated", "Contract terminated."),
    "supplier_missing": ("Supplier missing", "Supplier name missing."),
    "signing_date_missing": ("Signing date missing", "Signing date missing."),
}

# suggested next step for each yes/no flag; fixed wording, never derived from the score
ACTIONS = {
    "f1_direct_award": "Confirm the justification for direct procurement.",
    "is_signed_pre_closure": "Compare the signing date with the tender notice.",
    "zero_value_award": "Check whether the award value was recorded correctly.",
    "above_p99": "Compare the value with similar contracts from this buyer.",
    "below_p1": "Check whether the value was recorded correctly.",
    "is_terminated": "Check why the contract ended.",
    "supplier_missing": "Find the supplier in the source record.",
    "signing_date_missing": "Find the signing date in the source record.",
}


def checks(r):
    """(tag, suggested action) for every flag that fired, in FLAGS order."""
    return [(tag, ACTIONS[col]) for col, (tag, _) in FLAGS.items() if _on(r, col)]


GUIDE = """
**How to read this list.** The model ranks every contract by how unusual it looks next to the
2018 to 2023 contracts. Contracts above the frozen cut-off are marked *prioritised for review*.
A high rank is a reason to look, not evidence of wrongdoing.

**Indicators** are simple checks on the published record. They tell you where to start:

- **Direct award**: awarded without open competition.
- **Signed before close**: the signing date is earlier than the tender closing date.
- **Zero value / very high value / very low value**: the award value is zero, or outside the range
  seen in 99% of training contracts.
- **Terminated**: the published status is terminated.
- **Supplier missing / signing date missing**: the record is incomplete.

The contract page adds three graded checks (decision speed, supplier share of the buyer's earlier
awards, and the buyer's digit pattern), the historical comparison and, where available, the inputs
that moved the model's score. In a manual review of top-ranked validation records, about half were
coded as likely data errors (not confirmed), so checking the source record is often the first step.
"""


def _on(r, col):
    v = r.get(col)
    return pd.notna(v) and int(v) == 1


def tags(r):
    """Short tags for the yes/no indicators that fired."""
    return [tag for col, (tag, _) in FLAGS.items() if _on(r, col)]


def _date(v):
    d = pd.to_datetime(v, utc=True, errors="coerce") if v is not None else pd.NaT
    return None if pd.isna(d) else d


def _days_text(d):
    d = int(d)
    if d == 0:
        return "Signed on the day the tender closed."
    n = abs(d)
    return f"Signed {n} day{'s' if n != 1 else ''} {'after' if d > 0 else 'before'} the tender closed."


def chronology(r):
    """Signing relative to tender close, from the original dates where present, plus any disagreement
    between those dates and the recorded indicators. Nothing is corrected, only reported."""
    closing, signed = _date(r.get("tender_tenderPeriod_endDate")), _date(r.get("dateSigned"))
    days, flag = r.get("days_to_signing"), r.get("is_signed_pre_closure")
    from_dates = (signed - closing).days if closing is not None and signed is not None else None
    shown = from_dates if from_dates is not None else (days if pd.notna(days) else None)
    text = None if shown is None else _days_text(shown)
    issues = []
    if from_dates is not None and pd.notna(days) and int(days) != from_dates:
        issues.append(f"the recorded days to signing ({int(days)}) differ from the dates ({from_dates})")
    if pd.notna(flag) and shown is not None and (int(flag) == 1) != (shown < 0):
        issues.append("the signed-before-close flag does not match the dates")
    note = ("Recorded information is inconsistent: " + "; ".join(issues) + ". Check the source record; "
            "nothing has been corrected.") if issues else None
    return text, note


def sentences(r, plain=False):
    """The contract-page scorecard: graded indicators in words, then the yes/no ones.
    plain=True is for the review pages: no indicator codes, and the yes/no flags are left out because
    the screening checks already list them."""
    out = []
    if _on(r, "f1_direct_award") and not plain:
        out.append(FLAGS["f1_direct_award"][1])
    when, note = chronology(r)
    if when:
        out.append(when)
    f3, f4, f5 = r.get("f3_decision_period"), r.get("f4_supplier_concentration"), r.get("f5_benford_deviation")
    if pd.notna(f3):
        out.append(f"Time from tender close to signing: shorter than in {f3:.0%} of reference contracts." if plain else
                   f"Decision period (f3): {f3:.2f}; quicker than {f3:.0%} of training contracts.")
    if pd.notna(f4):
        out.append(f"This supplier won {f4:.0%} of the buyer's earlier award value." if plain else
                   f"Supplier concentration (f4): this supplier won {f4:.0%} of the buyer's earlier award value.")
    if pd.notna(f5):
        out.append(f"The digit pattern of the buyer's earlier award values is more unusual than for {f5:.0%} of "
                   "reference buyers." if plain else
                   f"Digit pattern (f5): the buyer's earlier awards deviate from Benford more than {f5:.0%} of "
                   "training buyers.")
    if not plain:
        for col, (_, text) in FLAGS.items():
            if col != "f1_direct_award" and _on(r, col):
                out.append(text)
    if note:
        out.append(note)
    return out
