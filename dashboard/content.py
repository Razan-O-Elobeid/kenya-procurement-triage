"""Fixed wording and frozen research figures for ProcureLens.

Every figure here is copied from a committed record and names its source. Nothing is computed.
"""

# vocabularies the scoring API accepts (src/constants.py METHOD_LEVEL; fitted category encoder).
# The API checks them again; these only fill the form's choices.
METHODS = ["open", "selective", "AlternativeSelection", "communityparticipartion", "direct", "SpeciallyPermitted"]
CATEGORIES = ["goods", "services", "works"]

# the frozen serving artefact (models/serving_bundle.json); the service must report exactly this
EXPECTED_ARTIFACT_SHA256 = "2082c9f82531e44e04fa75ae43db9e275c783762c7992c2c6c20f12d1361cb87"
# frozen thresholds, as recorded in models/serving_bundle.json (parity gate G2)
EXPECTED_THRESHOLDS = {"eif": 0.5439721468420403, "if": 0.5637224653931433}
EXPECTED = {"artifact_sha256": EXPECTED_ARTIFACT_SHA256, "thresholds": EXPECTED_THRESHOLDS}

HISTORY_NOTE = ("Historical procurement data runs to August 2026. Contracts you add are scored against it but do "
                "not update it.")

PERCENTILE_NOTE = ("The percentage shows how unusual this contract is compared with reference contracts. It is not a "
                   "probability of wrongdoing.")

DISPLAY_SETTING = ("The research pages are hidden by a display setting (TRIAGE_MODE), not protected. It is not "
                   "access control or data isolation: anyone who runs the application can turn them on.")

HELP = """
**What ProcureLens does.** It puts contracts in order so you can decide what to review first. It does
not decide whether anything is wrong. Every decision is yours.

**Prioritised.** A contract is prioritised when the model finds it more unusual than its review
threshold. "More unusual than 97%" means that 97% of the reference contracts looked less unusual. It
is not a probability of wrongdoing, and an unusual contract may be entirely legitimate.

**Reference contracts and historical data.**
- The reference contracts are Kenyan public awards from 2018 to 2023. The model, its threshold and the
  percentages were set on them and never change.
- Buyer and supplier history (for example, a supplier's share of a buyer's earlier awards) comes from
  the published records, which run to August 2026.
- Contracts you add are scored against this data but never update it.
- Recent contracts tend to look less unusual than older ones, so fewer than 5% may be prioritised.

**Screening checks.** Simple rules on the record, such as a direct award or signing before the tender
closed. They are separate from the model. Each comes with a suggested next step.

**Using the results.** Check the source record first: in a manual review of highly ranked records,
about half were coded as likely data errors. Do not share results as accusations. Reviewer names are
self-declared.

**Storage.** If the queue shows a temporary-storage notice, records are cleared when the service
restarts or is updated. Export them to keep a copy.
"""

QUEUE_GUIDE = """
**Prioritised** contracts are above the model's review threshold. The percentage shows how unusual a
contract is compared with reference contracts; it is not a probability of wrongdoing.

**Indicators** are simple screening checks, separate from the model. Open a contract for a suggested
next step. See Help & About for more.
"""

DISCLAIMER = "Ranks contracts for review. A prioritised contract is not a finding of wrongdoing."

# fictional contracts for trying the import; no real buyer, supplier or OCID.
# Buyer ids are numeric because the pipeline requires it. dashboard/check_example.py checks on the
# real service that these ids bring no buyer history with them.
EXAMPLE_ROWS = [
    {"contract_ref": "EX-001", "ocid": "ocds-example-0001", "buyer_id": "900000001", "buyer_name": "Example County Government",
     "supplier_name": "Example Office Supplies Ltd", "value_amount": "1250000", "value_currency": "KES",
     "tender_mainProcurementCategory": "goods", "tender_procurementMethod": "open", "status": "active",
     "tender_tenderPeriod_endDate": "2025-03-14", "dateSigned": "2025-04-02"},
    {"contract_ref": "EX-002", "ocid": "ocds-example-0002", "buyer_id": "900000001", "buyer_name": "Example County Government",
     "supplier_name": "Example Builders Ltd", "value_amount": "48000000", "value_currency": "KES",
     "tender_mainProcurementCategory": "works", "tender_procurementMethod": "direct", "status": "active",
     "tender_tenderPeriod_endDate": "2025-05-02", "dateSigned": "2025-05-03"},
    {"contract_ref": "EX-003", "ocid": "ocds-example-0003", "buyer_id": "900000002", "buyer_name": "Example Water Agency",
     "supplier_name": "Example Consulting Ltd", "value_amount": "3400000", "value_currency": "KES",
     "tender_mainProcurementCategory": "services", "tender_procurementMethod": "open", "status": "active",
     "tender_tenderPeriod_endDate": "2025-06-30", "dateSigned": "2025-06-10"},
    {"contract_ref": "EX-004", "ocid": "ocds-example-0004", "buyer_id": "900000002", "buyer_name": "Example Water Agency",
     "supplier_name": "", "value_amount": "760000", "value_currency": "KES",
     "tender_mainProcurementCategory": "goods", "tender_procurementMethod": "selective", "status": "",
     "tender_tenderPeriod_endDate": "2025-07-15", "dateSigned": ""},
    {"contract_ref": "EX-005", "ocid": "ocds-example-0005", "buyer_id": "900000003", "buyer_name": "Example Teaching Hospital",
     "supplier_name": "[empty]", "value_amount": "0", "value_currency": "KES",
     "tender_mainProcurementCategory": "goods", "tender_procurementMethod": "open", "status": "terminated",
     "tender_tenderPeriod_endDate": "2025-08-01", "dateSigned": "2025-08-20"},
    {"contract_ref": "EX-006-A", "ocid": "ocds-example-0006", "buyer_id": "900000003",
     "buyer_name": "Example Teaching Hospital", "supplier_name": "Example Medical Ltd", "value_amount": "910000",
     "value_currency": "KES", "tender_mainProcurementCategory": "goods", "tender_procurementMethod": "open",
     "status": "active", "tender_tenderPeriod_endDate": "2025-09-10", "dateSigned": "2025-09-25"},
    {"contract_ref": "EX-006-B", "ocid": "ocds-example-0006", "buyer_id": "900000003",
     "buyer_name": "Example Teaching Hospital", "supplier_name": "Example Medical Ltd", "value_amount": "910000",
     "value_currency": "KES", "tender_mainProcurementCategory": "goods", "tender_procurementMethod": "open",
     "status": "active", "tender_tenderPeriod_endDate": "2025-09-10", "dateSigned": "2025-09-25"},
]
EXAMPLE_NOTE = "Seven fictional contracts for trying the import."

FIELD_GUIDE = [
    ("contract_ref", "optional", "Your own reference for this award, for example a file or case number. Keeps "
                                 "two awards with identical details apart. Not sent to the model."),
    ("ocid", "optional", "Open Contracting ID of the procurement process, as published. One OCID can hold "
                         "several awards. Not used for scoring; helps tell awards apart."),
    ("buyer_id", "required", "The buyer's numeric identifier in the PPRA release: digits only, for example "
                             "1024. The model reads it as a number, so leading zeros are ignored (0042 is buyer "
                             "42). Earlier awards by this buyer form the history used by f4 and f5."),
    ("buyer_name", "required", "Buyer name as published."),
    ("supplier_name", "optional", "Leave empty if not reported. Write [empty] for a supplier reported as empty "
                                  "text. Spaces are kept exactly. The model treats these three cases differently."),
    ("value_amount", "required", "Award value, 0 or more, no commas, for example 1250000."),
    ("value_currency", "optional", "Not used for scoring; helps tell awards apart."),
    ("tender_mainProcurementCategory", "optional", "goods, services or works; empty if not reported."),
    ("tender_procurementMethod", "required", "open, selective, AlternativeSelection, "
                                             "communityparticipartion, direct or SpeciallyPermitted."),
    ("status", "optional", "Contract status as published, for example active or terminated."),
    ("tender_tenderPeriod_endDate", "required", "Tender closing date, ISO format, from 2018-01-01."),
    ("dateSigned", "optional", "Signing date, ISO format; empty if not reported."),
]

IMPORT_RULES = """
- One contract per row, at most 500 rows and 1 MB per file, UTF-8 CSV.
- Column names must match the template. Unknown columns are refused, so nothing is silently ignored.
- An empty cell means *not reported*. `[empty]` means text that was reported but is empty. Other text is
  sent exactly as written, spaces included.
- Contracts are sent to the scoring service in groups of at most 20. If the import stops part way,
  import the same file again: contracts already added are skipped, not duplicated.
- A row is a duplicate only if its scoring details, OCID, currency and `contract_ref` all match. Rows with
  identical scoring details but a different OCID, currency or `contract_ref` become separate cases, with a
  warning. Add a `contract_ref` when two different awards share every detail.
"""

# final held-out evaluation, 19 Nov 2026 (model_evaluation/MODELS_AND_EVALUATION_SPRINT_SUMMARY.md)
SOURCE = "model_evaluation/MODELS_AND_EVALUATION_SPRINT_SUMMARY.md, final held-out evaluation (19 Nov 2026)"
# research comparison: each model flags the top 5% of test contracts (test-period 95th percentile)
EQUAL_BUDGET = [
    {"Measure": "Contracts flagged", "IF (comparison)": "5% of the test period", "EIF (deployed)": "5% of the test period"},
    {"Measure": "Synthetic recall, value x 50", "IF (comparison)": "0.209", "EIF (deployed)": "0.213"},
    {"Measure": "Synthetic recall, signing 200 days early", "IF (comparison)": "0.677", "EIF (deployed)": "0.678"},
    {"Measure": "Synthetic recall, value x 5", "IF (comparison)": "0.056", "EIF (deployed)": "0.055"},
    {"Measure": "Primary synthetic recall (mean of the first two)", "IF (comparison)": "0.443",
     "EIF (deployed)": "0.446"},
]
# operational flagging: the frozen training thresholds, as the service applies them
OPERATIONAL = [
    {"Measure": "Contracts flagged (of 36,399)", "IF (comparison)": "1,131 (3.1%)", "EIF (deployed)": "1,295 (3.6%)"},
    {"Measure": "Synthetic recall, value x 50", "IF (comparison)": "0.129", "EIF (deployed)": "0.201"},
    {"Measure": "Synthetic recall, signing 200 days early", "IF (comparison)": "0.492", "EIF (deployed)": "0.476"},
    {"Measure": "Synthetic recall, value x 5", "IF (comparison)": "0.043", "EIF (deployed)": "0.050"},
    {"Measure": "Primary synthetic recall", "IF (comparison)": "0.311", "EIF (deployed)": "0.338"},
]
VALIDATION = [
    {"Measure": "Seed stability", "IF (comparison)": "0.9916", "EIF (deployed)": "0.9893"},
    {"Measure": "Primary synthetic recall", "IF (comparison)": "0.480", "EIF (deployed)": "0.516"},
]
COMPARISON_TEXT = """
**Why EIF is deployed.** Under the protocol committed before any new model ran, EIF ranked above
the Phase 2 Isolation Forest on the 2018 to 2023 validation folds (primary synthetic recall 0.516
against 0.480) and met both deployment targets. It was frozen on 19 Nov 2026.

**Two ways of comparing on the held-out period (2024 to Aug 2026).**

- *Equal review budget (research comparison).* Each model flags its own top 5% of test contracts,
  using the test period's 95th percentile. This compares ranking quality at the same budget and
  matches how validation was done. Here the two models are practically tied: primary recall 0.446
  against 0.443, inside the pre-set 0.02 tie margin. The validation advantage did not replicate.
  This is reported as an unfavourable result; it changed no decision.
- *Operational flagging.* The service applies each model's frozen training threshold (the 95th
  percentile of 2018 to 2023 scores). Test-period scores are lower than training scores, so fewer
  than 5% are flagged: EIF 3.6% and IF 3.1%. No threshold was recalibrated. EIF's higher recall at
  these thresholds partly reflects its larger review set, and the two effects were not separated.

**Reading these figures.** Synthetic recall measures how often a model flags artificially distorted
copies of real contracts. It measures sensitivity, not corruption detection. Each recall figure has a
sampling error of roughly 0.015 to 0.017; that does not test whether the paired EIF and IF difference
is significant, and no such test was run. Value inflation (value x 5) is detected at about chance
level by both models. The comparison was not fully blind: the IF's test results were already known
from Phase 2.

**Why both models are shown.** Their overall rankings agree closely, but their flagged sets differ,
so the choice of model changes which contracts an auditor sees first.
"""

ABOUT = """
**Purpose.** ProcureLens orders Kenyan public contracts so that auditors can decide what to examine
first. It ranks for review. It does not detect, prove or label corruption.

**How a contract is scored.** The scoring service applies the frozen Extended Isolation Forest
(deployed) and Isolation Forest (comparison), with preprocessing and thresholds fitted on 2018 to
2023 awards. A contract is *prioritised* when its score is above the deployed model's threshold
(the 95th percentile of training scores). Nothing is retrained or recalibrated.

**Two kinds of history.** *Fitted references* come from 2018 to 2023 training awards only: the
models, the preprocessing, the thresholds, the percentile references for f3 and f5, and the value
percentiles. *Serving history* is what f4 (supplier share) and f5 (digit pattern) look up for each
contract: the buyer's awards in the published release with strictly earlier tender closing dates,
which includes earlier 2024 to 2026 awards where they exist. The buyer and category medians shown on
historical case pages are descriptive and use training awards only. The release ends in August 2026;
contracts imported here are scored against it but never added to it.

**Data.** Kenya Public Procurement Regulatory Authority records, published through the Open
Contracting Data Registry (publication 147) in the Open Contracting Data Standard. The registry
lists no explicit licence, and permission for independent hosting or redistribution has not been
verified. Use here is limited to course work and authorised evaluators. The application does not
import PPRA data automatically and makes no claim about data freshness.

**Explanations.** Validated SHAP attributions exist only for the frozen historical cases. Live
scores come with the indicator scorecard, not attributions.

**Responsible use.** In a manual review of 91 top-ranked validation records, 44 were coded as likely
data errors and 47 as unexplained. These are provisional codes, not confirmed errors or findings.
Check the source record first. Every review decision is made by a person; the application never clears or escalates a
contract on its own. Do not share scores as accusations.

**Storage.** Contracts and reviews in the review queue are append-only events, one JSON object per line. In the
hosted demo they are kept in temporary storage unless persistent storage is configured; see the
storage line below.

**Documentation.** The repository README describes the data, methods, evaluation and system in
full. Evaluation records are in `model_evaluation/`; the scoring service is in `serving/`.
"""

WORKSPACE_LIMITS = """
- Scores are relative to 2018 to 2023 contracts. Drift lowers recent scores, so fewer than 5% of new
  contracts may be prioritised.
- Live results have no SHAP attributions. Use the indicators and the source record.
- Reviewer names are self-declared behind a shared passphrase.
"""
