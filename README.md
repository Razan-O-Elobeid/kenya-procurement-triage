# An Explainable Risk-Triage System for Public Procurement Oversight in Kenya

**ProcureLens** ranks awarded Kenyan public contracts for human review and presents them to procurement oversight staff as a prioritised review queue, with the reasons for each flag. It addresses UN Sustainable Development Goal 16 (Peace, Justice and Strong Institutions), targets 16.5 and 16.6.

**What this system is not.** It ranks contracts for review. It does not detect, prove or label corruption, and no score is a finding against any buyer or supplier. It is a research prototype, not a production or government-endorsed service.

**Status.** The research is complete and frozen. The selected model is served by an authenticated scoring API and used by the ProcureLens review dashboard, both deployed on Azure.

**Technical Report:** [ProcureLens: An Explainable AI System for Public Procurement Risk Triage in Kenya (PDF)](docs/Final_report.pdf)

## Live Demonstration

| | |
| --- | --- |
| Hosted dashboard | <https://procurelens.proudisland-20e9bbef.francecentral.azurecontainerapps.io/> |
| Hosting | Azure Container Apps, France Central |
| Access | Credential-protected. The passphrase is shared privately with authorised users and is not published in this repository. |
| Default view | Auditor mode: review queue, CSV import, live scoring, screening checks and persistent review history. A research view (historical rankings, precomputed SHAP explanations, model comparison) is enabled by the administrator. |
| Scoring API | Also hosted on Azure and protected by an API key. Its address and key are shared privately with authorised clients. |

The hosted dashboard is separate from the local reproduction environment. Local addresses in [How to Reproduce](#how-to-reproduce), such as `http://127.0.0.1:8000` and `http://127.0.0.1:8501`, work only on your own machine, after you have started the API or the dashboard there.

<p align="center">
  <img src="docs/images/procurelens_contract_ex002.png" alt="ProcureLens contract page in auditor mode for the fictional contract EX-002" width="900">
</p>
<p align="center"><em>ProcureLens on Azure, auditor mode: fictional contract EX-002 with its review priority, rule-based screening checks and suggested step.</em></p>

## Contents

1. [Live Demonstration](#live-demonstration)
2. [Problem Statement and Motivation](#problem-statement-and-motivation)
3. [At a Glance](#at-a-glance)
   - [Key Results](#key-results)
   - [Design Alternatives, Experiments and Outcomes](#design-alternatives-experiments-and-outcomes)
4. [Task Type and Target](#task-type-and-target)
5. [Data Provenance and Responsible Use](#data-provenance-and-responsible-use)
6. **Phase 1: Data Audit and Preprocessing Strategy**
   - [Data Overview](#phase-1-data-overview)
   - [Preprocessing Strategy](#phase-1-preprocessing-strategy)
   - [Decision Log](#phase-1-decision-log)
   - [Strategy Tracking](#phase-1-strategy-tracking)
7. **Phase 2: Implementation and Validation**
   - [Overview](#phase-2-overview)
   - [Data and Split](#phase-2-data-and-split)
   - [Missingness](#phase-2-missingness)
   - [Indicators and the Risk Score](#phase-2-indicators-and-the-risk-score)
   - [Supplier Entity Resolution](#phase-2-supplier-entity-resolution)
   - [Single Bidding (f6)](#phase-2-single-bidding-f6)
   - [Outliers](#phase-2-outliers)
   - [Multicollinearity](#phase-2-multicollinearity)
   - [Feature-to-Target Association](#phase-2-feature-to-target-association)
   - [Transformations and the Pipeline](#phase-2-transformations-and-the-pipeline)
   - [Dimensionality](#phase-2-dimensionality)
   - [Model Tuning and Validation](#phase-2-model-tuning-and-validation)
   - [Decision Log](#phase-2-decision-log)
   - [Limitations and Planned Work](#phase-2-limitations-and-planned-work)
8. **Model Evaluation and Selection**
   - [Protocol](#model-evaluation-protocol)
   - [Selection and Freeze](#model-selection-and-freeze)
   - [Final Held-Out Evaluation](#final-held-out-evaluation)
   - [Robustness, Drift and Error Analysis](#robustness-drift-and-error-analysis)
   - [Explanations](#explanations)
9. **System**
   - [Architecture](#system-architecture)
   - [Data Integrity Check: Contract Identity](#data-integrity-check-contract-identity)
   - [Serving the Frozen Model](#serving-the-frozen-model)
   - [Scoring API](#scoring-api)
   - [Docker Image and Latency](#docker-image-and-latency)
   - [Auditor Dashboard](#auditor-dashboard)
   - [Deployment](#deployment)
10. [Limitations and Future Work](#limitations-and-future-work)
11. [Repository Structure](#repository-structure)
12. [How to Reproduce](#how-to-reproduce)
13. [References](#references)

---

## Problem Statement and Motivation

**Why it matters.** Public procurement is one of the main channels through which public money is spent, and one of the main channels through which it can be diverted. UNCTAD's *Economic Development in Africa Report 2020* cites an estimate that Africa loses about US$148 billion to corruption every year, a figure it attributes to the African Development Bank (2015) [19]. This is a historical published estimate for corruption as a whole. It is not a current measurement, it is not specific to procurement, and it is not an amount that this system could detect or recover.

**The oversight problem.** Kenya publishes its procurement records through the Public Procurement Regulatory Authority (PPRA) in the Open Contracting Data Standard: about 260,000 tender records and 109,163 awards in the release used here, covering national government and all 47 counties. Oversight bodies review contracts by hand and can inspect only a fraction of them. Access to records is no longer the constraint. The constraint is deciding which records deserve attention first.

**Intended users.** Procurement analysts and investigators at oversight bodies such as the Ethics and Anti-Corruption Commission (EACC) and the PPRA, and civil-society procurement monitors.

**Why risk triage.** A reviewer's time is the scarce resource. ProcureLens ranks contracts so that a fixed review budget is spent first on the records that look most unusual, and it shows the reasons behind each flag so a reviewer can decide quickly what to check.

**Review prioritisation, not corruption detection.** Red-flag indicators are proxies for risk. They fire on legitimate contracts as well as irregular ones, and the anomaly models surface data errors as readily as procurement risk. A high score means "look at this first". It does not mean "this is corrupt", and every decision stays with a human reviewer.

---

## At a Glance

| Item | Value |
| --- | --- |
| Data | Kenya PPRA OCDS release, publication 147 [1], July 2018 to August 2026; 109,163 awards after merging, of which 108,984 have a tender closing date in the study window and are scored |
| Split | By tender closing date: training 2018 to 2023 (72,585 contracts); held-out test 2024 to August 2026 (36,399) |
| Task | Unsupervised risk ranking; the dataset used contains no verified corruption labels |
| Deployed model | Extended Isolation Forest (EIF) [13], via `isotree` [15]: 400 trees, sample size 256, `ndim` 2, seed 0 |
| Comparison model | Isolation Forest (IF) [7]: 400 trees, `max_samples` 256, seed 0 (the Phase 2 baseline) |
| Scorecard | R(c), the itemised red-flag score, shown alongside the ranking |
| Flagging rule | 95th percentile of each model's training-period scores, fixed before the test period was scored |
| Held-out result | EIF and IF practically tied: primary synthetic recall 0.446 against 0.443 |
| Explanations | Validated SHAP attributions [14], computed offline for every flagged test contract of both models |
| Serving | FastAPI scoring API in Docker with schema checks; one contract: server p50 247.1 ms on Azure (0.5 vCPU, 1 GiB) |
| Cloud | Azure Container Apps: scoring API and dashboard, private registry, managed identities, Blob Storage workspace; 70/70 parity checks against the frozen results |
| Interface | ProcureLens (Streamlit): auditor mode by default, research mode switched on by the administrator |
| Tests | 339/339 checks in a fresh clean clone and environment (nine test files) |

### Key Results

All figures are taken from the committed evaluation records (`model_evaluation/MODEL_SELECTION_FREEZE.md`, `model_evaluation/MODELS_AND_EVALUATION_SPRINT_SUMMARY.md`) and the benchmark files. **Synthetic recall** is the share of injected distortions that reach a 5% review budget. It measures sensitivity to known distortions. It is not precision at k (which needs labels for the flagged contracts), not classification accuracy and not corruption-detection accuracy. Chance level is 0.05.

| Result | Value |
| --- | --- |
| Validation, primary recall (fold means, 2018 to 2023) | EIF 0.516, IF 0.480, RRF 0.434, naive red-flag count 0.412, R(c) 0.144 |
| Held-out, primary recall at an equal 5% budget | EIF 0.446, IF 0.443, RRF 0.418: EIF and IF practically tied |
| Held-out, flagged at the frozen training thresholds | EIF 1,295 (3.6%), IF 1,131 (3.1%) of 36,399 |
| Hardest distortion (value x 5) | near chance for every model (0.055 to 0.061 at the test) |
| IF ranking stability | bootstrap Spearman 0.993, top-5% Jaccard 0.871 |
| Entity resolution (214 labelled pairs) | precision 0.989, recall 0.690 |
| Explanations | SHAP additivity error 3.5e-8 (IF) and 2.9e-15 (EIF) on every flagged test contract |
| Cloud latency, one contract (Azure, 0.5 vCPU) | server p50 247.1 ms, client p50 717.6 ms, 0 failures in 100 |
| Cloud parity | 70/70 contracts match the frozen results |

<p align="center">
  <img src="docs/images/recall_validation_test.png" alt="Synthetic injection recall by distortion type for IF, EIF and RRF, validation and held-out test" width="820">
</p>
<p align="center"><em>Synthetic injection recall at a 5% review budget: (a) validation fold means, (b) held-out test at the test 95th percentile. Drawn from the reported aggregate results; the dashed line is chance (0.05).</em></p>

### Design Alternatives, Experiments and Outcomes

Design alternatives were tested under rules committed before the relevant experiments. Failed alternatives are reported alongside adopted ones.

| Design option | What was done | Outcome |
| --- | --- | --- |
| Validate supplier entity resolution | Development sample, a held-out sample, then 160 more pairs labelled blind | Option A adopted; recall revised from 0.895 to 0.690 on 214 pairs |
| Benford coverage for small buyers | Buyer-group fallback (at least 10 awards) | Adopted; f5 coverage 62.6% to 92.9% |
| Synthetic anomaly injection | Value x 50, date, value x 5 copies | Adopted as the core of the evaluation protocol |
| Explicit pre-closure signal | `is_signed_pre_closure` flag | Adopted |
| Extended Isolation Forest | 18-setting grid plus `ndim` 1 control | Selected and deployed (400 / 256 / `ndim` 2) |
| Rank fusion (RRF) [16] | R(c), IF and EIF, k = 60 | Not selected: date recall 0.089 below the baseline |
| Buyer- or category-relative value input | Pre-registered adoption rule | Not adopted (value x 5 gain below 0.02)* |
| f4 as a percentile within R(c) | Pre-registered adoption rule | Not adopted (coverage bias reversed)* |
| R(c) as the ranking | 200 random weightings | Kept as an itemised scorecard only (top-5% Jaccard 0.384) |
| SHAP explanations, scorecard, audit trail | Validated SHAP, itemised scorecard, provenance and append-only reviews | Adopted |
| Autoencoder, Deep SVDD, buyer-supplier graph | Considered and pre-registered | Not evaluated within the project's scope |
| Clip-only days, PCA reconstruction control | Listed as sensitivity analyses | Deferred; not evaluated |
| Bulk validation of single bidding (f6) | 50-process manual check in Phase 2 | Not completed: 15 verifiable processes, below the pre-set minimum of 30; f6 kept out of R(c) |
| Screening against external watchlists | World Bank Debarred Firms, Kenya Gazette, OpenSanctions, considered in Phase 1 | Not implemented |

\* Numerical effects for these two variants are given in [Robustness, Drift and Error Analysis](#robustness-drift-and-error-analysis).

---

## Task Type and Target

**Unsupervised risk ranking.** The release used in this project contains no verified corruption labels, and no labelled Kenyan dataset was available to the project. Framing the task as supervised classification or regression would require inventing labels, which would make any reported accuracy meaningless.

**Unit and cost.** The scoring unit is the awarded contract, because that is what an auditor reviews. The cost that matters is reviewer time. Two budgets are used and kept apart. For the **research comparison**, every model flags the same share, the 5% of contracts it ranks highest in the period being evaluated, so models are compared at an equal review budget. For **operational flagging**, the service applies each model's frozen threshold, the 95th percentile of its training-period scores; because scores drift, this flagged 3.6% (EIF) and 3.1% (IF) of the held-out contracts rather than 5%. Without labels, the relative cost of a missed irregular contract and of an unnecessary review cannot be measured. The 5% level is a design choice, not an optimised trade-off.

**Original design.** Phase 1 defined the target $`Y`$ as a composite risk score built from red-flag indicators, following the Corruption Risk Index (CRI) methodology [3, 4]. Each indicator $`f_k`$ lies in $`[0, 1]`$, and the score averages the indicators available for each contract:

```math
R(c) = \frac{\sum_{k \in A(c)} w_k \, f_k(c)}{\sum_{k \in A(c)} w_k}
```

where $`A(c)`$ is the set of indicators computable for contract $`c`$. Equal weights are the default.

- **Sample size ($`N`$):** 277,325 merged rows; the 109,163 awarded contracts form the scoring unit
- **Feature count ($`P`$):** 23 raw columns in the merged working table
- **Target ($`Y`$):** $`R(c) \in [0, 1]`$, the average of the available red-flag indicators

Two components were planned: R(c) as the primary, literature-grounded ranking, and an Isolation Forest [7] to find contracts that are unusual in the combination of their features even where no single flag is extreme.

**What was finally deployed.** Model evaluation changed the roles. The **Extended Isolation Forest** produces the review ranking, and the Isolation Forest is kept as a comparison model. R(c) is shown as an **itemised red-flag scorecard**, not as the ranking, because its top 5% changes considerably under different indicator weights (see [Model Evaluation Protocol](#model-evaluation-protocol)).

---

## Data Provenance and Responsible Use

### Source and Access

- **Source:** Kenya Public Procurement Regulatory Authority (PPRA), published through the Open Contracting Partnership Data Registry, publication 147 [1], in the Open Contracting Data Standard 1.1 [2].
- **What the repository holds:** code, documentation, aggregate results, figures and 14 small sampling and hand-labelled files in `data/labels/`. It does not hold the raw release, the processed tables, the full ranked contract lists or the fitted model artefacts. Each user downloads the release from the registry (see [How to Reproduce](#how-to-reproduce)).

### Data Governance

This is the single governance statement for the repository. Other documents refer to it.

- **Licence and permission.** The registry lists no explicit licence. Phase 1 recorded the data as open government data under Executive Order No. 2 of 2018. Permission from the publisher for hosting or redistributing the release, or information derived from it, has **not** been verified.
- **Repository visibility.** The repository is public by the owner's decision. The labelled research files in `data/labels/` are kept because the reported entity-resolution, single-bidding and face-validity results depend on them. Ten of the fourteen files contain fields copied from the public release, such as OCIDs, tender titles, buyer and supplier names, values and dates (see [Repository Structure](#repository-structure)). The saved outputs of the Phase 2 notebook contain a few similar records.
- **What these facts do not establish.** The repository's visibility, the public availability of the source data and the credential protection of the hosted service are not permission from the publisher.
- **Hosted service.** The dashboard bundle and the serving artefact, both derived from the release, are held in a private registry and served only behind credentials.
- **Requests.** A request from the publisher or an affected party to remove a record or derived file would be assessed. Removal from the current version of the repository is possible; copies in earlier Git history would need separate handling, because the history is not rewritten as a matter of course.
- **Explanation image.** The historical SHAP figure in [Explanations](#explanations) shows the model's attributions for one real record, with visible identifying details removed.

### Responsible Use

- **Review priority, not wrongdoing.** Red-flag indicators fire on legitimate contracts as well as irregular ones. A high score means a contract deserves a human look first.
- **Data errors rank high.** In the face-validity review, 44 of 91 top-ranked records were provisionally classified as likely data errors. The system is as useful for finding data-quality problems as for finding risk.
- **Provisional classifications are not findings.** The face-validity codes in `data/labels/` are the owner's provisional manual classifications. They are not findings of wrongdoing, confirmed errors or corruption labels.
- **Named entities.** Buyers and suppliers in the release are real, named organisations. Scores and flags must not be published or shared as accusations.
- **Human decision.** Every case status in the dashboard is set by a reviewer. The system does not escalate or clear a contract on its own.
- **Historical reference.** The model, preprocessing and thresholds were fitted on 2018 to 2023. Scores for new contracts are relative to that period. The system does not import PPRA data automatically, does not monitor procurement continuously and makes no claim about data freshness.

---

## Phase 1: Data Overview

Everything in this section describes the **raw data, before any preprocessing**. The figures and numbers are reproduced by `phase1_strategy/data_overview.py`.

### Source

- **Publisher:** Kenya PPRA, via the Open Contracting Partnership Data Registry, publication 147 [1]: <https://data.open-contracting.org/en/publication/147>
- **Standard:** Open Contracting Data Standard (OCDS) 1.1 [2]
- **Format:** one archive, `kenya_ppra_full.csv.tar.gz` (about 55 MB), containing five linked CSV files
- **Coverage:** July 2018 to August 2026
- **Licence:** open government data under Executive Order No. 2 of 2018; no explicit licence is declared

### The Five Files

The release follows the life of a public purchase: a buyer announces a **tender**, picks a winner (the **award**), names the winning **supplier**, signs a **contract**, and every organisation involved is listed as a **party**.

| File | Rows | Columns | One row is | What it tells us |
|---|---:|---:|---|---|
| `main.csv` | 259,709 | 15 | a tender | who is buying, what, how the supplier is chosen, and the bidding dates |
| `awards.csv` | 109,163 | 9 | an award | the value of each award and the planned contract period |
| `awards_suppliers.csv` | 79,870 | 5 | a named winner | which supplier won each award |
| `contracts.csv` | 109,163 | 12 | a signed contract | when the contract was signed and its status |
| `parties.csv` | 813,078 | 16 | an organisation in a process | every buyer and supplier, with registration and contact details |

**How they link.** Every file links back to `main.csv` through `main_ocid`, which matches `ocid` in `main.csv`. Awards link to suppliers through `awards_suppliers.awards_id` and to contracts through `contracts.awardID`, both matching `awards.id`.

**What the row counts already show.** 259,709 tenders produced only 109,163 awards: 168,162 tenders (60.6%) have no recorded award. And 109,163 awards have only 79,870 named winners: 26.8% of awards do not record who won.

### Features in Each File

Missing percentages are measured on each file before merging.

#### `main.csv`: tenders (259,709 rows)

| Column | Type | Description | Missing % |
|---|---|---|---:|
| `id` | Nominal | Record ID of the compiled release | 0.00 |
| `tag` | Nominal | Release stage; always "compiled" | 0.00 |
| `date` | Datetime | When the record was published, not when the tender happened | 0.00 |
| `ocid` | Nominal | Open Contracting ID: one per procurement process; the main join key | 0.00 |
| `language` | Nominal | Always "en" | 0.00 |
| `initiationType` | Nominal | Always "tender" | 0.00 |
| `buyer_id` | Discrete | ID of the buying government entity (1,211 distinct buyers) | 0.00 |
| `buyer_name` | Nominal | Name of the buying entity | 0.00 |
| `tender_id` | Nominal | The buyer's own reference number | 0.00 |
| `tender_title` | Text | What is being purchased, in free text | 0.00 |
| `tender_mainProcurementCategory` | Nominal | Goods, works or services | 0.26 |
| `tender_procurementMethod` | Ordinal | How the supplier was chosen: open, selective, direct, and three rare methods | 0.00 |
| `tender_tenderPeriod_startDate` | Datetime | When bidding opened | 0.09 |
| `tender_tenderPeriod_endDate` | Datetime | The bidding deadline | 0.09 |
| `tender_awardCriteria` | Nominal | The rule used to pick the winner, such as lowest price | 79.30 |

#### `awards.csv`: awards (109,163 rows)

| Column | Type | Description | Missing % |
|---|---|---|---:|
| `id` | Nominal | Award ID; links to suppliers and contracts | 0.00 |
| `title` | Text | What was awarded | 0.00 |
| `description` | Text | Longer description of the award | 95.25 |
| `value_amount` | Continuous | Award value | 0.00 |
| `value_currency` | Nominal | Always "KES" (Kenyan Shilling) | 0.00 |
| `contractPeriod_startDate` | Datetime | Planned contract start | 34.60 |
| `contractPeriod_endDate` | Datetime | Planned contract end | 10.46 |
| `main_ocid` | Nominal | Link to the tender in `main.csv` | 0.00 |
| `main_id` | Nominal | Link to the release record in `main.csv` | 0.00 |

#### `awards_suppliers.csv`: winning suppliers (79,870 rows)

| Column | Type | Description | Missing % |
|---|---|---|---:|
| `id` | Nominal | Supplier record ID; not a stable firm ID (23.76% of names appear under more than one ID) | 0.00 |
| `name` | Text | Supplier name as written, with inconsistent spelling and case | 0.00 |
| `main_ocid` | Nominal | Link to the tender | 0.00 |
| `main_id` | Nominal | Link to the release record | 0.00 |
| `awards_id` | Nominal | Link to the award in `awards.csv` | 0.00 |

#### `contracts.csv`: signed contracts (109,163 rows)

| Column | Type | Description | Missing % |
|---|---|---|---:|
| `id` | Nominal | Contract reference, including the buyer's contract number | 0.00 |
| `title` | Text | What the contract is for | 0.00 |
| `description` | Text | Longer description | 95.25 |
| `dateSigned` | Datetime | When the contract was signed | 13.64 |
| `awardID` | Nominal | Link to the award in `awards.csv` | 0.00 |
| `value_amount` | Continuous | Contract value; matches the award value | 0.00 |
| `value_currency` | Nominal | Always "KES" | 0.00 |
| `period_startDate` | Datetime | Contract start | 3.12 |
| `period_endDate` | Datetime | Contract end | 10.46 |
| `main_ocid` | Nominal | Link to the tender | 0.00 |
| `main_id` | Nominal | Link to the release record | 0.00 |
| `status` | Nominal | Only ever filled as "terminated" (105 contracts) | 99.90 |

#### `parties.csv`: organisations (813,078 rows)

| Column | Type | Description | Missing % |
|---|---|---|---:|
| `id` | Nominal | Organisation ID | 0.00 |
| `name` | Text | Organisation name | 0.02 |
| `roles` | Nominal | "buyer" or "supplier" | 0.00 |
| `main_ocid` | Nominal | Link to the tender | 0.00 |
| `main_id` | Nominal | Link to the release record | 0.00 |
| `address_region`, `address_locality`, `address_countryName` | Nominal | Where the organisation is based | 32.10 |
| `address_postalCode` | Nominal | Postal code | 85.15 |
| `address_streetAddress` | Text | Street address | 84.63 |
| `identifier_id` | Nominal | Registration number; present for 100% of suppliers | 32.10 |
| `identifier_scheme` | Nominal | Which registry issued the number | 32.10 |
| `identifier_legalName` | Text | Official registered name | 32.12 |
| `contactPoint_name` | Text | Contact person | 82.84 |
| `contactPoint_email` | Text | Contact email | 85.69 |
| `contactPoint_telephone` | Text | Contact phone number | 87.05 |

### The Merged Working Table

For analysis, `main`, `awards`, `awards_suppliers` and `contracts` are joined into one table of **277,325 rows by 23 columns**: one row per award, plus one row for each tender with no award. It is larger than `main.csv` because 91,547 tenders carry the 109,163 awards between them.

| Merged-table measure | Value |
|---|---|
| Missing cells | 27.73% |
| Rows complete across all 23 columns | 1 |
| Rows complete, excluding `status` and `tender_awardCriteria` | 38,538 (13.90%) |
| Tenders with no award | 168,162 (60.6%) |

Missingness of the award-stage columns at merged-table level, and among the 109,163 awarded rows:

| Column | Missing | % merged | % of awarded | Mechanism and evidence |
|---|---:|---:|---:|---|
| `status` | 277,220 | 99.96 | 99.90 | MNAR: only terminations are ever recorded |
| `tender_awardCriteria` | 219,751 | 79.24 | n/a | MNAR: selection criteria left undocumented |
| `contractPeriod_startDate` | 205,933 | 74.26 | 34.60 | Structural + MAR |
| `supplier_name` | 197,455 | 71.20 | 26.83 | Structural + MNAR: winner not recorded |
| `dateSigned` | 183,072 | 66.01 | 13.66 | Structural + MAR |
| `contractPeriod_endDate` | 179,576 | 64.75 | 10.46 | Structural + MAR |
| `value_amount`, `value_currency`, `main_ocid` | 168,162 | 60.64 | 0.00 | Structural: tender has no award |
| `tender_mainProcurementCategory` | 722 | 0.26 | n/a | MAR |
| tender-period start and end dates | 248 | 0.09 | n/a | Both missing together |
| remaining 12 columns | 0 | 0.00 | 0.00 | Complete |

"Structural" means the field does not exist because the tender never reached the award stage. The mechanisms are tested in the next section.

### Statistical Diagnostics

**Category frequencies (tender level).**

| Procurement method | Tenders | % |
|---|---:|---:|
| open | 233,594 | 89.94 |
| selective | 17,268 | 6.65 |
| direct | 8,744 | 3.37 |
| SpeciallyPermitted | 56 | 0.02 |
| AlternativeSelection | 41 | 0.02 |
| community participation | 6 | 0.00 |

Procurement category: works 115,930 (44.6%), goods 85,268 (32.8%), services 57,833 (22.3%), missing 678 (0.3%).

**Award values (all 109,163 awards).**

| Statistic | Value |
|---|---|
| Mean / median | 15,409,356 / 498,150 KES |
| Maximum | 160.6 billion KES |
| Quartiles Q1 / Q3 | 111,537 / 2,599,744 KES |
| Skewness | 161.0 (extremely right-skewed) |
| Skewness of log(1 + value) | −1.38, or −0.51 once the zeros are excluded |
| Zero-value awards | 1,129 (1.03%) |
| IQR upper bound (Q3 + 1.5 × IQR) | 6,332,053 KES; 12.0% of awards lie above it |
| 99th percentile | 135,000,000 KES |

**Dates.**

| Measure | Value |
|---|---|
| Advertisement period (bidding end − start) | 44.0% of tenders negative (42.2% counted per merged row, as in the Phase 1 report); median 0 days among the rest |
| Decision period (signing − bidding end) | n = 94,140; median 22 days; 7.6% signed before bidding closed; skewness −2.69 |

**Missingness mechanism tests.** A chi-square test of independence between each column's missingness and the procurement competition level (open / restricted / non-competitive). A small p-value rejects Missing Completely at Random (MCAR). Cramér's V measures how strong the link is; with this many rows it matters more than p.

| Column | Missing % | χ² | p | Cramér's V | Missing % open / restricted / non-competitive | MCAR |
|---|---:|---:|---:|---:|---|---|
| `dateSigned` | 13.66 | 137.5 | 1.4e-30 | 0.035 | 13.93 / 12.96 / 7.35 | rejected |
| `contractPeriod_startDate` | 34.60 | 118.1 | 2.3e-26 | 0.033 | 34.60 / 28.95 / 40.57 | rejected |
| `contractPeriod_endDate` | 10.46 | 114.5 | 1.4e-25 | 0.032 | 10.42 / 7.39 / 14.68 | rejected |
| `supplier_name` | 26.83 | 21.7 | 1.9e-05 | 0.014 | 26.66 / 28.65 / 29.44 | rejected |
| `tender_mainProcurementCategory` | 0.26 | 1420.3 | 3.8e-309 | 0.074 | 0.17 / 1.67 / 0.01 | rejected |
| `tender_awardCriteria` | 79.30 | 493.7 | 6.2e-108 | 0.044 | 79.21 / 84.01 / 72.35 | rejected |

Award columns are tested on awarded rows only, tender columns on unique tenders. Every column rejects MCAR, but every link is weak (V below 0.1): the gaps are not random, yet procurement method explains only a small part of them. Missing Not at Random (MNAR) cannot be tested from data alone.

**Suppliers.** 23.76% of normalised supplier names appear under more than one supplier ID, while no ID carries more than one name, so the ID marks a record, not a firm. In 79.3% of processes, `parties.csv` lists more suppliers than there are winners (median 3), suggesting losing bidders are recorded too.

### Figures

**Missingness pattern.** The black block at the top is the 60.6% of tenders with no award: their award columns do not exist, rather than being missing.

![Missingness heatmap](figures/eda_01_missingness_heatmap.png)

**Missing rate by competition level.** The visual version of the MAR tests: rates differ by level, but only slightly.

![Missing rate by procurement method](figures/eda_02_missing_by_method.png)

**Tenders per year.** How the records spread over time, and the share with a recorded award.

![Tenders per year](figures/eda_03_tenders_per_year.png)

**Method and category frequencies.** Open tenders dominate; three methods have fewer than 60 tenders each.

![Method and category frequencies](figures/eda_04_method_category.png)

**Award values.** On a log scale the values become readable; the box plot shows the IQR bound and the long upper tail.

![Award value distribution](figures/eda_05_value_distribution.png)

**Date diagnostics.** Many advertisement periods are negative, which is a recording problem; contracts signed before bidding closed are a possible red flag.

![Date diagnostics](figures/eda_06_date_diagnostics.png)

---

## Phase 1: Preprocessing Strategy

Every decision below is justified by a finding in the [Data Overview](#phase-1-data-overview).

This section records the strategy as designed in Phase 1. Phase 2 then implemented it on the real data and changed several decisions where the evidence required; the [Phase 2 Decision Log](#phase-2-decision-log) sets out what changed and why.

### Scoring Unit

The 168,162 unawarded tenders have no value, supplier or contract to review. They are audited but not scored. The scoring unit is the **awarded contract** (109,163 rows), because that is the object an auditor reviews. This removes the structural share of every award-stage column's missingness.

### Missingness Treatment

**MNAR columns: binary flags, never imputed.** These are missing because of what the value would have been. An undocumented selection rule or an unnamed winner is itself a transparency failure, so imputing would erase the signal. Each becomes a flag:

- `award_criteria_missing` = 1 if `tender_awardCriteria` is blank, else 0
- `supplier_missing` = 1 if an award has no named supplier (26.83% of awards), else 0
- `is_terminated` = 1 if `status` equals "terminated", else 0

MNAR cannot be proven from data alone; this diagnosis rests on domain reasoning.

**MAR columns: imputed within procurement-method groups.** The chi-square tests reject MCAR.

- `dateSigned` (13.66% of awards; open 13.9%, restricted 13.0%, non-competitive 7.4%). Where it is missing, the decision-period indicator $`f_3`$ is dropped from $`A(c)`$ rather than imputed. For the Isolation Forest input `days_to_signing`, missing values are imputed with the **median within each procurement method**, recorded in a flag `signing_date_missing`. The median is used rather than the mean because the distribution is strongly skewed (−2.69).
- `tender_mainProcurementCategory` (722 rows, 0.26%) was expected to be MCAR, but it is missing ten times more often for restricted tenders (1.67%) than for open ones (0.17%). It is imputed with the **mode within each procurement method**. The gaps are spread over 256 buyers, with no buyer above 3.6%, so they are not one buyer's reporting habit.
- `contractPeriod_startDate` and `contractPeriod_endDate` are also MAR, but they feed no indicator, so they are kept for display and **excluded from model inputs**. Imputing a field the model never uses adds no information.

**Tender-period dates.** The 248 records missing both dates cannot be placed in time, so they are excluded at the split instead of imputed. KNN and multiple imputation were rejected for these small gaps: they add computational cost for negligible gain.

### Outlier Treatment

`value_amount` is heavily right-skewed (skewness 161.0), so the **IQR rule** is used for detection. The Z-score rule was rejected because it assumes a Gaussian distribution.

```math
\text{Lower} = Q_1 - 1.5 \times IQR, \qquad \text{Upper} = Q_3 + 1.5 \times IQR
```

With $`Q_1 = 111{,}537`$ and $`Q_3 = 2{,}599{,}744`$ KES, the upper bound is 6,332,053 KES and the lower bound is negative. 12.0% of awards exceed the upper bound. Capping there would truncate one award in eight, mostly legitimate large works contracts.

**Treatment: winsorisation at the 99th percentile**, not row deletion and not IQR capping. The threshold is learned on the training set only (135,000,000 KES on the full data). A row with an extreme value still carries valid signal in every other column, so deleting it loses information. Because extreme values matter in integrity analysis, a flag `above_p99` records that a value was capped, and the raw value stays visible to auditors.

**Zero-value awards** (1,129, 1.03%) are not plausible for a signed award. Each is flagged in `zero_value_award` and excluded from the value-based indicators $`f_4`$ and $`f_5`$; a zero has no first digit for Benford's law. For the Isolation Forest value input, zeros are imputed with the median within procurement category, with the flag retained.

### Entity Resolution

Supplier IDs are not stable firm IDs: 23.76% of normalised names appear under more than one ID. Resolution has three stages:

1. **Exact:** normalise names (case, whitespace, punctuation, legal suffixes such as Ltd/Limited) and merge exact matches. This alone collapses the multi-ID names.
2. **Fuzzy:** token sort ratio of at least 90 within blocks sharing a first token, to catch spelling variants.
3. **Confirm:** `identifier_id` in `parties.csv`, present for 100% of supplier parties, confirms or vetoes each candidate merge.

The error rate is estimated on 200 hand-labelled supplier-name pairs (precision and recall). Phase 1 also proposed checking high-risk suppliers against the [World Bank Debarred Firms list](https://www.worldbank.org/en/projects-operations/procurement/debarred-firms), the [Kenya Gazette](https://new.kenyalaw.org/gazettes/) company register and the [OpenSanctions](https://www.opensanctions.org/datasets/default/) database of politically exposed persons. That screening was considered but not implemented.

### Feature Engineering

Five indicators enter $`R(c)`$, plus one candidate pending validation [4, 5, 6].

**$`f_1`$, direct award.** 1 if the procurement method is "direct" or "SpeciallyPermitted", else 0. These methods bypass competition; 8,800 tenders (3.4%) use them.

**$`f_2`$, award criteria missing.** 1 if `tender_awardCriteria` is blank, else 0.

**$`f_3`$, decision period.** The days between the bidding deadline and contract signing. A very short decision period suggests the evaluation was decided in advance [3]:

```math
d(c) = t_{\text{signed}}(c) - t_{\text{close}}(c), \qquad f_3(c) = 1 - \hat{F}_{\text{train}}\big(d(c)\big)
```

where $`\hat{F}_{\text{train}}`$ is the empirical distribution function of $`d`$ on the training set, so shorter periods score higher. Contracts signed before bidding closed (7.6%) receive the highest scores: they are either irregular or recording errors, and both warrant review. $`f_3`$ **replaces the advertisement period** originally planned, which is unusable: 44.0% of tenders have a start date after the end date, and the rest have a median of 0 days. Imputing it would manufacture a signal.

**$`f_4`$, supplier concentration.** The share of buyer $`b`$'s earlier awarded value that went to supplier $`s`$, over an expanding window of awards dated before contract $`c`$, after entity resolution and excluding zero values:

```math
f_4(c) = \frac{\sum_{c' \in C^{\lt t}_{b,s}} v(c')}{\sum_{c' \in C^{\lt t}_{b}} v(c')}
```

where $`C^{\lt t}_{b}`$ is buyer $`b`$'s awards before the date $`t`$ of contract $`c`$, and $`C^{\lt t}_{b,s}`$ the subset won by $`s`$. Values near 1 indicate dependence on one supplier.

**$`f_5`$, Benford deviation.** Conformity of buyer $`b`$'s earlier non-zero award values to Benford's law, measured by the mean absolute deviation (MAD) of first-digit proportions:

```math
\text{MAD}_b = \frac{1}{9}\sum_{d=1}^{9}\left|\hat{p}_{b,d} - E_d\right|, \qquad E_d = \log_{10}\!\left(1 + \tfrac{1}{d}\right)
```

and $`f_5(c) = \hat{F}_{\text{train}}(\text{MAD}_b)`$. MAD is chosen over chi-squared because chi-squared grows with sample size, so large buyers would score higher for the same proportional deviation. $`f_5`$ requires at least 100 earlier awards.

**$`f_6`$ (candidate), single supplier party.** The release has no tenderer count, so single bidding, the most validated CRI indicator [4], cannot be read directly. But 79.3% of processes list more supplier parties than winners, consistent with bidders being recorded as parties. $`f_6 = 1`$ if a process lists exactly one supplier party. It enters $`R(c)`$ only if a manual check of 50 processes against tender notices on the PPRA portal confirms that the extra parties are bidders.

**Indicator coverage map.** Which integrity indicators the release can and cannot support:

| Indicator | Source fields | Coverage (awarded contracts) | Status |
|---|---|---|---|
| $`f_1`$ direct award | procurement method | 100% | Used |
| $`f_2`$ criteria missing | award criteria | 100% | Used |
| $`f_3`$ decision period | `dateSigned`, tender end date | 86.2% | Used |
| $`f_4`$ supplier concentration | value, resolved supplier | all but a buyer's first award | Used |
| $`f_5`$ Benford MAD | value | buyers with at least 100 earlier awards | Used |
| $`f_6`$ single supplier party | `parties.csv` | 79.3% list extra parties | Pending validation |
| Advertisement period | tender start and end dates | 44.0% negative | Rejected |
| Single bidding (tenderer count) | `tender.tenderers` | absent from the release | Not computable |

### Encoding

- **Procurement method: ordinal, three levels.** open = 0 (233,594); restricted = 1 (selective 17,268, AlternativeSelection 41, community participation 6); non-competitive = 2 (direct 8,744, SpeciallyPermitted 56). The rare methods are too small for levels of their own, and there is no defensible order between direct and specially permitted awards. One-hot encoding was rejected because it would discard the ordering of competition levels.
- **Procurement category: one-hot.** Goods, works and services have no natural order, so ordinal encoding was rejected. One level is dropped to avoid perfect collinearity in the VIF screen and PCA.
- **Binary flags:** `award_criteria_missing`, `supplier_missing`, `is_terminated`, `zero_value_award`, `above_p99`, `signing_date_missing`.
- **Dropped:** `language`, `initiationType`, `tag` and `value_currency` (constant), identifier columns used only for joining, and the contract-period dates (used by no indicator).

### Scaling and Transformation

**`value_amount`: winsorise, log, then standardise.**

```math
x_v(c) = \log\big(1 + \min(v(c),\, q^{\text{train}}_{0.99})\big)
```

The Isolation Forest chooses each split value uniformly between a feature's minimum and maximum. On the raw scale, with a median of 498,150 KES and a maximum of 160.6 billion KES, almost every split would fall in the empty upper range, so the log transform genuinely changes model behaviour. $`\log(1 + x)`$ is used rather than $`\log(x)`$ because $`\log(0)`$ is undefined. StandardScaler ($`\mu = 0`$, $`\sigma = 1`$) does not affect the Isolation Forest, which is invariant to per-feature scaling, but it is required for PCA and the VIF screen, where unequal variances would let one feature dominate. MinMaxScaler was rejected because it is sensitive to the remaining extreme values.

**`days_to_signing`: signed log, then standardise.** 7.6% of values are negative, so $`\log(1 + x)`$ cannot be applied. $`\text{sign}(d)\log(1 + |d|)`$ compresses both tails.

**Indicators $`f_1`$ to $`f_6`$** lie in $`[0, 1]`$ by construction, either binary or empirical-distribution scores, so they need no further scaling for $`R(c)`$. They are standardised only for PCA.

### Statistical Test Matrix

Because $`R(c)`$ is built from the indicators, correlating an indicator with $`R(c)`$ would be circular: the association is guaranteed by construction. Each indicator $`f_k`$ is therefore tested against the **leave-one-out score** $`R_{-k}(c)`$, which excludes $`f_k`$. Inputs that are not components are tested against $`R(c)`$. The procurement method and `days_to_signing` are tested against $`R_{-1}`$ and $`R_{-3}`$, since $`f_1`$ and $`f_3`$ are built from them.

| Feature | Type | Target | Chosen / Rejected / Reason |
|---|---|---|---|
| $`f_1`$ direct award | Binary | $`R_{-1}`$ | **Chosen:** point-biserial $`r`$. **Rejected:** chi-square, which needs a categorical target. |
| $`f_2`$ criteria missing | Binary | $`R_{-2}`$ | Same as $`f_1`$. |
| $`f_3`$ decision-period score | Continuous, [0, 1] | $`R_{-3}`$ | **Chosen:** Spearman $`\rho`$. **Rejected:** Pearson $`r`$; $`R`$ mixes binary and rank-based components, so it is not Gaussian, and $`d`$ has skewness −2.69. |
| $`f_4`$ supplier concentration | Continuous, [0, 1] | $`R_{-4}`$ | **Chosen:** Spearman $`\rho`$. **Rejected:** Pearson $`r`$; shares typically pile up at 0 and 1. |
| $`f_5`$ Benford deviation | Continuous, [0, 1] | $`R_{-5}`$ | Same as $`f_4`$. |
| $`f_6`$ single supplier party | Binary | $`R_{-6}`$ | Same as $`f_1`$, if validated. |
| `value_amount` (log) | Continuous | $`R`$ | **Chosen:** Spearman $`\rho`$. **Rejected:** Pearson $`r`$; skewness −0.51 excluding zeros, −1.38 with them. |
| `days_to_signing` | Continuous | $`R_{-3}`$ | **Chosen:** Spearman $`\rho`$. **Rejected:** Pearson $`r`$; skewness −2.69. |
| procurement method | Ordinal, 3 levels | $`R_{-1}`$ | **Chosen:** Spearman $`\rho`$. **Rejected:** Pearson $`r`$; codes 0 to 2 are ranks with unequal gaps. |
| procurement category | Nominal, 3 levels | $`R`$ | **Chosen:** Kruskal-Wallis $`H`$ with $`\varepsilon^2`$ effect size, plus mutual information. **Rejected:** ANOVA $`F`$, which assumes normal within-group distributions that a bounded, non-Gaussian $`R`$ violates; Pearson and Spearman, which need an ordering. |
| `supplier_missing`, `zero_value_award` | Binary | $`R`$ | **Chosen:** point-biserial $`r`$, as for $`f_1`$. |
| `is_terminated` | Binary, 0.10% positive | $`R`$ | **Chosen:** Mann-Whitney $`U`$ with rank-biserial effect size. **Rejected:** point-biserial $`r`$, which is unstable with only 105 positives. |

### Multicollinearity Protocol

- **Screen:** pairwise Spearman $`|\rho| \geq 0.85`$ on continuous inputs (Spearman because the inputs are skewed and bounded), with the Variance Inflation Factor (VIF) above 10 on standardised inputs as a secondary check.
- **Decision rule:** keep the feature with higher coverage; on a tie, keep the literature-validated indicator. Association with $`R(c)`$ is never used as the tie-break, because that would reintroduce circularity.
- **Pairs collinear by construction, resolved in advance:** $`f_3`$ is a monotone transform of `days_to_signing`, and $`f_1`$ is the top level of the method encoding. The Isolation Forest receives the richer variable of each pair (`days_to_signing` and the method level), while $`R(c)`$ uses the indicators.

### Split and Leakage Prevention

**Temporal split by tender end date.** A random split would let a model trained on 2025 contracts score 2024 contracts, which is look-ahead bias. Upload dates were rejected because they record publication, not the procurement: tenders closing in 2021 carry 2025 upload timestamps.

| Set | Tender end date | Awarded contracts | Share |
|---|---|---:|---:|
| Train | 2018 to 2023 | 72,585 | 66.6% |
| Test | 2024 to 2026 | 36,399 | 33.4% |
| Excluded | missing or outside the window | 179 | 0.16% |

This mirrors deployment: a model trained on history scores contracts as they arrive.

**Hyperparameter selection.** `TimeSeriesSplit` with 5 folds inside the training period, each validation fold strictly after its training fold. With no labels, the criterion is **rank stability**: the Spearman correlation between the score rankings of the same validation fold under different random seeds. The number of trees and the subsample size are chosen to maximise it. The contamination parameter is not tuned, because the output is a ranking, not a binary label.

**Buyer-history leakage.** Supplier concentration and Benford deviation depend on a buyer's history. Both use an **expanding window**: a contract's buyer-level features use only that buyer's awards dated before it, in training, test and deployment alike. GroupKFold was rejected: separating a buyer's history from its future is exactly what these features need, and the leakage risk here is temporal ordering, not shared identity.

**Transformer fit architecture.** Every learned step is fit on `X_train` only, inside `sklearn.pipeline.Pipeline` and `ColumnTransformer`:

1. **Fit on `X_train` only:** impute category (mode within method) and `days_to_signing` (median within method), with flags; winsorise value at the training 99th percentile, then $`\log(1 + x)`$; signed log for `days_to_signing`; fit the ordinal encoder (3 levels), one-hot encoder (drop first) and StandardScaler; fit the empirical distribution functions for $`f_3`$ and $`f_5`$; fit the Isolation Forest.
2. **For every contract, in date order:** compute $`f_4`$ and $`f_5`$ from the buyer's awards dated before it.
3. **Transform `X_test` without refitting:** apply all fitted transformers, then score $`R(c)`$ and the Isolation Forest's `decision_function`.

$`R(c)`$ is computed only from the contract's own record and from history dated before it, so no future information enters any feature.

---

## Phase 1: Decision Log

The Phase 1 plan. The [Phase 2 Decision Log](#phase-2-decision-log) compares each entry with what was implemented.

| Decision | Justification | Method |
|---|---|---|
| Unawarded tenders | 60.6% have no award stage | Audited, not scored |
| MNAR missingness | Missingness is itself a risk signal | Binary flag |
| `dateSigned` (MAR) | Rate varies by method (7.4% to 13.9%) | $`f_3`$ unavailable; median within method + flag |
| Category (MAR) | Restricted 1.67% vs open 0.17% | Mode within method |
| Contract-period dates | Feed no indicator | Excluded from model inputs |
| Missing tender dates | Cannot be placed in time | Excluded at split |
| Zero-value awards | 1,129 implausible values | Flag; excluded from $`f_4`$, $`f_5`$ |
| Extreme values | 12.0% exceed the IQR bound; skewness 161.0 | winsorise at training P99 + flag |
| `value_amount` transform | Uniform splits on a raw scale fail | $`\log(1 + x)`$, then StandardScaler |
| `days_to_signing` transform | 7.6% negative, skewness −2.69 | Signed log, then StandardScaler |
| Advertisement period | 44.0% negative, median 0 days | Rejected; replaced by decision period |
| Benford measure | Chi-squared grows with sample size | MAD, at least 100 earlier awards |
| Procurement method | Ordered competition levels | Ordinal encoding 0 to 2 |
| Procurement category | No natural order | One-hot encoding |
| Constant columns | Zero variance | Drop |
| Feature-target tests | Indicators are components of $`R`$ | Leave-one-out score $`R_{-k}`$ |
| Train/test split | Prevent look-ahead bias | Tender end date, 66.6 / 33.4 |
| Hyperparameter search | No labels available | TimeSeriesSplit, rank stability |
| Buyer-history leakage | Features need buyer history | Expanding window |
| Transformer fit | Must not see test data | Fit on `X_train` only via Pipeline |

---

## Phase 1: Strategy Tracking

How each finding in the raw data shaped the strategy.

| Finding in the raw data | Strategy decision | Where |
|---|---|---|
| 60.6% of tenders have no award | Score awarded contracts only | [Scoring Unit](#scoring-unit) |
| `date` records publication, not the tender | Split by tender end date | [Split](#split-and-leakage-prevention) |
| `tender_awardCriteria` 79.3% missing, MCAR rejected | Binary flag, never imputed | [Missingness](#missingness-treatment) |
| 26.8% of awards name no winner | Flag `supplier_missing` | [Missingness](#missingness-treatment) |
| `status` only ever says "terminated" | Flag `is_terminated` | [Missingness](#missingness-treatment) |
| `dateSigned` missingness depends on method (V = 0.035) | Median within procurement method | [Missingness](#missingness-treatment) |
| Category missing ten times more for restricted tenders | Mode within procurement method | [Missingness](#missingness-treatment) |
| Contract dates MAR but used by no indicator | Excluded from model inputs | [Missingness](#missingness-treatment) |
| Award skewness 161.0; IQR bound flags 12.0% | IQR for detection; cap at P99 | [Outliers](#outlier-treatment) |
| 1,129 zero-value awards | Flag; excluded from value indicators | [Outliers](#outlier-treatment) |
| Supplier IDs are not stable firm IDs | Three-stage entity resolution | [Entity Resolution](#entity-resolution) |
| Advertisement period 44.0% negative | Rejected; replaced by decision period | [Feature Engineering](#feature-engineering) |
| Decision period valid for 94,140 awards | Indicator $`f_3`$ | [Feature Engineering](#feature-engineering) |
| `parties.csv` lists extra suppliers in 79.3% of processes | Candidate indicator $`f_6`$ | [Feature Engineering](#feature-engineering) |
| Three methods have under 60 tenders each | Three competition levels | [Encoding](#encoding) |
| Log of value still skewed (−1.38) | Spearman instead of Pearson | [Statistical Test Matrix](#statistical-test-matrix) |

---

---

## Phase 2: Overview

Phase 2 implements the Phase 1 design on the real data and audits every Phase 1 decision against measured evidence. For each step, the sections below state what was planned, what the data showed and what was decided, together with the statistic or figure behind the decision. The [Phase 2 Decision Log](#phase-2-decision-log) collects every decision in one table.

Three validation exercises go beyond the original plan: supplier entity resolution is validated on hand-labelled pairs with a pre-specified held-out test, the single-bidding indicator is checked against the public procurement portal, and the model is tuned with synthetic anomaly injection.

All cleaning, imputation, encoding and scaling run inside a scikit-learn `Pipeline` fitted on the training period only. Fifty synthetic tests in `tests/` check the transformers, the pipeline and the absence of leakage, and the notebook runs from top to bottom without errors.

---

## Phase 2: Data and Split

Merging the release gives a table of **277,325 × 23**. The scoring unit is the awarded contract: **108,984** contracts with a tender closing date between July 2018 and August 2026. Contracts are split by tender closing date, so the model always learns from the past.

| Set | Tender closing date | Awarded contracts |
|---|---|---:|
| Train | 2018 to 2023 | 72,585 |
| Test | 2024 to August 2026 | 36,399 |

The final year of the test period is partial. Buyer-level indicators use expanding windows: a contract sees only awards dated strictly before it, so no future information reaches any feature.

---

## Phase 2: Missingness

The most incomplete fields in the training set are the award criteria (73.4%), the contract start date (50.9%), the supplier name (33.8%), the contract end date (11.2%) and the signing date (6.4%). Little's test [8] on the numeric block (log value, days to signing and the two contract-period offsets) gives $`\chi^2 = 2{,}526.8`$ (df = 16, p ≈ 0, eight patterns), so the data is not missing completely at random.

**Phase 1 expected missingness to depend on the procurement method. It does not.** Cramér's V between missingness and competition level is 0.024 to 0.074; against the recording year it is 0.101 to 0.903. The evidence rejects MCAR and shows that missingness is strongly associated with the recording year. For preprocessing, missingness is treated as consistent with MAR conditional on the recording period, while acknowledging that MNAR cannot be ruled out.

The strongest case is the award criteria: 0.3% missing in 2018 and 98.5 to 100% missing from 2022 (V = 0.903). Publication of the field effectively ceased from 2022 in this release, so its absence is not a red flag. **Indicator $`f_2`$ was removed** from $`R(c)`$ and from the model.

Year cannot serve as an imputation group, because the test years never occur in training. Imputation therefore uses groups that exist in both periods: value by the median of its procurement category, days to signing by the median of its procurement method, and category by the mode of its method. $`f_4`$ and $`f_5`$ use the training median plus a missing-value indicator, so the model can still see that a value was absent.

**Missingness pattern of the training set** (sample of 3,000 contracts, sorted by number of missing fields; black is missing):

![Missingness pattern of the training set](figures/fig1_1_missingness_heatmap.png)

---

## Phase 2: Indicators and the Risk Score

**Benford coverage.** Phase 1 required at least 100 earlier awards per buyer before computing $`f_5`$ [9]. On training data this covered only 62.6% of contracts and excluded small buyers. A buyer-group fallback with a minimum of 10 awards raises coverage to **92.9%**.

**Pre-closure signing.** A binary flag `is_signed_pre_closure` records contracts signed before bidding closed. It keeps a compliance violation explicit instead of folding it into a continuous score. It affects 5.4% of training contracts and 9.0% of test contracts.

**Distribution of the composite risk score** (training histogram with test density):

![Distribution of the composite risk score](figures/fig1_2_target_distribution.png)

**Coverage effect.** The indicators differ greatly in scale: $`f_3`$ and $`f_5`$ are percentile scores with a mean near 0.5, while $`f_1`$ averages 0.043 and $`f_4`$ averages 0.005. When $`f_4`$ is unavailable it drops out of the average, which raises $`R(c)`$:

| Indicators available | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|
| Contracts | 228 | 4,592 | 25,260 | 42,505 |
| Mean $`R(c)`$ | 0.022 | 0.256 | 0.312 | 0.262 |

This challenges two Phase 1 assumptions: that available indicators can simply be averaged, and that a common $`[0, 1]`$ range makes them comparable. For comparability, the original definition is kept and the coverage effect is reported as a limitation. Rescaling $`f_4`$ to a percentile score was later evaluated under a pre-registered rule and not adopted, because the coverage bias reversed rather than disappeared (see [Robustness, Drift and Error Analysis](#robustness-drift-and-error-analysis)).

---

## Phase 2: Supplier Entity Resolution

Supplier names appear in many forms, which splits one firm into several and weakens $`f_4`$. Phase 1 planned three stages: name cleaning, fuzzy matching at a token sort ratio of 90 or more within first-token blocks, and a veto using `identifier_id`.

**The veto proved impossible.** The release holds 552,087 supplier-party rows with 552,087 distinct identifiers under the scheme "Bidders". In this export, `identifier_id` behaves as a bid or party-record identifier rather than a stable company identifier, consistent with the registry's note that the supplier identifier scheme is invalid [1]. **Blocking was also dropped**, because comparing all 21,963 training names takes 4 seconds.

**Development set.** A stratified sample of 200 candidate pairs (by similarity band and supplier volume) was labelled by hand without seeing similarity scores; 184 were decidable. Pairs were labelled from the names together with targeted web searches, and marked undecidable when the evidence was insufficient.

- At threshold 90, precision was only **0.54** (95% bootstrap interval 0.42 to 0.67). Shared generic words such as "enterprises" and "supplies" inflate the similarity of unrelated firms.
- Precision was 0.80 for high-volume suppliers but 0.48 for small ones.
- An acronym rule reached precision 0.35 and was rejected.
- A strict threshold of 95 (Option B) gave precision 0.92 but recall 0.39.

**Option A and the held-out test.** The development set showed that most true duplicates differ only by legal forms, connectors and plurals. Option A removes LTD, CO, AND, THE, M/S, T/A and plural S, merges identical cores, and fuzzy-matches cores at 95 or more. Because Option A was designed after inspecting the development set, its rule and an adoption criterion (precision of at least 0.90 and recall above Option B on the same pairs) were written down **before** a fresh held-out test sample of 60 pairs was drawn and labelled (59 decidable).

| Rule (held-out test, weighted to stratum sizes) | Precision | Recall | False-match rate |
|---|---|---|---:|
| Option A: identical cores or core ≥ 95 | 0.981 (0.94 to 1.00) | 0.895 (0.77 to 1.00) | 0.003 |
| Option B: original score ≥ 95 | 0.702 (0.44 to 1.00) | 0.246 (0.13 to 0.40) | 0.019 |
| Sensitivity check, not used to choose: core ≥ 90 | 0.608 | 1.000 | 0.120 |
| Sensitivity check, not used to choose: identical cores only | 1.000 | 0.647 | 0.000 |

All 15 identical-core pairs and 14 of 15 fuzzy pairs were correct; exact binomial lower bounds [10] for these groups are 0.78 and 0.68, wider than the bootstrap suggests. The held-out sample shows a large improvement for Option A relative to the uncertainty observed. With 59 labelled pairs, however, the estimates remain imprecise, so this is strong evidence on the held-out sample rather than proof of population-level performance. A fairness check supports the comparison: only 2 of the 1,434 pairs that Option B would merge lie outside Option A's candidate set.

**The resolver.** Supplier clusters are built from training names only. Test-period names are matched against this frozen reference with the same rule, ties go to the more frequent training identity, and names that cannot be linked receive new identities.

- The 21,963 training names became **19,247 identities**; the largest cluster holds 13 name variants of one firm.
- Linking pairs transitively can join names that never matched directly, so a cluster check was fixed before running: the eight largest clusters and the one chained cluster with a direct score below 90 were inspected, and all were single firms.
- Of 17,107 test-period names, 4,558 occur in training, 1,948 were linked to a training identity, and 10,601 could not be linked to a training-period identity and were assigned new identities.
- Resolution changed $`f_4`$ by more than 0.01 for 1.2% of training and 1.8% of test contracts.
- The resolver passes 23 synthetic tests, including leakage tests.

**Expanded validation after Phase 2.** The recall of 0.895 rests on 59 held-out pairs. During model evaluation, a larger sample was drawn with a fixed seed from the same strata, committed before labelling, and labelled blind to similarity scores and strata, with Option A not re-tuned (protocol section 7.10). Of 160 new pairs, 155 were decidable.

| Sample | Decidable pairs | Precision | Recall | False-match rate |
|---|---:|---|---|---:|
| Phase 2 held-out alone | 59 | 0.981 (0.942 to 1.000) | 0.895 (0.774 to 1.000) | 0.003 |
| New pairs alone | 155 | 0.993 (0.978 to 1.000) | 0.634 (0.502 to 0.789) | 0.001 |
| Combined | 214 | 0.989 (0.973 to 1.000) | 0.690 (0.566 to 0.826) | 0.002 |

Stratum-weighted estimates with 95% bootstrap intervals. Precision is confirmed: merged names are almost always the same business. The Phase 2 recall estimate was optimistic. About a third of same-business candidate pairs are not merged, mostly in the 90 to 95 similarity band, which no threshold separates cleanly. Missed merges can split a supplier's history and understate $`f_4`$ for the suppliers concerned; the effect on the IF and EIF rankings was not separately quantified. Lowering the threshold to 90 drops precision to 0.69, so it is not a remedy. Recall covers candidate pairs only (core score 85 or more), so true recall can only be lower. All labels were given by one person. Source: `model_evaluation/MODELS_AND_EVALUATION_SPRINT_SUMMARY.md`.

---

## Phase 2: Single Bidding (f6)

Phase 1 left $`f_6`$ (exactly one bidder) pending validation. The supplier-party records carry only the roles "supplier" and "buyer". A peak at three parties per process, with few processes at two, is consistent with the statutory minimum for requests for quotations, which should ordinarily go to at least three persons [12]. Some party records may therefore reflect invitations or quotation participation rather than submitted bids.

The acceptance rule was written before the check. After a three-process pilot showed that the portal sometimes reports "number of bids received", a minimum of 30 verified processes was added. This minimum was a pre-specified judgment call, not a formal power calculation.

| Measure | Result | Exact 95% interval |
|---|---|---|
| Processes with a verifiable bid count | 15 of 50 (30%) | 18% to 45% |
| Agreement on single versus multiple bidding | 15 of 15 | 78% to 100% |
| Agreement, excluding the two pilot rows | 13 of 13 | 75% to 100% |

Every independently verifiable sampled process agreed with the data, but the portal's search was slow and inconsistent, and 15 perfect agreements cannot establish a true agreement rate above 90%: the exact lower bound is 0.78 at 15, 0.88 at 30 and 0.90 at 35. Only two verified processes had three or more parties, so the invitation question remains open, and all 50 sampled processes were open tenders. **$`f_6`$ stays outside $`R(c)`$, pending validation.** On training data, 18.6% of competitive contracts with recorded supplier parties have exactly one, the candidate $`f_6`$ condition.

---

## Phase 2: Outliers

The IQR rule ($`Q_1`$ = 110,106 KES, $`Q_3`$ = 2,884,340 KES) puts the upper bound for contract value at 7.05M KES, with 12.7% of awards above it. These are concentrated in works (21.2%) and services (11.5%) rather than goods (5.5%). Capping at the IQR bound would flatten legitimate large contracts, which **confirms the Phase 1 choice of IQR for detection only**.

**Contract value.** Phase 1 planned to winsorise at the training P99 and then apply $`\log(1 + x)`$. The evidence changed this plan.

| Version (zeros excluded) | Skewness | Kurtosis |
|---|---:|---:|
| $`\log(1 + x)`$ | −0.62 | 2.94 |
| Clip at P99 only (Phase 1 plan) | −0.72 | 2.84 |
| Clip at P1 and P99 (Phase 2) | −0.24 | 0.54 |

The remaining skew comes from the lower tail: 663 awards are under 100 KES, values implausibly small for the observed procurement context and potentially reflecting unit or entry errors. Zeros are therefore treated as missing for the continuous transformation and kept as the `zero_value_award` flag; positive values are clipped at the training P1 (212 KES) and P99 (164.9M KES) before $`\log(1 + x)`$. A new flag `below_p1` ($`0 \lt`$ value $`\lt P_1`$) mirrors `above_p99`, so clipping erases neither signal.

**Days to signing** range from −3,911 to 1,499, with 5.4% negative. Signings more than a year before close are concentrated in 2022 and 2023 (419 of 444), a systematic pattern whose cause the data cannot identify. The variable is clipped at the training P1 and P99 (−310 and 321 days) before the signed log $`\text{sign}(d)\log(1 + |d|)`$. The clipping bounds the range from which Isolation Forest split points are drawn; it is not a skew-reduction step. All 3,905 negative values stay negative, and the pre-closure flag keeps them explicit.

**Outliers in contract value and decision period** (training data): (a) raw value; (b) $`\log(1 + \text{value})`$ by category with the IQR bound and the training P99; (c) raw days to signing; (d) signed log of days.

![Outliers in contract value and decision period](figures/fig2_1_outlier_boxplots.png)

---

## Phase 2: Multicollinearity

The Phase 1 protocol screens pairs with Spearman $`|\rho| \geq 0.85`$, then checks VIF above 10 on standardised inputs. Association with $`R(c)`$ is never used to choose between collinear features, because that would be circular.

- Only one pair crosses the threshold: days to signing and $`f_3`$ ($`\rho = -1.00`$), collinear by construction as Phase 1 expected.
- Method level and $`f_1`$ ($`\rho = 0.74`$, VIF 5.3) fall below both thresholds. They are still separated, because $`f_1`$ is a deterministic function of the method; the empirical screen alone would not have caught this pair.
- Excluding $`f_1`$ and $`f_3`$ from the model lowers the **maximum VIF from 15.74 to 2.49**.
- The new pre-closure flag passes both screens ($`\rho = -0.40`$ with days, VIF 2.32) and is kept.

Mutual information, computed against leave-one-out targets, is reported but not used for selection. The values for $`f_5`$ (0.68), $`f_3`$ (0.53) and days (0.52) are high relative to their correlations; nearest-neighbor estimators [11] assume continuous data, and these features have many tied values, so these estimates are interpreted with caution.

**Spearman correlation between candidate features** (training data; log value and zero value never co-occur, so their cell is empty):

![Spearman correlation between candidate features](figures/fig3_1_correlation_matrix.png)

**Collinear pairs:** (a) days and $`f_3`$, by construction; (b) method level and $`f_1`$, by construction; (c) days and the pre-closure flag, the strongest remaining pair. Samples of 5,000 points with jitter on discrete axes.

![Collinear pairs](figures/fig3_2_collinear_scatterplots.png)

---

## Phase 2: Feature-to-Target Association

Because $`R(c)`$ is built from the indicators, each indicator is tested against the leave-one-out score $`R_{-k}`$ that excludes it, following the Phase 1 test matrix. A rule fixed before the tests stated that **no feature would be dropped for weak association**, since $`R(c)`$ is a heuristic, not ground truth.

- All effects are small ($`|\text{effect}| \leq 0.12`$) except supplier missing ($`r = 0.29`$), which is the mechanical coverage effect described under [Indicators and the Risk Score](#phase-2-indicators-and-the-risk-score).
- Category has a small effect (Kruskal-Wallis $`H = 1{,}300`$, $`\varepsilon^2 = 0.018`$).
- The terminated flag is inconclusive (rank-biserial −0.12, p = 0.06, 86 positives).
- Value is nearly unrelated to $`R(c)`$ ($`\rho = -0.01`$), so $`R(c)`$ is not a proxy for contract size.

**Feature-to-target association** (training data): (a) effect sizes against $`R(c)`$, leave-one-out where circular; (b) $`R(c)`$ by procurement category.

![Feature-to-target association](figures/fig3_3_target_importance.png)

---

## Phase 2: Transformations and the Pipeline

The full pipeline chains an indicator builder, a `ColumnTransformer` and an Isolation Forest. Every parameter (clip thresholds, group medians and modes, scaler statistics, encoder categories and supplier identities) is learned from the training period only.

```text
raw contracts (23 columns)
  -> IndicatorBuilder        f1, f3, f4, f5, flags, R(c); supplier identities resolved
  -> ColumnTransformer       value:  zeros as missing -> clip P1/P99 -> impute by category -> log(1 + x) -> scale
                             days:   clip P1/P99 -> impute by method -> signed log -> scale
                             method level, category (one-hot), f4, f5 (+ missing indicators), 5 flags
  -> IsolationForest         400 trees, max_samples 256, contamination not tuned
```

Standardisation was used for the VIF and PCA diagnostics. Axis-aligned Isolation Forest does not generally require feature standardisation; positive per-feature affine transformations preserve its split geometry in principle, subject to numerical implementation details. It can change the Extended Isolation Forest, because oblique splits combine inputs and depend on their relative scales; EIF was evaluated and frozen on these standardised inputs, and the pipeline is unchanged.

| Feature | Stage | Skewness | Kurtosis |
|---|---|---:|---:|
| Value | raw | 137.48 | 20,892.26 |
| | clipped, zeros imputed | 6.19 | 41.32 |
| | $`\log(1 + x)`$, standardised | −0.23 | 0.57 |
| Days to signing | raw | −8.33 | 125.08 |
| | clipped, missing imputed | −0.43 | 10.92 |
| | signed log, standardised | −1.87 | 4.34 |

For days, the signed log after clipping reduces kurtosis (10.92 to 4.34) but increases the magnitude of skew (−0.43 to −1.87). The Phase 1 skew rationale therefore does not hold for this feature. The transform is retained as planned, and a clip-only comparison is listed as a sensitivity analysis.

**Transformation stages fitted on training data.** Top: contract value. Bottom: days to signing. Spikes at the edges are clipped values; the central spike for days marks imputed medians.

![Transformation stages](figures/fig4_1_transformation_grid.png)

**Pipeline output verification.** No rows are lost in either period and no missing values remain.

| Period | Raw | After indicators | Model input |
|---|---|---|---|
| Train | 72,585 × 23 | 72,585 × 43 | 72,585 × 14 |
| Test | 36,399 × 23 | 36,399 × 43 | 36,399 × 14 |

The 14 model inputs are value, days to signing, method level, two category columns, $`f_4`$, $`f_5`$, two missing-value indicators and five flags (`zero_value_award`, `above_p99`, `below_p1`, `is_signed_pre_closure`, `is_terminated`). Synthetic tests confirm that fitted parameters do not change when test data is scored, that each test row is transformed independently of the others, and that unseen methods and categories are handled.

---

## Phase 2: Dimensionality

PCA on the 14 standardised model inputs is diagnostic only. **Eleven components are needed for 90% of the variance and twelve for 95%.** The first component explains 14.9%, and seven eigenvalues exceed one. The inputs are largely non-redundant, consistent with the maximum VIF of 2.49. The first components mix signing time with value and category (PC1), early signing (PC2) and implausibly small values (PC3). Compressing 14 inputs to 11 would save little and cost interpretability, so the original features are kept.

**PCA scree and cumulative variance** of the 14 standardised model inputs (training data):

![PCA scree and cumulative variance](figures/fig5_1_pca_scree_plot.png)

---

## Phase 2: Model Tuning and Validation

Phase 1 tuned the number of trees and the subsample size by **rank stability**: the Spearman correlation between the scores of the same validation fold under two random seeds, across five time-ordered folds. Contamination is not tuned, because the output is a ranking.

Since stability measures consistency rather than sensitivity, **synthetic anomaly injection** was added. In each validation fold, 2% of contracts were copied after all fitting and perturbed in one of two ways: value multiplied by 50, or signing moved to 200 days before tender close. The copies were scored separately against a top-5% threshold fixed on the clean validation scores, so chance recall is 0.05. Copies never enter any history, fitted parameter or clean ranking.

The selection rule was agreed before the grid was run: take the highest mean stability, treat settings within 0.005 of the best as tied, and among tied settings prefer higher mean injection recall.

| Trees | Sample | Stability | Recall (value) | Recall (date) | Mean recall |
|---:|---:|---:|---:|---:|---:|
| 400 | 1024 | 0.9928 | 0.183 | 0.732 | 0.458 |
| 400 | 4096 | 0.9922 | 0.195 | 0.603 | 0.399 |
| **400** | **256** | **0.9916** | **0.117** | **0.842** | **0.480** |
| 200 | 1024 | 0.9879 | 0.181 | 0.717 | 0.449 |
| 200 | 4096 | 0.9865 | 0.195 | 0.596 | 0.396 |
| 200 | 256 | 0.9833 | 0.116 | 0.822 | 0.469 |
| 100 | 4096 | 0.9771 | 0.191 | 0.622 | 0.407 |
| 100 | 1024 | 0.9755 | 0.183 | 0.732 | 0.457 |
| 100 | 256 | 0.9612 | 0.112 | 0.801 | 0.456 |

The four most stable settings lie within 0.005, and the rule selects **400 trees with a subsample of 256** (stability 0.9916).

**Recall differs sharply by anomaly type.** Early signing is detected with recall 0.842, about 17 times chance; value inflation only with recall 0.117. The model is therefore much less sensitive to this synthetic value perturbation. A plausible mechanism has two parts. Value enters the model clipped to the training 1st and 99th percentiles, then log-transformed and standardised across all contracts. An inflated value therefore either stays inside the ordinary range of large contracts in other categories, or is capped at the 99th percentile, where only the binary `above_p99` flag still distinguishes it. And the model has no buyer- or category-relative value feature. Subsample size trades off the two types: 256 performs better for the date anomaly, while larger samples perform somewhat better for value inflation. Injected anomalies are synthetic, so recall measures sensitivity to these distortions, not to real corruption.

**Final model.** The pipeline was refitted once on the full training period, and the top-5% threshold was fixed on training scores. In the test period, **3.1% of contracts (1,131)** exceed it, against 5.0% in training. This indicates temporal drift whose cause the data cannot attribute: test values are less often extreme, but pre-closure signing is more common. Model scores agree weakly with $`R(c)`$ (Spearman 0.145 in training, 0.219 in test); neither is ground truth, and the two capture different notions of risk. The ranked test-period scores are saved in `results/test_scores.csv`.

---

## Phase 2: Decision Log

Each Phase 1 plan against the Phase 2 execution and the evidence behind it.

| Step | Phase 1 plan | Phase 2 execution | Evidence and reason |
|---|---|---|---|
| Missingness | Tied to procurement method; supplier name and $`f_2`$ treated as MNAR | **Changed.** Treated as associated with recording year; MNAR not ruled out | Little's test rejects MCAR ($`\chi^2 = 2{,}526.8`$, df 16); Cramér's V with method ≤ 0.074 but with year up to 0.903 |
| Award criteria ($`f_2`$) | Missing criteria as an MNAR red flag in $`R(c)`$ | **Removed** from $`R(c)`$ and the model | 0.3% missing in 2018 but 98.5 to 100% from 2022: publication ceased, so absence carries no risk signal |
| Imputation | Group medians and modes | **Changed.** Value by category (zeros as missing), days and category by method; $`f_4`$ and $`f_5`$ by median with missing indicators | Year cannot be an imputation group, because test years never occur in training |
| Benford ($`f_5`$) | At least 100 earlier awards per buyer | **Changed.** Buyer-group fallback, minimum 10 | The strict rule covered 62.6% and excluded small buyers; the fallback covers 92.9% |
| Pre-closure signing | Captured only inside signed-log days | **Added** a binary flag | Keeps a compliance violation explicit: 5.4% of training and 9.0% of test contracts |
| Supplier identifier | Veto fuzzy merges with `identifier_id` | **Dropped** | 552,087 identifiers for 552,087 party rows: not a stable company identifier |
| Entity resolution | Token sort ≥ 90 within first-token blocks | **Changed.** Strip legal forms, then identical cores or core ≥ 95; no blocking; acronym rule rejected | Only 54% of merges at 90 were correct; held-out test precision 0.98 and recall 0.90, against 0.70 and 0.25 for a strict threshold. The expanded sample later gave precision 0.99 and recall 0.69 on 214 pairs |
| Single bidding ($`f_6`$) | Pending validation | **Kept out** of $`R(c)`$ | 15 of 50 processes verifiable and all 15 agree, but below the pre-specified minimum of 30; open tenders only |
| Value outliers | IQR detection; winsorise at P99, then $`\log(1 + x)`$ | **Changed.** Zeros as missing; clip at P1 and P99; $`\log(1 + x)`$; new `below_p1` flag | IQR capping would hit 12.7% (21.2% of works); an upper cap alone does not reduce skew; P1 and P99 take skew from 137.48 to −0.23 |
| Days outliers | Signed log | **Changed.** Clip at P1 and P99, then signed log | A range of −3,911 to 1,499 days widens the range of Isolation Forest split points; all 3,905 early signings stay negative |
| Collinearity | Screen $`|\rho| \geq 0.85`$, VIF > 10 | **Kept.** $`f_1`$ and $`f_3`$ excluded from the model; pre-closure flag retained | Days and $`f_3`$: $`\rho = -1.00`$; $`f_1`$ is a function of the method; maximum VIF falls from 15.74 to 2.49 |
| Target tests | Leave-one-out targets | **Kept.** No feature dropped | $`R(c)`$ is a heuristic, not ground truth; all effects ≤ 0.12 except supplier missing, $`r = 0.29`$ |
| Risk score $`R(c)`$ | Mean of available indicators, no rescaling | **Kept** for comparability; limitation reported; $`f_4`$ percentile rescaling later evaluated and not adopted | Scales differ ($`f_4`$ averages 0.005, $`f_3`$ and $`f_5`$ about 0.5), so mean $`R(c)`$ is 0.31 with three indicators against 0.26 with four |
| Scaling | StandardScaler | **Kept** | Needed for VIF and PCA; does not change the axis-aligned Isolation Forest; can change the Extended Isolation Forest, which was evaluated and frozen on these inputs |
| Pipeline | Pipeline and ColumnTransformer, fitted on training data | **Kept** | 72,585 × 23 to 72,585 × 14 (test 36,399 × 14); no rows lost, no missing values |
| PCA | Diagnostic only | **Kept.** Original features retained | 11 of 14 components for 90% and 12 for 95%, so little redundancy to remove |
| Model tuning | Rank stability, five time-ordered folds | **Extended** with anomaly injection; 400 trees, sample 256 | The four most stable settings tied within 0.005; recall broke the tie: date 0.842, value 0.117 |

---

## Phase 2: Limitations and Planned Work

**Limitations recorded at the end of Phase 2.**

- The release contains no verified corruption labels, so neither $`R(c)`$ nor the anomaly score can be validated as a measure of corruption.
- $`R(c)`$ depends on which indicators are available for a contract.
- The model is much less sensitive to inflated values than to early signing.
- Entity resolution was validated on pairs, by one labeller, on small samples; complete company renamings cannot be detected from names, and recall is measured only within the candidate pairs.
- Anomalies outside the training range are clipped, so only the binary flags carry their signal.
- $`f_6`$ could be verified for only 30% of sampled processes, all of them open tenders.
- The test period ends in August 2026, so its final year is partial.

**Planned work and what happened to it.**

| Planned after Phase 2 | Outcome |
|---|---|
| Comparison with the Extended Isolation Forest [13] | Completed; EIF selected and deployed ([Model Selection and Freeze](#model-selection-and-freeze)) |
| SHAP explanations of individual scores [14] | Completed and validated offline for the frozen test period ([Explanations](#explanations)) |
| Buyer- or category-relative value feature | Evaluated; not adopted |
| $`f_4`$ as a percentile score | Evaluated; not adopted |
| Clip-only days | Deferred; not evaluated |
| Bulk validation of single bidding with regulator records | Not completed |
| Checks of high-risk suppliers against external watchlists | Considered; not implemented |
| Itemised red-flag scorecard | Implemented in the API and the dashboard |
| Interactive review interface | Implemented as the ProcureLens dashboard |

Other model families (an autoencoder, Deep SVDD and a buyer-supplier graph model) were pre-registered but not evaluated within the project's scope.

---

## Model Evaluation Protocol

Phase 2 left a tuned Isolation Forest as the baseline. The next stage compared it with alternative models under a protocol committed before any of them ran (`model_evaluation/MODEL_EVALUATION_PROTOCOL.md`). Later changes were logged in the protocol's deviations log, never made as silent edits. Full results are in `model_evaluation/MODELS_AND_EVALUATION_SPRINT_SUMMARY.md`.

- **Validation:** five chronological folds inside the training period (2018 to 2023), seeds 0 and 1. The 2024 to 2026 test period was kept for one final evaluation of frozen choices.
- **Seed stability:** Spearman correlation between the scores of seed 0 and seed 1 on each validation fold. Required to be at least 0.95.
- **Synthetic injection recall:** copies of real contracts are distorted and the share flagged is measured. Two distortions define the primary metric: value multiplied by 50, and signing 200 days before the tender closed. Primary recall is their mean. Value multiplied by 5 is reported as a harder case.
- **Per-type guard:** no distortion type may fall more than 0.05 below the baseline, so a gain in one type cannot hide a loss in another.
- **Tie margin:** a model must lead on primary recall by more than 0.02 to rank above another.
- **R(c) weight stability:** R(c) was recomputed under 200 random indicator weightings. Its top 5% changed considerably, so R(c) is presented as an itemised scorecard rather than a single ranking.
- **Synthetic recall measures sensitivity to artificial distortions. It does not measure corruption detection.**
- **Split boundaries and temporal leakage.** Unsupervised models can still leak information from the future, through fitted statistics or history features. Two controls address this. First, every fitted component (indicator references, supplier clusters, imputation values, clip bounds, encoders, scaler, models and thresholds) is fitted on the training part of each fold, and on 2018 to 2023 for the final models. Second, history features use only awards with strictly earlier tender closing dates, with same-day awards excluded. Folds and the final split are by tender closing date. **No purge or embargo window was applied.** The controls hold in event time only. Point-in-time availability was not verified: when each record became public was not reconstructed, and some fields of a contract, such as its signing date and status, are observed after its tender closing date and can fall after the period boundary. These limits are recorded in [Limitations and Future Work](#limitations-and-future-work).
- **Scores, thresholds and calibration.** Anomaly scores rank contracts by how unusual they are. Without outcome labels they cannot be validated or calibrated as probabilities of corruption. Each model flags contracts above the 95th percentile of its own training-period scores; that threshold was fixed before the test period was scored and was never recalibrated. The dashboard's "more unusual than 97% of reference contracts" is an empirical percentile against training scores. It is not a probability of corruption or of wrongdoing.
- **Uncertainty.** Entity resolution is reported with bootstrap and exact binomial intervals; ranking stability with bootstrap and jackknife resampling; held-out recall with its sampling error. No significance test of the difference between EIF and IF was run.

**Four kinds of history, kept apart.**

| Kind | What it is | Period |
| --- | --- | --- |
| Fitted references | ECDFs, clip bounds, imputation values, scaler, encoders, supplier clusters, models and thresholds | 2018 to 2023 only; never refitted |
| Lookup history | earlier awards used by f4 and f5, with strictly earlier tender closing dates (same-day awards excluded) | grows with event time |
| Earlier test-period awards | used only as lookup history for later test contracts, never as data for fitting any reference or threshold | 2024 to Aug 2026 |
| Publication availability | when each record actually became public | **not reconstructed**: upload timestamps reflect republication, so history features may include records an auditor could not yet have seen at the time; the size of this effect is unknown |

The leakage controls therefore hold in event time. They do not establish what was available in real time.

Families compared: the Phase 2 Isolation Forest (frozen baseline), the Extended Isolation Forest (a grid of 18 settings plus an `ndim` 1 control) and reciprocal rank fusion (RRF) of R(c), IF and EIF. Two feature variants (buyer- or category-relative value; f4 as a percentile) were evaluated and not adopted. An autoencoder, Deep SVDD and a buyer-supplier graph model were deferred by a scope decision on 11 Nov and were not evaluated.

---

## Model Selection and Freeze

Fold means on the training period (`model_evaluation/MODEL_SELECTION_FREEZE.md`):

| Method | Stability | Value x 50 | Date | Value x 5 | Primary |
| --- | ---: | ---: | ---: | ---: | ---: |
| R(c) composite score | deterministic | 0.049 | 0.240 | 0.049 | 0.144 |
| Naive red-flag count | 0.598 | 0.078 | 0.746 | 0.045 | 0.412 |
| IF 400 / 256 (frozen baseline) | 0.9916 | 0.117 | 0.842 | 0.060 | 0.480 |
| EIF 400 / 256 / ndim 2 | 0.9893 | 0.181 | 0.852 | 0.070 | 0.516 |
| RRF (R(c), IF, EIF) | 0.9968 | 0.116 | 0.753 | 0.062 | 0.434 |

- **EIF grid:** `ntrees` {100, 200, 400} x `sample_size` {256, 1024, 4096} x `ndim` {2, 4}, seeds 0 and 1, plus an `ndim` 1 control reported only. Four settings tied on stability (within 0.005); primary recall selected 400 / 256 / `ndim` 2.
- **EIF ranked above the baseline:** stability passed, the per-type guard passed (value x 50 +0.064, date +0.010), and primary recall led by 0.037. EIF led on primary and value recall in all five folds.
- **Seed defect found and corrected.** isotree seeds tree *i* with `random_seed + i`, so protocol seeds 0 and 1 first shared 399 of 400 trees and stability looked like 1.0000 everywhere. Seeds are now passed as `100000 x s`; the change is logged in the protocol's deviations log ("results seen: yes") and the first run is kept as superseded.
- **RRF was not ranked above EIF:** its date recall was 0.089 below the baseline, which fails the guard. It was scored once at the final test for reporting only.
- **Deployment targets:** both models fit on the full training period in under 4 s (IF 3.94 s, EIF 3.65 s) and explain a review set in well under 30 min. Both explanation methods passed the validation checks (see [Explanations](#explanations)).
- **Decision:** deploy the EIF. Keep the IF in the dashboard as a comparison model. No threshold, feature or rule was changed by the selection.
- **Freeze:** `model_evaluation/model_freeze.json`, committed at `737d16d` on 19 Nov 2026. The final evaluation script refuses to run unless that file is committed and unchanged.

---

## Final Held-Out Evaluation

Run once on 19 Nov 2026 (13:44 to 14:00 UTC), on the 36,399 test-period contracts, with models refitted on the full training period, seed 0. It is for reporting only and changed no decision.

**Integrity checks, all passed.** The frozen IF reproduced the Phase 2 test scores and its 1,131 flagged contracts before any new result was computed.

| Model | Threshold (training P95) | Flagged | Share of test |
| --- | ---: | ---: | ---: |
| IF 400 / 256 | 0.5637 | 1,131 | 3.1% |
| EIF 400 / 256 / ndim 2 (deployed) | 0.5440 | 1,295 | 3.6% |
| RRF (reporting only) | 0.00088 | 844 | 2.3% |

Injection recall at the test 95th percentile (5% flagged, comparable with validation):

| Distortion | IF | EIF | RRF |
| --- | ---: | ---: | ---: |
| Value x 50 | 0.209 | 0.213 | 0.219 |
| Signing 200 days early | 0.677 | 0.678 | 0.616 |
| Value x 5 | 0.056 | 0.055 | 0.061 |
| **Primary** | **0.443** | **0.446** | 0.418 |

- **The validation advantage of EIF did not replicate.** At equal flagging rates the two models are practically tied (+0.003, inside the 0.02 margin). This is reported as an unfavourable result for the selection. The selection stands under the committed rules.
- **Two comparisons, two purposes.** The table above is the research comparison at an equal review budget: each model flags its own top 5% of test contracts (the test-period 95th percentile), as in validation. Operational flagging is different: the service applies each model's frozen *training* threshold, which flags EIF 3.6% and IF 3.1% of test contracts, because test scores are lower than training scores. No operational threshold was recalibrated.
- At the operational thresholds EIF has higher value x 50 recall (0.201 against 0.129), but it also flags 14.5% more contracts. Part of that gain reflects a larger review set, and the two effects were not separated.

  | At the frozen training thresholds | IF | EIF | RRF |
  | --- | ---: | ---: | ---: |
  | Value x 50 | 0.129 | 0.201 | 0.089 |
  | Signing 200 days early | 0.492 | 0.476 | 0.290 |
  | Value x 5 | 0.043 | 0.050 | 0.034 |
  | Primary | 0.311 | 0.338 | 0.190 |

- Each recall figure has a sampling error of about 0.015 to 0.017 on its own (727 copies per type). That describes each figure separately. It is not a test of the paired difference between EIF and IF, and no significance test of that difference was run. The 0.003 gap is read against the pre-set 0.02 tie margin, not as a measured effect.
- **Rank agreement:** Spearman 0.979 between IF and EIF over all contracts, but the flagged sets overlap with a Jaccard index of only 0.708. Of the 1,420 contracts flagged by either model, 1,006 are flagged by both, 125 by the IF only and 289 by EIF only, so the choice of model changes what auditors see. Both models are weakly related to R(c) (Spearman 0.219 for the IF and 0.193 for EIF).
- **Drift:** test contracts score lower than training contracts for every method, so fewer than 5% cross the training thresholds. Thresholds were not recalibrated (details below).
- **Why EIF stays deployed.** The selection rules were committed before the test, which was for reporting only. Changing the deployed model after seeing test results would turn the held-out period into a selection set. EIF was the pre-registered winner, met both deployment targets and performed about as well as the baseline on held-out data.
- **Not fully blind:** the Phase 2 baseline's test results were known before this run. The baseline's configuration was not changed, but prior exposure means the comparison cannot be called blind, and an influence on design choices made after Phase 2 cannot be ruled out.

**Face validity (descriptive only).** The project owner manually classified 91 top-ranked fold 5 validation records under a coding guide committed before coding: 44 likely data errors, 47 unexplained, 0 with a plausible legitimate reason, 0 with a publicly reported concern. These are provisional classifications, not confirmed errors, corruption labels or findings of wrongdoing, and they did not influence the model ranking. Details are in [Robustness, Drift and Error Analysis](#robustness-drift-and-error-analysis).

---

## Robustness, Drift and Error Analysis

**Stability of the rankings** (training period):

| Check | Result |
| --- | --- |
| IF model-stage bootstrap (20 resamples per fold) | mean Spearman 0.993; mean top-5% Jaccard 0.871 (worst 0.739) |
| IF quarter jackknife, fold 5 | median Spearman 0.991 (minimum 0.975); median top-5% Jaccard 0.867 (minimum 0.822); dropping the most recent quarters mattered most |
| R(c) under 200 random weightings | median Spearman 0.847, but median top-5% Jaccard 0.384 (5th percentile 0.154) |
| EIF oblique-split ablation (`ndim` 1 control) | stability 0.9921, primary recall 0.486, top-5% Jaccard 0.843 with the IF: behaves like the baseline, consistent with the gain coming from oblique splits (supporting evidence, not proof of cause) |

**What the rankings contain.** In the IF's validation top 5%, the decision-period indicator fires on 78% of contracts and pre-closure signing on 77%, so timing dominates. In R(c)'s top 5%, 43% are direct awards.

**Shortcut checks.** Two design choices guard against circular shortcuts. Indicators $`f_1`$ and $`f_3`$ are not model inputs, because they duplicate the procurement method and the signing interval ($`\rho = -1.00`$ for days and $`f_3`$). Association with R(c) is never used to select features, because R(c) is built from the same indicators. The remaining shortcut risk is in the data itself: recording errors look unusual, so they rank high (see the face-validity results below).

**Feature variants (not adopted).** Both were pre-registered on 9 Nov 2026, before any run. Both adoption rules failed, so the 14 inputs and R(c) stayed as frozen.

*Relative value* (protocol 7.3). One extra input compares a contract's log value with a training-only reference: the buyer's median (buyer-relative) or the procurement category's median and MAD (category-relative). Adoption required value x 50 and value x 5 recall each to rise by at least 0.02, primary recall not to fall, and stability of at least 0.95. Changes against the 14-input IF, fold means:

| Metric | Buyer-relative | Category-relative |
| --- | ---: | ---: |
| Value x 50 recall change | +0.040 | +0.046 |
| Value x 5 recall change | +0.010 | +0.011 |
| Date recall change | -0.030 | -0.029 |
| Primary recall change | +0.005 | +0.008 |
| Stability | 0.9895 | 0.9904 |
| Passed the adoption rule | no | no |

Value x 5 never reached the required gain, so neither variant was adopted. A gain would in any case have been weak evidence, because the feature targets exactly the injected distortion.

*f4 as a percentile within R(c)* (protocol 7.4). Adoption required the fold-averaged range of mean R(c) across the 2-, 3- and 4-indicator coverage groups to fall by at least half. It rose from 0.0854 to 0.1269 (ratio 1.486): the coverage bias reversed rather than disappeared. The ranking also changed substantially (mean Spearman 0.817 and mean top-5% Jaccard 0.314 against the original R(c)). The original f4 definition is unchanged.

These figures were checked against the original saved outputs in `results/model_evaluation/` by owner-executed, read-only inspection on 29 Nov 2026. The fold means and summary metrics were then cross-checked against the supplied original CSV and JSON files. No experiment was rerun. Byte-identical evidence copies are available under `docs/evidence/`, separate from the local generated outputs: [relative-value summary](docs/evidence/relative_value_summary.json), [relative-value folds](docs/evidence/relative_value_by_fold.csv), [f4-percentile summary](docs/evidence/f4_percentile_summary.json) and [f4-percentile folds](docs/evidence/f4_percentile_by_fold.csv).

**Drift.** The share of contracts above each model's training 95th percentile falls over time, already inside the training period:

| Period | IF | EIF |
| --- | ---: | ---: |
| Validation fold 1 | 0.088 | 0.069 |
| Fold 2 | 0.064 | 0.058 |
| Fold 3 | 0.042 | 0.041 |
| Fold 4 | 0.045 | 0.043 |
| Fold 5 | 0.035 | 0.034 |
| Held-out test (full training threshold) | 0.031 | 0.036 |

<p align="center">
  <img src="docs/images/drift_share.png" alt="Share of contracts above the training 95th percentile by fold and at the test" width="480">
</p>
<p align="center"><em>Share of contracts above the training 95th percentile in each validation fold and on the held-out test, for IF and EIF. The dashed line is the 5% design rate.</em></p>

On the held-out period, two-sample KS statistics against training were 0.150 (IF), 0.136 (EIF), 0.136 (RRF) and 0.087 (R(c)). Monthly volume falls below 1,000 contracts from April 2025 (reporting lag is possible but unverified), and nine records have closing dates in October to December 2026, beyond the stated coverage. Among months with at least 100 contracts, monthly flag shares ranged from 0.2% to 7.9% (IF) and 0.7% to 10.9% (EIF). The cause of the drift is not established; thresholds were not recalibrated, so workload should be planned from the observed share.

**Face validity by list.** The project owner made every classification decision manually, under a guide committed before coding (`model_evaluation/FACE_VALIDITY_CODING_GUIDE.md`). The 91 records are the IF top 50 and the R(c) top 50 of fold 5 validation, 9 of them in both lists; the guide asked for the list ranks to be hidden while coding. Pass 1 coded likely data errors from the record alone, with no search. In Pass 2 the owner personally conducted a limited public-web search for each remaining record, looking for contract-specific evidence. The guide set a limit of five minutes per record for that search. The coding records do not record the actual duration of each search. The guide also estimated about four to five hours for the whole coding exercise, which includes reading every record. No search changed a code. The owner's searches were made without AI assistance; the earlier wording in the frozen selection record is corrected in [deployment/STATUS.md](deployment/STATUS.md). The codes are provisional classifications, not labels and not findings of wrongdoing:

| Code | IF top 50 | R(c) top 50 | All 91 |
| --- | ---: | ---: | ---: |
| Likely data error | 36 | 13 | 44 |
| Unexplained | 14 | 37 | 47 |
| Plausible legitimate reason | 0 | 0 | 0 |
| Publicly reported concern | 0 | 0 | 0 |

**Failure regimes and gaps.** The anomaly models surface recording errors as readily as procurement risk, and value inflation within a plausible range is weakly detected. Error analysis is by time (folds, months), by distortion type, by indicator coverage and by list (IF against R(c)). Flag rates were not sliced by category, procurement method or buyer size; that subgroup analysis has not been done.

---

## Explanations

Each flagged contract carries SHAP attributions [14] showing which inputs pushed its anomaly score up or down.

| | IF | EIF |
| --- | --- | --- |
| Method | TreeExplainer [17], interventional | Permutation SHAP [18], `max_evals` = 10 x (2d + 1) |
| Background | 100 training rows, seed 0 | 100 training rows, seed 0 |
| Additivity error (final run) | 3.5e-8 | 2.9e-15 |
| Explained at the final test | 1,131 contracts in 15.4 s | 1,295 contracts in 14.5 min |

Both methods passed the pre-registered checks on the training period (605 fold-5 contracts per model):

| Check | Requirement | IF | EIF |
| --- | --- | --- | --- |
| Additivity, maximum relative error | at most 1e-6 | 2.75e-8 | 2.72e-15 |
| Correct target | identical ranks | yes | yes |
| Agreement between methods (top 3, measured on the IF) | at least 2 of 3 | reference | 2.98 |
| Stability across backgrounds, mean Spearman | at least 0.9 | 0.945 | 0.917 (smallest margin) |
| Time for the review set | under 30 min | 8.6 s | 6.9 to 7.5 min |
| Exact repeat | bit-identical | yes | yes |

Agreement between methods was measured on the IF, because the EIF has no exact reference method.

<p align="center">
  <img src="docs/images/shap_historical_example.png" alt="SHAP contribution chart for one flagged historical contract, identifiers removed" width="560">
</p>
<p align="center"><em>Validated, precomputed SHAP attributions of the deployed EIF for one flagged historical contract (research mode; identifying details removed). They describe how the frozen model scored the contract, not its legality, and are not evidence of wrongdoing.</em></p>

- Explanations describe the model, not the contract's legality.
- SHAP treats inputs as independent, which does not hold for several of these inputs.
- **Attributions are computed offline for the frozen test-period bundle only.** The live API returns scores and the indicator scorecard, not SHAP values. Newly added contracts show rule-based *screening checks* instead: facts about the record (for example a direct award) with a fixed suggested step. Screening checks are not model explanations.

---

## System Architecture

```mermaid
flowchart TB
    U["Authorised user<br/>(browser)"]
    C["Authorised API client"]
    subgraph ACA["Azure Container Apps environment, France Central"]
        D["ProcureLens dashboard<br/>Streamlit, passphrase gate<br/>auditor or research mode"]
        H[("Historical research bundle<br/>in the dashboard image:<br/>2024 to 2026 scores, SHAP")]
        S["Scoring API<br/>FastAPI, X-API-Key,<br/>schema checks"]
        M[("Frozen serving artefact<br/>in the API image, SHA-256 checked:<br/>fitted EIF and IF, preprocessing,<br/>references, thresholds, history")]
    end
    W[("Azure Blob Storage<br/>private container:<br/>cases and review events")]
    R["Private Azure Container Registry"]
    U -->|"HTTPS + passphrase"| D
    C -->|"HTTPS + API key"| S
    D -->|"HTTPS + API key<br/>(kept server-side)"| S
    D -->|reads| H
    S -->|"loads at start-up"| M
    D -->|"managed identity,<br/>conditional append"| W
    R -.->|"AcrPull managed identity"| D
    R -.->|"AcrPull managed identity"| S
```

- **Scoring API:** the only component that computes scores. It never fits, retrains or recalibrates anything.
- **Dashboard:** never fits or scores by itself. Historical views read the frozen bundle; live scores come from the API.
- **Secrets:** the API key and dashboard passphrase are read from the environment (Container Apps secrets when hosted). By design they are not written to images, the repository or application logs; this was checked by targeted searches, not an exhaustive audit.
- **Network:** both applications are externally reachable over HTTPS and protected by credentials. They are not isolated on a private network; the registry and the storage container are private.

---

## Data Integrity Check: Contract Identity

A read-only audit (November 2026) checked how contracts can be identified before the dashboard's duplicate handling was built. It is a data check, not a model evaluation, and it changed no data, model or result. The script printed counts only and was run on the owner's machine; it is not part of the repository.

**Frozen test-period table** (36,399 rows, all with unique `row_id`):

| Check | Result |
| --- | ---: |
| Distinct fingerprints of the 9 scoring inputs | 35,951 |
| Rows sharing identical scoring inputs with another row | 853, in 405 groups |
| Distinct fingerprints of the 9 inputs plus `ocid` | 36,082 |
| Rows sharing identical inputs and `ocid` | 605, in 288 groups |
| Distinct OCIDs (none missing) | 30,513 |
| Rows that share an OCID with another row | 8,937 |
| OCIDs with several rows | 3,051 |
| ... whose rows all have identical scoring inputs | 208 |
| ... whose rows differ in at least one input | 2,843 |
| Groups of identical inputs with different frozen EIF or IF scores | 0 |

Within shared OCIDs, supplier names differ in 2,403, award values in 2,667 and signing dates in 728.

**Raw release** (awards, award suppliers and contracts files): 109,163 award rows with 109,163 unique award ids across 91,547 OCIDs; no award id repeated or shared across OCIDs; every award has at most one supplier row (29,293 have none) and at most one contract row (21 have none). The joins in `src/data.py` therefore do not multiply rows, and no supplier or contract row joins to an award of another OCID.

**What follows for the system:**

- An OCID is not a contract identity: one OCID can hold several different awards. It is never used alone for duplicate checks.
- Identical scoring inputs always gave identical frozen scores, so a frozen score can be compared with a live one when the inputs match exactly.
- Identical inputs do not establish that two records are the same award. The dashboard says so and lets users separate such cases with `contract_ref`.
- Three identities are kept apart: the scoring fingerprint (9 inputs), the workspace case key (fingerprint, `ocid`, `value_currency` and an optional `contract_ref`) and the frozen `row_id`, which is preserved for all 36,399 historical rows.
- Limitation: the audit read CSV files with pandas defaults, which can turn some text into missing values. The dashboard reads uploaded files as text and follows the API's own rules instead.

---

## Serving the Frozen Model

`serving/export_artifacts.py` refits the frozen IF and EIF on the training period exactly as the final evaluation did, then saves one artefact (`models/serving_bundle.joblib`, not tracked) with metadata in `models/serving_bundle.json` (tracked, no contract records). Artefact SHA-256: `2082c9f82531e44e04fa75ae43db9e275c783762c7992c2c6c20f12d1361cb87`.

### Historical Reference and Lookup History

Supplier concentration (f4) and Benford deviation (f5) depend on a buyer's earlier awards. Two kinds of history are kept apart.

- **Fitted references (training only).** The models, preprocessing, ECDF references for f3 and the percentiles, clip bounds, imputation values, supplier clusters and both thresholds are fitted on 2018 to 2023 and never refitted.
- **Lookup history (fixed at the end of the release).** In the frozen final run, each test contract used **all awards with strictly earlier tender closing dates**, training awards and earlier test-period awards alike; awards closing on the same day are excluded. The serving artefact holds the same history: the 72,585 training awards plus the 36,399 test-period awards. It is fixed and is not updated by contracts scored later.

Ordering uses the event date (tender closing), not the date a record was published. When each record actually became public was not reconstructed, so a history feature can include records an auditor could not yet have seen at the time.

**What stays fixed.** Extending the lookup history changes no fitted state; a content hash of the fitted state is checked before saving.

### Scoring and Parity Gates

**Scoring a new contract.** Each contract is scored on its own. Incoming rows receive negative indices so they can never collide with history rows, and contracts in the same request do not see each other.

**Parity gates.** The export saves nothing unless all six gates pass:

| Gate | Check |
| --- | --- |
| G1 | Split sizes |
| G2 | Thresholds equal the frozen values exactly |
| G3 | Training scores equal the official run |
| G4 | Batch test scores, flags, percentiles and history features equal the official bundle |
| G5 | One-contract-at-a-time scoring equals the bundle on a fixed sample |
| G6 | The reloaded artefact repeats G5 bit for bit; fitted state and history unchanged |

---

## Scoring API

`serving/api.py` (FastAPI) with the schema in `serving/schema.py`.

| Route | Key required | Returns |
| --- | --- | --- |
| `GET /health` | no | `{"status": "ok"}` |
| `GET /model` | yes | model configuration, thresholds, hashes and parity results; no records |
| `POST /score` | yes | scores, percentiles, flags and the indicator scorecard for each contract |

**Request.** A JSON object with a `contracts` list of 1 to 20 contracts:

| Field | Type | Notes |
| --- | --- | --- |
| `ocid` | text or null | echoed back, not used for scoring |
| `buyer_id` | text or integer | required, read as text |
| `buyer_name` | text | required, not blank |
| `supplier_name` | text or null | null if not reported; blank text is kept |
| `value_amount` | number | required, 0 or more |
| `value_currency` | text or null | echoed only |
| `tender_mainProcurementCategory` | text or null | must be a category the frozen pipeline knows |
| `tender_procurementMethod` | text | must be a method the frozen pipeline knows |
| `status` | text or null | required key, null if not reported |
| `tender_tenderPeriod_endDate` | ISO 8601 date | from 2018-01-01; dates without a time zone are read as UTC |
| `dateSigned` | ISO 8601 date or null | null if not reported |

Unknown fields are rejected. Text is passed on exactly as sent: the frozen pipeline does its own name normalisation.

**Field count.** The schema has **11 fields**. Nine are scoring inputs. `ocid` is echoed back and `value_currency` is accepted but not used, so neither affects the score. Earlier project notes referred to "10 fields": the nine scoring inputs plus `ocid`, as used by `serving/check_endpoint.py`. The dashboard's CSV template has the 11 API fields plus an optional `contract_ref`.

**Response.** For each contract: `score_eif`, `pct_eif`, `flag_eif`, the same three for the IF, `R`, the indicators f1, f3, f4 and f5, `days_to_signing`, `method_level` and the binary flags. The reply also names the deployed and comparison models, the thresholds, a historical-reference note and the server's scoring time.

**Safeguards.**

- `X-API-Key` header, compared in constant time. Keys shorter than 16 characters stop the server at start-up.
- POST requests need a `Content-Length` header (411) and a body of at most 64,000 bytes (413).
- One scoring call at a time; the supplier-name cache is reset above 20,000 entries.
- Errors never return a traceback, and schema validation messages do not repeat the submitted values. Some errors raised while preparing a contract can quote the offending value: for example, a non-numeric buyer id is reported as `Unable to parse string "EXAMPLE-01"`. Validation errors return status 422 as `{"detail": "invalid request", "errors": [{"field": "contracts.<i>.<name>", "message": "..."}]}`.
- `/docs` and `/openapi.json` are switched off in hosted use (`TRIAGE_DOCS=0`).
- The artefact's SHA-256 is checked against `serving_bundle.json` at start-up; the server exits on a mismatch.

**Example request.** The key is read from the environment, never typed on the command line. The values below are synthetic.

```bash
curl -s https://<API_URL>/score \
  -H "X-API-Key: $TRIAGE_API_KEY" -H "Content-Type: application/json" \
  -d '{"contracts": [{"ocid": "demo-1", "buyer_id": "999999", "buyer_name": "Example County Government",
       "supplier_name": "Example Supplies Ltd", "value_amount": 1250000, "value_currency": "KES",
       "tender_mainProcurementCategory": "goods", "tender_procurementMethod": "open",
       "status": "active", "tender_tenderPeriod_endDate": "2026-03-02T00:00:00Z",
       "dateSigned": "2026-03-20T00:00:00Z"}]}'
```

The category and method values in this example (`goods`, `open`) are accepted by the running API: the same values are used by the built-in example CSV, which passed `python -m dashboard.check_example` on ARM64 and AMD64.

---

## Docker Image and Latency

- Two-stage build on `python:3.13-slim-trixie`. Debian 13 provides GCC 14; GCC 12.2 in bookworm crashed compiling `isotree` on ARM64.
- `isotree` is built from source with `DONT_SET_MARCH=1`, so the image does not depend on the build machine's CPU.
- Runs as a non-root user (uid 10001). The build context is an allowlist (`.dockerignore`): no raw data, results, notebooks, tests or environment files reach the image.
- The build fails if a shared library is missing or the models cannot score.
- **Private image.** It contains the serving artefact, which holds lookup history derived from the PPRA release. It is pushed only to a private registry, never to a public one.

**Verified on the owner's Mac:** API tests 66/66, serving core tests 38/38, schema acceptance of all 36,399 test-period contracts with 0 changed, HTTP checks 20/20, and ARM64 and AMD64 images each matching the official bundle on 50 of 50 contracts. Memory in use about 424 MiB.

**AMD64 re-check (owner's Mac, emulated, 26 Nov 2026).** The existing AMD64 API image was used unchanged (image `907586593598`); it was not rebuilt. With port 8000 bound to localhost, `python -m serving.check_endpoint --url http://127.0.0.1:8000 --n 20` matched the official bundle on 20 of 20 contracts, features included. The first health request straight after start-up returned an empty reply; later checks returned HTTP 200 and the logs showed a normal start, so allow a short warm-up before checking.

**Latency** (`benchmarks/latency_docker-arm64-1cpu-2gb.json`; Docker Desktop, ARM64, 1 CPU, 2 GB; sequential requests from one client):

| Scenario | p50 | p95 | Failures |
| --- | ---: | ---: | ---: |
| One contract per request | 134.7 ms | 149.0 ms | 0 of 100 |
| 20 contracts per request | 2,333.4 ms | 2,394.4 ms | 0 of 20 |

**Two-container resource snapshot** (owner's Mac, version 3, ARM64, each container limited to 1 CPU and 2 GiB, measured with `docker stats` after a browser session):

| Container | CPU | Memory |
| --- | ---: | ---: |
| Scoring API | 0.33% | 239.2 MiB |
| ProcureLens dashboard | 0.88% | 349.8 MiB |
| Combined | | 589 MiB |

A second snapshot (version 4.1, ARM64) used the planned cloud limits of **0.5 vCPU and 1 GiB per container**, after importing the example CSV in the browser:

| Container | Memory | Share of the 1 GiB limit |
| --- | ---: | ---: |
| Scoring API | 238.9 MiB | 23.33% |
| ProcureLens dashboard | 445.5 MiB | 43.51% |

Both containers were healthy and the dashboard health endpoint returned HTTP 200. A third snapshot used the **AMD64** images under emulation, again at 0.5 vCPU and 1 GiB each:

| Container | CPU | Memory | Share of the 1 GiB limit |
| --- | ---: | ---: | ---: |
| Scoring API | 0.60% | 474.1 MiB | 46.30% |
| ProcureLens dashboard | 1.31% | 340.5 MiB | 33.25% |

All figures are runtime snapshots, not peak measurements or cloud benchmarks; the AMD64 ones ran under emulation on ARM64. The allocation of 0.5 vCPU and 1 GiB per application worked locally for both architectures and was later used on Azure (see [Deployment](#deployment)).

Cloud latency: see [Deployment](#deployment).

---

## Auditor Dashboard

**ProcureLens** is a Streamlit application (`dashboard/app.py`) behind a shared passphrase. When hosted it fails closed: without a valid passphrase configured, nothing opens and no record is loaded. It never fits, scores or explains anything itself.

The dashboard has two perspectives at the same address, using the same scoring API, frozen models and persistent workspace:

- **Auditor mode (default): the product for procurement oversight staff.** Review queue, contract import, live scoring of single contracts, screening checks with suggested review steps, human review decisions, persistent review history, exports, and Help & About.
- **Research mode: a supplementary view for inspecting research evidence.** Adds historical contract rankings, validated precomputed SHAP explanations, the IF and EIF comparison, frozen-against-live scoring, and methodology and limitations.

Only the administrator switches modes, through the `TRIAGE_MODE` setting. It is a display setting, not access control or data isolation. Changing it updates the application configuration and may briefly interrupt access; the Blob-backed workspace was retained across the verified changes.

<p align="center">
  <img src="docs/images/procurelens_review_history_ex002.png" alt="Review history of fictional contract EX-002 with three accepted entries" width="820">
</p>
<p align="center"><em>Review history of fictional contract EX-002 on Azure: three accepted, append-only entries with their original times. A stale concurrent review was refused and does not appear.</em></p>

<details>
<summary><strong>Development and verification history of the dashboard (versions 2 to 4.3)</strong></summary>


**Verified on the owner's Mac (version 2, 26 Nov 2026).** Automated tests 137/137 (workspace and store 66/66, research area 28/28, workspace app 43/43). With the real ARM64 scoring API running in Docker (`/health` 200), three fictional contracts were imported and scored by the frozen models: DEMO-003 prioritised (signed before the tender closed), DEMO-002 prioritised (direct award) and DEMO-001 not prioritised. The review workflow, duplicate prevention, historical cases, model comparison and About pages were checked in the browser. A historical record compared with the live service matched the frozen run for both models (EIF 0.712759, IF 0.728552), and the model artefact check passed.

**Verified on the owner's Mac (version 3, 26 Nov 2026).** Automated tests 162/162 (workspace 72/72, Blob backend 15/15, research area 28/28, workspace app 47/47), no broken dependencies. The ARM64 dashboard image built in 84.4 s (859 MB on disk, 193 MB content). In a two-container test (dashboard and scoring API on a private Docker network) the passphrase login, the empty start, the temporary-storage notice, the readable SHAP labels, "Not reported" for missing values, the separated model comparison and the updated About page all worked, and a historical record again matched the live service for both models (EIF 0.712759, IF 0.728552) with the artefact check passing.

**Bug found in that test and fixed in version 4.** The built-in example CSV used text buyer ids (`EXAMPLE-01`). The dashboard accepted them, but the frozen pipeline converts `buyer_id` with `pandas.to_numeric` to `int64` (`serving/core.py`; `buyer_kind` in `models/serving_bundle.json`) and refused all seven contracts. The mocked API in the tests had not reproduced that conversion. Version 4 uses numeric fictional ids (900000001 to 900000003). It accepts only buyer ids made of 1 to 18 ASCII digits, which the pipeline converts exactly; text, decimals (7.5 would silently become 7), exponents, signs and spaces are refused with a field-specific message. Leading zeros follow the frozen semantics (0042 is buyer 42): the id is sent exactly as typed, and fingerprinted as the number the model reads. A regression test runs the pipeline's own input preparation on the example CSV, and `python -m dashboard.check_example` checks it against the real running service.

**Verified on the owner's Mac (version 4.1, 26 Nov 2026).** Automated tests 173/173 (workspace 77/77, Blob backend 15/15, research area 28/28, workspace app 53/53). Against the real scoring API, `python -m dashboard.check_example` passed: all seven fictional contracts were scored with no failures (three prioritised), the frozen artefact and thresholds were verified, and none of the example buyer ids appears in the frozen test-period table. The ARM64 dashboard image rebuilt in 4.2 s (image `00294ab7647f`, 859 MB on disk, 193 MB content). In the browser, the downloadable example CSV imported directly, all seven cases appeared in the workspace and contracts with several flags showed several indicator chips.

**AMD64 dashboard check (owner's Mac, emulated, 26 Nov 2026).** The dashboard image built for `linux/amd64` in 92.2 s (13 of 13 steps; image `4dd2d47f861b`, 196 MB content). With the API image above, both at 0.5 vCPU and 1 GiB, both containers were healthy and the dashboard health endpoint returned HTTP 200. `python -m dashboard.check_example` passed: 7 of 7 contracts scored, none invalid, failed or pending; 3 prioritised and 4 not, with the same EIF percentiles and decisions as on ARM64; artefact hash and frozen thresholds verified; no example buyer id in the frozen test-period table. These are emulated local results, not native Azure performance. A full manual browser walk-through on AMD64, including the historical comparison, has not been recorded separately.

**Version 4.2: auditor-first interface (29 Nov 2026).** The review pages were rewritten to be usable by procurement auditors without specialist machine-learning knowledge:

- plain wording, with no model names, scores, thresholds or indicator codes on the main view;
- a "Review priority" panel;
- screening checks, each with a suggested next step;
- technical details and the audit record in a collapsed section on each contract page.

Research material moved into a separate "Research and evaluation" section. No model, threshold, feature, API, storage or export format changed. Version 4.1 remains the tested fallback.

**Version 4.3: display modes (29 Nov 2026).** The final interface change. A setting, `TRIAGE_MODE`, chooses what the navigation shows:

- `auditor` (default): Review queue, Import contracts, Score one contract and Help & About;
- `research`: the same four pages plus the historical cases (with SHAP), model comparison and methodology pages, and a "Research demonstration mode" label in the sidebar.

Any other value stops the application with a message. In auditor mode every route to a research page is guarded: a stale session or a button pointing to one falls back to the review queue, and the "open historical case" button is not shown.

This is a display configuration, not access control or data isolation. The research pages read only the frozen bundle that ships with the image, and anyone who can run or reconfigure the application can turn them on. Who may open the application at all is still decided by the passphrase.

**Verified on the owner's Mac (version 4.3, 29 Nov 2026).** Tests 185/185. The dashboard images were rebuilt; the API image was not:

- ARM64 dashboard `79e98250287f`, built in 2.9 s;
- AMD64 dashboard `d560b506eb43`, built in 2.2 s;
- frozen AMD64 API image unchanged (`907586593598`).

The short build times reflect cached layers. In auditor mode the browser showed the four intended pages. Live scores from the frozen API, screening checks and suggested steps were presented on the contract pages. Versions 4.2 and 4.1 are kept as fallbacks. The research-mode walk-through, the example check against the real API and resource figures were later recorded on Azure (see [Deployment](#deployment)). This is the final interface; no further development is planned.

Auditor-mode pages no longer repeat the training period. The priority panel reads "More unusual than 97% of reference contracts". A short notice keeps the August 2026 end of the historical data. Help & About explains, in a few lines, that reference contracts are 2018 to 2023 awards, that history runs to August 2026, that added contracts never update either, and how temporary storage behaves. Research mode keeps the full scientific detail. The scoring method, the percentages and the storage logic are unchanged. Versions 4.2 and 4.1 remain fallbacks.

</details>

**Review** (default landing page): review queue, import contracts, score one contract, and Help & About.

- Starts empty. Only contracts imported or scored by users appear, and every count comes from stored records. Workspace pages note that the historical data ends in August 2026 and is not updated by added contracts; Help & About gives the 2018 to 2023 reference period.
- CSV import from a template (at most 500 rows and 1 MB). Files with unknown or missing columns are refused whole. An empty cell means "not reported" (null); the token `[empty]` means text that was reported but is empty; spaces are kept exactly. The same rules apply in the single-contract form. These are the three cases the frozen API treats differently.
- Each case records who added it (a self-declared name) and the model provenance read from the authenticated `/model` endpoint. Scoring stops unless the service reports every provenance field, the frozen artefact (SHA-256 `2082c9f8…`), EIF as deployed and IF as comparison, and exactly the frozen thresholds (EIF 0.5439721468420403, IF 0.5637224653931433), and unless every scoring reply carries the same thresholds.
- Exact re-imports are skipped safely. Rows without a `contract_ref` that match a workspace case, including ones with the same OCID, are listed as ambiguous so a user can add a reference if they are different awards.
- The import page offers a blank template and a fictional example file (seven contracts covering a direct award, early signing, missing and empty supplier names, and two awards under one OCID).
- `buyer_id` must be digits only, because the frozen pipeline reads it as a whole number; leading zeros are ignored by the model.
- Indicators appear as separate amber chips in both the workspace queue and the historical list (Streamlit's native read-only list column), so they are never cut into one truncated string. A contract with several active flags shows one chip for each; a regression test checks a row with three. In a narrow cell the last chip can still be clipped; the column can be widened, and the case page always lists every indicator in full. The full sentence for each indicator is on the case page. The tender closing date has a fixed-width column.
- A historical comparison with the live service checks both the `/model` answer and the scoring reply's own model metadata before showing a result.
- Requests are grouped into batches of at most 20 whose **encoded** body is at most 64,000 bytes, the API's limit.
- Retry policy: a validation error with row numbers drops those rows and resends the rest once; one without row numbers resends contracts one at a time; 401, 411 and 413 stop the import; a server error or timeout is retried once after a pause, then the import stops with the remaining contracts kept for a resume.
- Each case is stored with an event id fixed before the first write. A retried write reuses it, so a lost storage reply cannot create a duplicate. Importing the same file again adds nothing twice.
- Duplicates: a row is a duplicate only if its scoring inputs, `ocid`, `value_currency` and `contract_ref` all match; exact re-imports are skipped. Identical scoring inputs with a different OCID, currency or `contract_ref` become separate cases, with a warning that their scores will be identical. Identical rows in one file, and matches with no OCID or `contract_ref`, are flagged as ambiguous. None of this changes the score or the nine-field fingerprint used for historical matching.
- Two imports of the same file at the same time store each case once. The second import reports those contracts as added by another import, not as its own.
- Each contract page shows, in this order:
  - priority and review status in words and icons (not colour alone);
  - a "Review priority" panel ("Prioritised for review. More unusual than 97% of reference contracts"), with a note that the percentage is not a probability of wrongdoing;
  - the screening checks that fired, each with a fixed suggested next step (for example "Direct award. Confirm the justification for direct procurement."), labelled as separate from the model;
  - the record's timing, supplier-share and digit-pattern observations in plain words.

  The suggested steps are fixed per check and never derived from the score; no new threshold or risk category exists.
- An "In historical data" panel (in v4.2, "Earlier evaluation record") appears only when relevant. In research mode it also offers to open the matching historical case:
  - for identical details, it states that earlier and today's scores were compared and match (or that they differ), and that identical details do not prove the same award;
  - for the same OCID with different details, no earlier score is shown.
- Model scores and thresholds for EIF and IF, provenance, the full match table and the audit record are in a collapsed "Technical details and audit record" section. Live results carry no SHAP values.
- Signing chronology is described from the original dates. If the recorded days to signing or the early-signing flag disagree with those dates, the page says so and corrects nothing.
- Reviews are append-only events with a self-declared reviewer name. A review based on an out-of-date view of the case is refused and the newer review is shown.
- Pending view by default; completed cases (cleared or escalated) stay stored and can be shown. Filters: tender closing date, date added, buyer, method, category, status, indicators, prioritised only.
- Exports (cases, reviews, raw events) neutralise text that a spreadsheet would read as a formula. Reviewer and importer names are labelled as self-declared, and each case carries the model artefact hash.

**Research and evaluation** (read-only, shown only with `TRIAGE_MODE=research`): historical cases, model comparison, methodology and limitations. It supports scientific review of the work; hiding it is a display setting, not access control.

- The frozen 2024 to 2026 ranking with validated SHAP attributions for flagged contracts, the indicator scorecard and the training-history comparison. No review form. All 14 transformed input names (such as `flags__above_p99` or `history__f4_supplier_concentration`) are shown with plain labels, and missing values read "Not reported"; both are display changes only.
- "Compare with the live scoring service" sends a historical record unchanged to the API and shows frozen and live scores side by side. Nothing is stored.
- The model comparison reports the held-out tie and its caveats, citing the evaluation records. It keeps the equal-budget research comparison (5% each) apart from operational flagging at the frozen thresholds (EIF 3.6%, IF 3.1%).
- Methodology and limitations separates fitted references (training only) from the serving history used by f4 and f5 (strictly earlier awards in the release, including earlier test-period awards), states that the release ends in August 2026 and is not updated by imports, and describes face-validity codes as likely data errors, not confirmed ones.

**Storage.** Append-only JSON-lines events behind one interface with two backends. *Local* (default): a file with a lock; in the hosted demo it is temporary container storage, cleared on restart. *Blob* (`TRIAGE_STORE=blob`): one Azure append blob reached through a managed identity, with no keys or connection strings. Each blob write is conditional on the blob's current length, so concurrent writers cannot interleave, and a retried event id is recognised. The Blob backend is tested against an in-memory double and has been enabled on Azure (see [Deployment](#deployment)). Append-only behaviour is enforced by the application; the blob is not an immutable or cryptographically tamper-proof ledger. Export and deletion of workspace data are part of the decommissioning procedure in `deployment/AZURE_DEPLOYMENT.md`.

**Tests.**

- Version 4.1 on the owner's Mac: 173/173 (workspace logic and store 77/77, Blob backend 15/15, research-area app checks 28/28, workspace app checks 53/53), plus the real-service example check.
- Version 4.2 on the owner's Mac: 177/177 (workspace logic and store 79/79, Blob backend 15/15, research-area app checks 28/28, workspace app checks 55/55), after a test fix that compares the date filter with the UTC date rather than the local date near midnight. The v4.2 dashboard images were built on the owner's Mac: ARM64 `88c80d62ac9f` (59 s), AMD64 `a882a5457e13` (61 s). Both are retained as fallbacks.
- Version 4.3 on the owner's Mac (29 Nov 2026): 185/185 (workspace logic and store 79/79, Blob backend 15/15, research-area app checks 28/28 run in research mode, workspace app checks 63/63 covering both modes, the route guards and the UTC date fix). The same counts were seen in the development sandbox.
- Fresh clean clone and environment (29 Nov 2026): 339/339 across nine test files, Python 3.13.18, macOS ARM64. Cloud results are in [Deployment](#deployment).

**Design compromises.** The theme uses Streamlit's own options (colours, badges, bordered panels), not custom CSS, so it survives Streamlit updates. Amber text on white fails contrast guidance, so amber is used for badge and cell backgrounds with dark text. A CSV cell cannot tell "not reported" from empty text, so empty text is written as `[empty]`. Streamlit's fixed space above page titles is left as it is, because changing it needs custom CSS. The frozen dashboard bundle is stored as CSV, which turns an empty supplier name into a missing one; such a historical record can therefore not match an import that uses `[empty]`.

---

## Deployment

Both applications are deployed on Azure Container Apps and were verified on 29 Nov 2026 with the checks below. Results are as observed by the owner; nothing in this section is an estimate unless it says so. The dashboard address is given under [Live Demonstration](#live-demonstration). The API address and all credentials are shared privately and are not in this repository. Operational records and the step-by-step deployment and decommissioning procedures are in `deployment/STATUS.md` and `deployment/AZURE_DEPLOYMENT.md`.

### Configuration

| Item | Value |
| --- | --- |
| Platform | Azure Container Apps environment `cae-procurelens` (consumption workload profile), resource group `rg-procurelens`, France Central, Azure for Students subscription |
| Images | uploaded unchanged to the private registry `acrprocurelensab3a47` (Basic; admin user and anonymous pull disabled). API digest `sha256:907586593598bfef20cfd4e645b51a379fe403232cf90a252541ce0566ceac7f`; dashboard digest `sha256:d560b506eb430c9b41cfeb488a42d75c4334c3058d813b9669cb3234ca1d9fd9`. Neither image was rebuilt for the cloud |
| Resources | 0.5 vCPU, 1 GiB memory and 2 GiB ephemeral storage per application; minimum and maximum replicas 1 |
| Ingress | external HTTPS for both applications; insecure HTTP disabled. The services are externally reachable and credential-protected, not isolated on a private network; the registry and the storage container are private |
| Image pulls | user-assigned identity `id-procurelens-pull` with AcrPull on the registry only |
| Secrets | API key and dashboard passphrase as Container Apps secrets; by design not written to images, the repository or application logs (checked by targeted searches, not an exhaustive audit) |
| API | `/docs` and `/openapi.json` disabled (`TRIAGE_DOCS=0`); `X-API-Key` on every route except `/health` |
| Dashboard | hosted mode (fails closed without a passphrase); display mode set by the administrator through `TRIAGE_MODE` (a display setting, not access control). **Auditor mode is the default**; research mode is switched on separately to show the scientific evidence |
| Workspace storage | Azure Blob Storage, see below |

### Persistent workspace storage

- StorageV2 account, Standard LRS, France Central, with one private container.
- Shared-key authentication disabled, anonymous blob access disabled, HTTPS required, minimum TLS 1.2.
- A dedicated user-assigned identity, `id-procurelens-dashboard`, holds Storage Blob Data Contributor at the scope of that one container (verified). Both the pull and the storage identities are attached to the dashboard (verified), and `AZURE_CLIENT_ID` names the storage identity explicitly.
- Enabled through environment settings only (`TRIAGE_STORE=blob`); no image was rebuilt.
- The temporary workspace was exported before the switch. The persistent workspace starts empty; the seven fictional example contracts were imported again. The earlier records cannot be loaded into the blob, which is a documented limitation of the switch, not a defect.
- Append-only behaviour is enforced by the application. The storage role could delete or overwrite the blob, so this is not an immutable or tamper-proof audit ledger.

### Verified cloud results (29 Nov 2026)

**Scoring API.**

| Check | Result |
| --- | --- |
| Provisioning and running state; deployed digest | Succeeded, Running; digest matches the upload |
| `/health` over HTTPS | 200, `{"status":"ok"}` |
| `/health` over plain HTTP | 301 redirect |
| `/model` without a key, with a wrong key, with the right key | 401, 401, 200 |
| `/docs` without a key; `/docs` and `/openapi.json` with a key | 401; 404 and 404 |
| Authenticated request of 70,000 bytes | 413 |
| Parity with the official frozen bundle (`python -m serving.check_endpoint`) | 50/50 random held-out contracts and 20/20 whitespace-sensitive cases: 70/70, features, EIF scores and flags equal, no failed checks |
| Fictional example check (`python -m dashboard.check_example`) | passed against both the local and the Azure API: 7 scored, 3 prioritised, 0 failures, 0 pending; artefact fingerprint and both thresholds (EIF 0.5439721468420403, IF 0.5637224653931433) verified |

The parity checks are inference consistency checks against the frozen bundle. They are not a new model evaluation, and the held-out evaluation was not rerun.

**Dashboard.**

| Check | Result |
| --- | --- |
| Provisioning, `/_stcore/health` | Succeeded, 200 |
| Wrong passphrase; right passphrase | refused; accepted |
| Auditor mode | the four intended pages; seven fictional contracts imported and scored, review statuses recorded |
| Persistence on Blob | records, review notes and original review times unchanged after the application was stopped (`runningStatus` Stopped) and started again |
| Duplicate import | the same CSV again: 7 rows read, 7 skipped as already in the queue, 0 invalid, 0 ready to score |
| Review conflict | two browser sessions on fictional contract EX-002: session B saved "In progress" (the third review event); session A's stale "Completed: cleared" was refused and the newer review was shown; B's review was kept |
| Research mode | after the switch: all seven workspace contracts and their statuses kept; historical cases, precomputed SHAP charts and descriptions, model comparison and methodology pages shown; Blob storage still active; scoring service reachable |
| Review history after the switch | EX-002 shows its three accepted entries with their original times: Awaiting review (08:13 UTC), In progress (08:13 UTC), In progress (08:29 UTC, session B's accepted review); session A's refused review does not appear (screenshot) |
| Return to auditor mode (29 Nov) | owner confirmed the interface worked; desktop screenshots show the four navigation entries, fictional EX-002 in progress, its priority and screening checks, and the three accepted review entries with their original times. The desktop historical SHAP chart was also captured in research mode without case identifiers |
| Mobile access (Android, Wi-Fi, screenshots) | all seven pages in research mode; seven fictional contracts (six awaiting review, one in progress, none completed, three prioritised); Blob shown as the active back end; scoring service healthy; historical comparison started from the phone matched (EIF 0.712759, IF 0.728552) with the artefact fingerprint verified |
| Mobile access (iPhone, Chrome, mobile data) | successful access, as reported by the owner; no screenshots |
| Frozen against live (historical case) | EIF 0.712759 frozen and live; IF 0.728552 frozen and live; equal at the six decimals shown; artefact provenance verified |

The review-conflict test verifies the application's optimistic concurrency check. Simultaneous low-level appends to the blob were tested only against an in-memory double, not in the cloud.

**Restart behaviour.** A revision restart was refused: Azure returned an error stating that Express environments do not support revision restart, and the `latestReadyRevisionName` query returned an empty value (the active revision was `procurelens--latest`). The environment type was not investigated further. The application-level stop and start (REST API, version 2026-01-01) worked and was used for the persistence test. The deployment guide now uses that procedure.

**Latency** (`benchmarks/latency_azure-francecentral-0.5cpu-1gib.json`, measured 29 Nov 2026, 07:57 UTC): sequential requests from one client on the owner's Mac, a new connection per request, five untimed warm-up requests per scenario, held-out contracts (seed 2), 289.1 s in total.

| Scenario | Timed requests | Client p50 | Client p95 | Client p99 | Server p50 | Server p95 | Failures |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| One contract per request | 100 | 717.6 ms | 819.2 ms | 819.7 ms | 247.1 ms | 257.0 ms | 0 |
| 20 contracts per request | 20 | 8,354.1 ms | 8,791.6 ms | 8,803.4 ms* | 7,786.4 ms | 8,298.7 ms | 0 |

\* With only 20 timed batch requests, the p99 is effectively the maximum (8,806.4 ms) and should not be read as a stable tail estimate.

- These figures describe this sequential workload only, not concurrent capacity.
- Client time includes the network path from the owner's location, TLS set-up for each new connection and request handling; the parts were not measured separately.
- The local Docker benchmark (1 CPU, 2 GB) is not directly comparable: it ran on the same machine as the client and with twice the CPU. Its server-side p50 was 132.4 ms for one contract and 2,330.8 ms for 20.
- The cause of the slower batch scoring on Azure was not measured.

**Resource use** (Azure Metrics, one-hour windows, one-minute granularity, maximum aggregation). The windows were not aligned with the benchmark, so these are observed monitoring values, not peak-load measurements.

| Metric | API | Dashboard |
| --- | ---: | ---: |
| CPU | 0.004 cores | 0.13 cores |
| Memory working set | 419.4 MB | 493.4 MB |

**Cost.** An Azure billing view on 29 Nov showed USD 0.37 for Container Registry and USD 0.05 for Container Apps, USD 0.42 in total, with USD 99.58 of student credit remaining. It predates the storage account, and Azure billing can lag. The pre-deployment estimate (about USD 13 expected, about USD 31 if both applications were always active, over the planned demonstration period; see `deployment/AZURE_DEPLOYMENT.md`) remains an estimate. A USD 25 monthly budget is configured. Costs after the storage account was added have not been measured.

**Security scope.** These are targeted functional checks, not a penetration test or a security audit. Both applications have external HTTPS addresses protected by application-level authentication (API key, shared passphrase); there is no private-network isolation. No claim of comprehensive security testing or production readiness is made.

### Kinds of evidence

| Kind | What it covers |
| --- | --- |
| Fresh clean clone | 339/339 checks across nine test files, from a fresh clone and a new environment on the owner's machine (29 Nov 2026) |
| Development environment | earlier test runs on the owner's machine (for example `test_final_eval.py` 50/50 and the research test files), not repeated in the clean clone |
| Inference parity against Azure | 70/70 contracts matched the official frozen outputs |
| Targeted operational and security checks | the API and dashboard checks above; not a penetration test or security audit |
| Owner-reported observations | for example the iPhone access; recorded as reported, without screenshots |
| Not verified | listed in [Limitations and Future Work](#limitations-and-future-work); no claim is made |

The versioned project snapshot is tagged `submission-2026-11-29` (commit `4d3e653`). Later documentation, including the verified deployment record, was added in separate commits; the tag was not moved.

---

## Limitations and Future Work

### Scientific limitations

- **No ground truth.** The dataset used contains no verified corruption labels, so neither R(c) nor the anomaly scores can be validated as measures of corruption. Synthetic recall measures sensitivity to artificial distortions only.
- **Synthetic anomalies are simple.** The injected distortions (value x 50, value x 5, signing 200 days early) are single-field changes to copies of real contracts. Real irregularities can be subtler or combine several fields.
- **Weak on value inflation.** Value x 5 recall is near chance for every model, and value x 50 recall is about 0.21 at the test. Clipping at the training 99th percentile and the absence of a relative-value input are the likely reasons; the relative-value variants tested did not pass their adoption rule.
- **Held-out tie and prior exposure.** EIF's validation lead did not replicate on the held-out period, and the baseline's test results were known from Phase 2, so the comparison is not fully blind.
- **Entity resolution.** Recall is 0.690 on 214 labelled pairs and covers candidate pairs only; all labels come from one person. Missed merges can understate supplier concentration (f4); the effect on the rankings was not quantified.
- **R(c) coverage bias.** R(c) depends on which indicators are available for a contract, and its top 5% changes considerably under different weights.
- **Drift and frozen thresholds.** Scores fall over time, already inside the training period, so fewer than 5% of test contracts cross the training thresholds (EIF 3.6%, IF 3.1%). Thresholds are deliberately not recalibrated; review workload should be planned from the observed share. The cause of the drift is not established.
- **Event time, not publication time.** Leakage controls order records by tender closing date, and no purge window was applied. When each record actually became public was not reconstructed, so history features may use records an auditor could not yet have seen, and fields observed after tender closing (such as the signing date) can fall after a period boundary. Point-in-time availability was not verified.
- **Data errors rank high.** 44 of 91 top-ranked records were provisionally classified as likely data errors, so part of the review queue is data-quality work.
- **No subgroup slicing.** Flag rates were not analysed by procurement category, method or buyer size.
- **Single bidding (f6) unvalidated.** Only 15 of 50 sampled processes could be verified, below the pre-set minimum of 30, so f6 is not used.

### Operational limitations

- **Fixed historical reference.** Scores for contracts after August 2026 are relative to 2018 to 2023, and the lookup history ends with the release. A new contract's buyer history does not include awards outside the release. There is no retraining.
- **Explanations are offline only.** SHAP attributions exist for the frozen test-period bundle. Live scores carry the indicator scorecard and rule-based screening checks, not SHAP values.
- **Identity.** OCIDs are not unique contract identities, so historical matching uses the nine scoring inputs. Identical inputs do not prove two records are the same award.
- **Shared access.** One passphrase and one API key; reviewer names are self-declared. Both applications are reachable on the internet over HTTPS behind application-level authentication, not a private network. Security testing was targeted, not a penetration test or audit.
- **Audit record.** Append-only behaviour is enforced by the application, not by the storage; the workspace is not a tamper-proof ledger.
- **Concurrent storage writes.** The application's optimistic concurrency check was verified on Azure. Simultaneous low-level blob appends were tested only against an in-memory double, not in the cloud.
- **Mobile use.** Checked on one Android phone (screenshots) and one iPhone (owner-reported). On narrow screens some tables need horizontal scrolling; the SHAP bars did not appear in the Android screenshots, though the text explanations did; the Android phone had loading problems on its cellular connection, cause not established; imports and new scoring were not tested from a phone. Full mobile compatibility is not claimed.
- **Latency and capacity.** Latency was measured for one sequential client. Concurrent capacity was not measured, and the cause of slower batch scoring on Azure was not investigated.
- **Restart method.** Revision restart is refused in this Azure environment; the application is stopped and started instead.
- **Data governance.** Publisher permission for hosting and redistribution has not been verified (see [Data Governance](#data-governance)).

### Future work

These items were considered during the project but are outside its completed scope. None is in progress.

- Subgroup analysis of flag rates by category, method and buyer size, using the frozen outputs.
- Reconstructing publication times, so that history features reflect what was available in real time.
- A relative-value or category-aware representation of contract value, evaluated under a new pre-registered rule.
- The pre-registered but unevaluated model families: an autoencoder, Deep SVDD and a buyer-supplier graph model.
- Bulk validation of single bidding with regulator records.
- Screening high-risk suppliers against external watchlists (World Bank Debarred Firms, Kenya Gazette, OpenSanctions), as context for reviewers rather than as model inputs.
- A threshold policy for drift, such as periodic review of the flagged share against reviewer capacity.

---

## Repository Structure

This guide lists every important file, what it does and why it is kept. Methods and results are explained in the sections above; this section only points to them.

```text
kenya-procurement-triage/
├── README.md, requirements.txt, .gitignore
├── Dockerfile, .dockerignore                      # scoring API image
├── Dockerfile.dashboard, Dockerfile.dashboard.dockerignore, .streamlit/   # dashboard image
├── phase1_strategy/          # Phase 1 report and raw-data overview
├── phase2_implementation/    # Phase 2 report and analysis notebook
├── data/                     # raw/ and processed/ (not tracked), labels/ (14 sampling and labelled files)
├── src/                      # shared pipeline package
├── figures/                  # charts generated by the Phase 1 and Phase 2 code
├── model_evaluation/         # protocol, freeze record and evaluation scripts
├── models/                   # metadata of the fitted artefacts (artefacts not tracked)
├── serving/                  # scoring core, API and serving checks
├── dashboard/                # ProcureLens application
├── tests/                    # 17 self-running test files
├── benchmarks/               # latency measurements
├── deployment/               # operational status and Azure procedures
└── docs/                     # Final report, README images and reviewed aggregate evidence
```

Not tracked: `data/raw/`, `data/processed/`, `results/`, `workspace_data/`, `*.joblib`, `*.csv.gz` and `.env` files. Fitted artefacts and record-derived bundles are kept only on the owner's machine and in private images. The empty `.gitkeep` files keep folders that the code expects.

### Root files

| File | What it does | Why it is kept |
| --- | --- | --- |
| `README.md` | The full project account (this file) | Central documentation |
| `requirements.txt` | Research environment. Pinned except `rapidfuzz>=3.9` and `jupyter>=1.0`; the two image requirement files pin exact versions | Step 1 of [How to Reproduce](#how-to-reproduce) |
| `.gitignore` | Keeps raw data, results, artefacts, workspace records and secrets out of Git. Allows only the CSVs in `data/labels/` and the two named CSVs in `docs/evidence/` | Data protection |
| `Dockerfile` | Two-stage build of the scoring API image; non-root user, health check, build fails if the artefact cannot score | Rebuilds the deployed API ([Docker Image and Latency](#docker-image-and-latency)) |
| `.dockerignore` | Allowlist: only 17 named files reach the API build | Keeps data, results, notebooks, tests and `.env` out of the image |
| `Dockerfile.dashboard` | Build of the dashboard image with the frozen bundle; fails if a bundle hash differs. Its defaults use temporary workspace storage; on Azure, Blob storage is switched on through environment settings (`TRIAGE_STORE=blob`), without a rebuild | Rebuilds the deployed dashboard |
| `Dockerfile.dashboard.dockerignore` | Allowlist for the dashboard build: the 14 application modules, the dashboard requirements file, `config.toml` and the five bundle files | Same purpose as `.dockerignore` |
| `.streamlit/config.toml` | Dashboard server settings (localhost only, 1 MB uploads, no usage statistics) and theme | Copied into the dashboard image |

### `phase1_strategy/` and `phase2_implementation/`

| File | What it does | Why it is kept |
| --- | --- | --- |
| `phase1_strategy/Phase1_Strategy_Report.pdf` | Phase 1 report: raw-data audit and preprocessing strategy | Record of the original design |
| `phase1_strategy/data_overview.py` | Reads the raw release, prints the Phase 1 statistics and writes the six `figures/eda_*` charts | Reproduces [Phase 1: Data Overview](#phase-1-data-overview) (B2) |
| `phase2_implementation/Phase2_Implementation_Report.pdf` | Phase 2 report: implementation and audit of the design | Record of the implemented method |
| `phase2_implementation/notebooks/pipeline_execution.ipynb` | Phase 2 analysis, executed top to bottom: missingness, indicators, entity resolution, single bidding, outliers, collinearity, target tests, pipeline, PCA and tuning. Writes the eight `figures/fig*` charts, `results/test_scores.csv` and five sampling files in `data/labels/` (see B3) | Evidence for every Phase 2 decision. Its saved outputs include local file paths and a few record-level rows |

### `data/`

`data/raw/` holds the downloaded release and `data/processed/` is a placeholder; neither is tracked. `data/labels/` holds the samples drawn for manual checking and the owner's manual labels. Samples were drawn by code with fixed rules or seeds and committed before labelling; the owner labelled each one personally. Labels for entity resolution used the names and targeted web searches; the single-bidding check used the public procurement portal.

| File | Contents | Selection and labelling | Used by |
| --- | --- | --- | --- |
| `entity_pair_strata.csv` | Candidate-pair counts per stratum (no records) | Strata of the Phase 2 development sample | notebook |
| `entity_pairs_to_label.csv` | 200 supplier-name pairs, unlabelled | Stratified by similarity band and supplier volume | notebook (writes it) |
| `entity_pairs_labelled.csv` | The same 200 pairs with the owner's labels; 184 decidable | Labelled without similarity scores | notebook, `er_expanded.py` |
| `entity_pair_fresh_strata.csv` | Stratum counts for the held-out sample (no records) | Drawn after Option A and its adoption rule were written down | notebook, `er_expanded.py` |
| `entity_pairs_fresh_to_label.csv` | 60 held-out pairs, unlabelled | As above | notebook (writes it) |
| `entity_pairs_fresh_labelled.csv` | The 60 pairs with labels; 59 decidable | Labelled before Option A was tested on them | notebook, `er_expanded.py` |
| `entity_pair_new_strata.csv` | Stratum counts for the expanded sample (no records) | 40 pairs per stratum, seed 2 | `er_expanded.py` |
| `entity_pairs_new_to_label.csv` | 160 new pairs, unlabelled; scores and strata hidden | Excludes every earlier pair | `er_expanded.py` |
| `entity_pairs_new_key.csv` | Pair ids with strata and scores (no names) | Kept apart so labelling stayed blind | `er_expanded.py` |
| `entity_pairs_new_labelled.csv` | The 160 pairs with labels: 94 same business, 61 different, 5 undecidable | Labelled blind | `er_expanded.py` |
| `f6_manual_check.csv` | 50 tender processes, unchecked | Sampled by number of supplier parties | notebook (writes it) |
| `f6_manual_check_done.csv` | The 50 processes with portal results; 15 verifiable | Checked by hand on the public portal | notebook |
| `face_validity_fold5_to_code.csv` | 91 top-ranked fold 5 validation records, uncoded | IF top 50 and R(c) top 50; written by `face_validity.py sheet`, committed before coding | `face_validity.py`, coding guide |
| `face_validity_fold5_coded.csv` | The 91 records with the owner's provisional codes, reasons, sources and notes | Coded under the committed guide | `face_validity.py`, freeze record |

Ten files contain record-level fields from the release; the three strata files and `entity_pairs_new_key.csv` do not (see [Data Governance](#data-governance)). The unlabelled files are not duplicates: they show that each sample was fixed before labelling.

### `src/`

The shared pipeline. The research, the serving API, the dashboard and the tests all import it, so experiments and the deployed service use the same code.

| File | What it does |
| --- | --- |
| `data.py` | Loads the five release files, builds the 23-column working table and splits it by tender closing date |
| `features.py` | Red-flag indicators and R(c) as a scikit-learn transformer; fits on training contracts only and uses strictly earlier history |
| `entity_resolution.py` | Supplier-name resolution (Option A): candidate pairs, labelling samples and the frozen resolver |
| `transformers.py` | The imputation, clipping and transformation steps used inside the `ColumnTransformer` |
| `pipeline.py` | Indicators, preprocessing and the Isolation Forest in one pipeline, fitted on training data only |
| `tuning.py` | Rank-stability tuning and synthetic anomaly injection |
| `diagnostics.py` | Statistical tests behind the preprocessing choices (used by the notebook) |
| `constants.py` | Procurement-method competition levels, with the release's own spellings |
| `baseline.py` | Refits the Phase 2 Isolation Forest, checks it reproduces the Phase 2 run (72,585 training, 36,399 test, 1,131 flagged) and writes `models/baseline_iforest_400_256.joblib`, `models/baseline_iforest_400_256.json` and `results/phase3/baseline_test_scores.csv`. Needs the raw data and `results/test_scores.csv` from the notebook. Because the tracked `.json` already exists in every clone, it stops at once without `--overwrite`; with `--overwrite` it first moves the existing outputs, including that tracked file, to `models/superseded/` (see B3b) |

### `figures/` and `docs/`

`figures/` holds charts **generated by the research code**: `eda_01` to `eda_06` from `data_overview.py` and the eight `fig*` charts from the notebook, all at 300 dpi. `docs/` holds the final technical report, supporting images and reviewed aggregate research evidence.

| Path | Contents |
| --- | --- |
| [`docs/Final_report.pdf`](docs/Final_report.pdf) | Final IEEE-format technical report covering the complete research, evaluation, implementation and cloud deployment |
| `docs/images/procurelens_contract_ex002.png`, `procurelens_review_history_ex002.png` | Screenshots of the fictional contract EX-002 on Azure |
| `docs/images/shap_historical_example.png` | SHAP attributions for one historical record, identifying details removed |
| `docs/images/recall_validation_test.png`, `drift_share.png` | Summary charts drawn from the reported aggregate results |
| `docs/evidence/relative_value_summary.json`, `relative_value_by_fold.csv` | Original outputs of the relative-value experiment (aggregates only) |
| `docs/evidence/f4_percentile_summary.json`, `f4_percentile_by_fold.csv` | Original outputs of the f4 percentile experiment (aggregates only) |

`docs/evidence/` is reserved for reviewed aggregate research evidence. It must not hold record-level data.

### `model_evaluation/`

| File | What it does |
| --- | --- |
| `MODEL_EVALUATION_PROTOCOL.md` | The pre-registered protocol, with dated amendments and a deviations log |
| `FACE_VALIDITY_CODING_GUIDE.md` | Coding rules for the face-validity review, committed before coding |
| `MODELS_AND_EVALUATION_SPRINT_SUMMARY.md` | Dated results log of every experiment, including the final held-out run |
| `MODEL_SELECTION_FREEZE.md` | The selection and freeze record (frozen) |
| `model_freeze.json` | The frozen configuration read by `final_eval.py` (frozen) |
| `freeze_dryrun.json` | The identical configuration used for the dry run before the freeze |
| `harness.py`, `fold5.py`, `indicator_scores.py` | Shared folds, injection and fitting; fold 5 without injected copies; R(c) and the naive count as scores |
| `cp1_reproduce.py` | Checkpoint: the harness reproduces the Phase 2 grid row |
| `naive_count_check.py`, `naive_count_eval.py` | Naive red-flag count baseline: pre-run check and evaluation |
| `bootstrap_eval.py`, `r_reweighting_eval.py` | Ranking stability: bootstrap and jackknife; R(c) under random weights |
| `eif_eval.py` | Extended Isolation Forest grid and checkpoint; its model class is also needed by the serving image |
| `rrf.py`, `rrf_eval.py` | Reciprocal rank fusion and its evaluation |
| `relative_value.py`, `relative_value_eval.py` | Relative-value feature and experiment |
| `f4_percentile.py`, `f4_percentile_eval.py` | f4 percentile variant and experiment |
| `explain_checks.py`, `explain_eval.py` | SHAP validation checks and their run |
| `drift_eval.py` | Descriptive training-period drift check |
| `er_expanded.py` | Expanded entity-resolution sample and evaluation. Its `sample` command rewrites the expanded sampling files; use `evaluate` only |
| `face_validity.py` | Builds the face-validity sheet (refuses to overwrite) and summarises the codes |
| `final_eval.py` | The once-only held-out evaluation. Already run; never rerun |

### `models/`

| File | What it does |
| --- | --- |
| `baseline_iforest_400_256.json` | Metadata of the frozen Phase 2 Isolation Forest: settings, threshold, counts, input names, versions and the SHA-256 hashes of the five raw files and the artefact |
| `serving_bundle.json` | Metadata of the deployed serving artefact. It describes **both** the deployed EIF and the comparison IF: thresholds, history rule, inputs, parity gates, versions and hashes |

The `.joblib` artefacts are not tracked.

### `serving/`

| File | What it does |
| --- | --- |
| `core.py` | Scores each contract on its own against the fitted references and the fixed lookup history |
| `export_artifacts.py` | Rebuilds the serving artefact and saves it only if parity gates G1 to G6 pass (B4) |
| `schema.py` | Request and response schema: 11 fields, types, ranges, batch and size limits |
| `api.py` | FastAPI application: `/health`, `/model`, `/score`; API key, size limits, start-up hash check |
| `check_schema.py` | Checks the schema against every held-out contract; writes nothing (A2) |
| `check_endpoint.py` | Compares a running API with the official frozen outputs; the 70/70 cloud parity check |
| `benchmark.py` | Latency benchmark that produced `benchmarks/` |
| `requirements-serving.txt` | Exact versions for the API image |

### `dashboard/`

| File | What it does |
| --- | --- |
| `app.py` | Entry point: passphrase gate, navigation, auditor or research mode (`TRIAGE_MODE`) |
| `views_workspace.py` | Review queue, contract import, single-contract scoring and case pages |
| `views_history.py` | Read-only research pages: historical cases with SHAP, model comparison, methodology |
| `workspace.py` | Import, batching, retries, duplicate handling and case state, without Streamlit |
| `store.py` | Append-only event storage with a local-file and an Azure Blob back end |
| `api_client.py` | Server-side client for the scoring API; the key never reaches the browser |
| `live.py` | Frozen-against-live comparison and scoring-service status |
| `access.py` | Passphrase gate: constant-time comparison, slow-down and lock-out after repeated failures, fails closed when hosted |
| `content.py`, `text.py`, `indicators.py`, `theme.py` | Fixed wording and cited figures; plain-language labels; screening indicators; theme |
| `bundle.py` | Reads and verifies the frozen record bundle |
| `build_final_bundle.py` | Builds the final bundle from the official results; called by `final_eval.py` |
| `build_dev_bundle.py` | Builds a development bundle from fold 5 of the training period (the app's default local bundle); not a deployment |
| `check_example.py` | Scores the seven fictional example contracts against a running API; writes nothing (A3b) |
| `review_log.py` | The earlier SQLite append-only review log. Replaced in the application by `store.py` and not in the image; kept because `tests/test_dashboard.py` still checks it |
| `requirements-dashboard.txt` | Exact versions for the dashboard image, including the Azure SDK |

### `tests/`

Seventeen self-running scripts (`python tests/<file>.py`), on synthetic data or small stand-ins; none loads project data.

| File | Checks | Count |
| --- | --- | ---: |
| `test_resolver.py` | Supplier resolver, including leakage | 23 |
| `test_pipeline.py` | Transformers and the full pipeline | 15 |
| `test_tuning.py` | Tuning and anomaly injection | 12 |
| `test_serving_core.py` | Serving core and export gates | 38 |
| `test_serving_api.py` | API and input schema | 66 |
| `test_workspace.py` | Workspace logic and store | 79 |
| `test_blob_store.py` | Blob back end against an in-memory append blob | 15 |
| `test_dashboard.py` | Bundle, the earlier review log and the research pages | 28 |
| `test_dashboard_auditor.py` | Both modes, cases, reviews, scoring, route guards, login gate | 63 |
| `test_final_eval.py` | Final evaluation and bundle builder, in throwaway Git repositories | 50 |
| `test_rrf.py`, `test_explain_checks.py`, `test_explain_eval_smoke.py`, `test_drift_eval.py`, `test_relative_value.py`, `test_f4_percentile.py`, `test_er_expanded.py` | Research code: rank fusion, explanation checks, explanation run, drift, relative value, f4 percentile, expanded entity resolution | 39, 29, 16, 10, 42, 27, 27 |

The first nine files are the **339 checks verified in a fresh clean clone**. `test_final_eval.py` and the seven research files passed earlier in the development environment and were not part of that run. Several one-off research and verification scripts (for example `bootstrap_eval.py`, `naive_count_eval.py`, `eif_eval.py`, `check_endpoint.py`, `benchmark.py`) have no dedicated test; their outputs are recorded in the evaluation log or the benchmark files.

### `benchmarks/` and `deployment/`

| File | What it does |
| --- | --- |
| `benchmarks/latency_docker-arm64-1cpu-2gb.json` | Local Docker latency (ARM64, 1 CPU, 2 GB) |
| `benchmarks/latency_azure-francecentral-0.5cpu-1gib.json` | Azure latency (0.5 vCPU, 1 GiB), measured from a laptop |
| `deployment/STATUS.md` | Operational record: verified results, decisions since the freeze, constraints |
| `deployment/AZURE_DEPLOYMENT.md` | Cost estimate, staged Azure procedure with gates, maintenance and decommissioning |

---

## How to Reproduce

Tested with Python 3.13 on macOS (Apple Silicon). Docker Desktop is needed only for the container steps. Seeds are fixed throughout: model seed 0 (protocol seeds 0 and 1 for stability), injection and sampling seeds as recorded in the protocol.

**Local, not hosted.** Everything below runs on your own machine. The `127.0.0.1` addresses respond only after you have started the API or the dashboard locally. The hosted dashboard is described under [Live Demonstration](#live-demonstration) and needs no local setup.

**What a new reader can reproduce:**

| Level | Needs | Steps |
| --- | --- | --- |
| Inspect without running anything | GitHub only | This README; the protocol, results log and freeze record in `model_evaluation/`; `model_freeze.json`; artefact metadata in `models/*.json`; benchmark JSON; original aggregate evidence in `docs/evidence/`; Phase 1 and 2 reports; hand-labelled samples in `data/labels/` |
| Run from GitHub files alone | Python 3.13 and the requirements files | A1: every test file, on synthetic data |
| Run with the original dataset | the PPRA release from the registry (B1), in a separate clone | B2 and B3: Phase 1 overview and Phase 2 pipeline. The registry may have changed since the original download, so exact numbers can differ; the original file hashes are in `models/baseline_iforest_400_256.json` |
| Run with frozen reference outputs or restricted artefacts | `results/final_test/` and `results/dashboard/final_test/` from the official run, or `models/serving_bundle.joblib` (none distributed) | A2 to A5: schema check, Docker API, example check, dashboard. B4: rebuilding the serving artefact needs the dataset **and** `results/final_test/`, because its parity gates compare against the official frozen outputs |
| Not a reproduction step | the once-only held-out run | `model_evaluation/final_eval.py` was run on 19 Nov 2026 and its results are final. It is not a setup or verification command |

The commands fall into two groups. **Part A** checks the work without fitting anything and without writing to `results/` or `figures/`. **Part B** re-runs historical steps that fit models or write outputs. Run Part B only in a **separate clone**, so it cannot overwrite the protected results of this repository.

> **Never rerun the final held-out evaluation.** `python -m model_evaluation.final_eval` was run once on 19 Nov 2026 and its results are final. Nothing below calls it.

### 1. Clone and Set Up

```bash
git clone https://github.com/Razan-O-Elobeid/kenya-procurement-triage.git
cd kenya-procurement-triage

python3 -m venv venv
source venv/bin/activate  # on Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### Part A. Safe Verification (no fitting, no writes to protected outputs)

**A1. Unit, leakage and app tests.** Synthetic data only; no project data is needed. The API and dashboard tests also need the serving and dashboard packages:

```bash
pip install -r serving/requirements-serving.txt -r dashboard/requirements-dashboard.txt httpx==0.28.1
```

```bash
python tests/test_resolver.py          # 23/23
python tests/test_pipeline.py          # 15/15
python tests/test_tuning.py            # 12/12
python tests/test_final_eval.py        # 50/50; synthetic data in throwaway repositories, never the real run
python tests/test_serving_core.py      # 38/38
python tests/test_serving_api.py       # 66/66 (needs httpx==0.28.1)
python tests/test_workspace.py         # 79/79
python tests/test_blob_store.py        # 15/15 (needs the Azure SDK packages)
python tests/test_dashboard.py         # 28/28
python tests/test_dashboard_auditor.py # 63/63
```

The ten files above, other than `test_final_eval.py`, form the 339 checks that passed in a fresh clean clone and environment on 29 Nov 2026. `test_final_eval.py` passed 50/50 earlier on the owner's machine. The research test files below passed on the owner's machine or in a development environment in November 2026, but were not part of the clean-clone run:

```bash
python tests/test_rrf.py               # 39
python tests/test_explain_checks.py    # 29
python tests/test_explain_eval_smoke.py # 16
python tests/test_drift_eval.py        # 10
python tests/test_relative_value.py    # 42
python tests/test_f4_percentile.py     # 27
python tests/test_er_expanded.py       # 27
```

**A2. Schema check against the official results.** Needs `results/final_test/` from the official run (not in the repository). Reads it, writes nothing.

```bash
python -m serving.check_schema
```

**A3. Scoring API in Docker.** Needs the serving artefact `models/serving_bundle.joblib` (not in the repository; see B4).

```bash
docker build --platform linux/arm64 -t triage-api:arm64 .   # Apple Silicon
docker build --platform linux/amd64 -t triage-api:amd64 .   # x86_64, the cloud architecture

export TRIAGE_API_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
docker run --rm -p 127.0.0.1:8000:8000 -e TRIAGE_API_KEY -e TRIAGE_DOCS=0 triage-api:arm64
```

In a second terminal with the same `TRIAGE_API_KEY`:

```bash
python -m serving.check_endpoint --url http://127.0.0.1:8000 --n 20   # compares with the official bundle
```

**A3b. Example CSV against the real API.** With the API from A3 running and `TRIAGE_API_URL` and `TRIAGE_API_KEY` set; writes nothing.

```bash
python -m dashboard.check_example      # RESULT: PASS
```

**A4. Dashboard.** Historical pages need the final dashboard bundle in `results/dashboard/final_test/` (not in the repository). Workspace records go to `workspace_data/` (ignored by Git).

```bash
export TRIAGE_BUNDLE=results/dashboard/final_test
export TRIAGE_API_URL=http://127.0.0.1:8000   # with TRIAGE_API_KEY set as in A3
streamlit run dashboard/app.py
```

**A5. Dashboard and API in Docker (two containers).** Needs the dashboard bundle in `results/dashboard/final_test/` and the API image from A3. The dashboard image holds PPRA-derived records, so keep it local or in a private registry.

```bash
docker build -f Dockerfile.dashboard --platform linux/arm64 -t procurelens:arm64 .   # or linux/amd64

# local-only credentials in new files; existing files (for example the hosted ones) are never overwritten
[ -e ~/.procurelens_local_key ]  || (umask 077; python -c 'import secrets; print(secrets.token_urlsafe(32))' > ~/.procurelens_local_key)
[ -e ~/.procurelens_local_pass ] || (umask 077; python -c 'import secrets; print(secrets.token_urlsafe(18))' > ~/.procurelens_local_pass)
export TRIAGE_API_KEY="$(cat ~/.procurelens_local_key)" TRIAGE_DASHBOARD_PASSPHRASE="$(cat ~/.procurelens_local_pass)"

docker network create triage-net
docker run --rm -d --name triage-api --network triage-net -p 127.0.0.1:8000:8000 --cpus 0.5 --memory 1g \
  -e TRIAGE_API_KEY -e TRIAGE_DOCS=0 triage-api:arm64
docker run --rm -d --name procurelens --network triage-net -p 127.0.0.1:8501:8501 --cpus 0.5 --memory 1g \
  -e TRIAGE_API_URL=http://triage-api:8000 -e TRIAGE_API_KEY -e TRIAGE_DASHBOARD_PASSPHRASE procurelens:arm64

curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8501/_stcore/health   # 200 once started
docker stats --no-stream triage-api procurelens
```

Open http://127.0.0.1:8501 and log in with the passphrase in `~/.procurelens_local_pass`. The dashboard opens in auditor mode (four pages). For the research pages, add `-e TRIAGE_MODE=research` to the dashboard `docker run`; the sidebar then shows seven pages and a "Research demonstration mode" label. The image sets `TRIAGE_HOSTED=1`, so without a passphrase it refuses to open. Workspace records stay inside the container and are cleared when it stops. To finish:

```bash
docker stop procurelens triage-api && docker network rm triage-net
```

Hosted settings: see `deployment/AZURE_DEPLOYMENT.md`.

### Part B. Historical Reproduction (fits models or writes outputs: separate clone only)

**B1. Prepare the data.** Download `kenya_ppra_full.csv.tar.gz` (about 55 MB) from the [Open Contracting Data Registry](https://data.open-contracting.org/en/publication/147), place it in `data/raw/` and extract it, which creates `data/raw/full/` with the five CSV files. The registry may have updated the release since this project downloaded it, so counts can differ slightly.

```bash
tar -xzf data/raw/kenya_ppra_full.csv.tar.gz -C data/raw
```

**B2. Phase 1 data overview.** Prints the Phase 1 statistics and **overwrites** the six `eda_*` figures in `figures/`.

```bash
python phase1_strategy/data_overview.py
```

**B3. Phase 2 analysis.** Open `phase2_implementation/notebooks/pipeline_execution.ipynb` and use *Restart* and *Run All*. It fits the Phase 2 pipeline and **writes** the eight `fig*` figures to `figures/` and the tuning results and ranked test-period scores (`results/test_scores.csv`) to `results/`. It reads the labelled samples in `data/labels/`.

> **Overwrite warning.** The notebook also **rewrites five tracked sampling files** in `data/labels/`: `entity_pairs_to_label.csv`, `entity_pair_strata.csv`, `entity_pairs_fresh_to_label.csv`, `entity_pair_fresh_strata.csv` and `f6_manual_check.csv`. Your labelled files are not touched, but Git may show these five as changed. Run it only in a separate clone, and restore them with `git checkout -- data/labels/` if needed.

**B3b. Phase 2 baseline freeze.** Needs the raw data (B1) and `results/test_scores.csv` from B3. Refits the Phase 2 Isolation Forest, checks it reproduces the Phase 2 run (72,585 training contracts, 36,399 test contracts, 1,131 flagged) and writes `models/baseline_iforest_400_256.joblib`, `models/baseline_iforest_400_256.json` and `results/phase3/baseline_test_scores.csv`.

Its first step refuses to overwrite outputs. The metadata file `models/baseline_iforest_400_256.json` is tracked, so it exists in every clone, and the plain command stops immediately with "outputs already exist" and writes nothing. To reproduce the baseline, use `--overwrite` in a separate clone. That option first **moves** the existing outputs, including the tracked JSON, to `models/superseded/<timestamp>/`, and only then runs the checks; if a later check fails, the tracked JSON stays moved. Restore it afterwards.

```bash
python -m src.baseline                 # in a normal clone: stops, nothing written
python -m src.baseline --overwrite     # separate clone only: moves outputs aside, then refits and checks
git checkout -- models/baseline_iforest_400_256.json && rm -rf models/superseded   # restore afterwards
```

**B4. Serving artefact.** Refits the frozen configurations on the training period and checks parity gates G1 to G6 against `results/final_test/` before saving. It refuses to overwrite an existing artefact.

```bash
python -m serving.export_artifacts
```

---

## References

1. Open Contracting Partnership, "Kenya: Public Procurement Regulatory Authority (PPRA)," OCP Data Registry, publication 147, 2018. [Online]. Available: https://data.open-contracting.org/en/publication/147
2. Open Contracting Partnership, "Open Contracting Data Standard version 1.1," 2018. [Online]. Available: https://standard.open-contracting.org
3. M. Fazekas, I. J. Tóth, and L. P. King, "An objective corruption risk index using public procurement data," *European Journal on Criminal Policy and Research*, vol. 22, no. 3, pp. 369–397, 2016.
4. M. Fazekas and G. Kocsis, "Uncovering high-level corruption: Cross-national objective corruption risk indicators using public procurement data," *British Journal of Political Science*, vol. 50, no. 1, pp. 155–164, 2020.
5. World Bank Integrity Vice Presidency, *Most Common Red Flags of Fraud and Corruption in Procurement*. Washington, DC, USA: World Bank, 2009.
6. Open Contracting Partnership, "Red flags in public procurement: A guide to using data to detect and mitigate risks," OCP Guidance Document. [Online]. Available: https://www.open-contracting.org/resources/red-flags-in-public-procurement-a-guide-to-using-data-to-detect-and-mitigate-risks/
7. F. T. Liu, K. M. Ting, and Z.-H. Zhou, "Isolation forest," in *Proc. 8th IEEE Int. Conf. Data Mining (ICDM)*, Pisa, Italy, 2008, pp. 413–422.
8. R. J. A. Little, "A test of missing completely at random for multivariate data with missing values," *Journal of the American Statistical Association*, vol. 83, no. 404, pp. 1198–1202, 1988.
9. M. J. Nigrini, *Benford's Law: Applications for Forensic Accounting, Auditing, and Fraud Detection*. Hoboken, NJ, USA: Wiley, 2012.
10. C. J. Clopper and E. S. Pearson, "The use of confidence or fiducial limits illustrated in the case of the binomial," *Biometrika*, vol. 26, no. 4, pp. 404–413, 1934.
11. A. Kraskov, H. Stögbauer, and P. Grassberger, "Estimating mutual information," *Physical Review E*, vol. 69, no. 6, p. 066138, 2004.
12. Republic of Kenya, *Public Procurement and Asset Disposal Act*, No. 33 of 2015, section 106.
13. S. Hariri, M. Carrasco Kind, and R. J. Brunner, "Extended isolation forest," *IEEE Transactions on Knowledge and Data Engineering*, vol. 33, no. 4, pp. 1479–1489, 2021.
14. S. M. Lundberg and S.-I. Lee, "A unified approach to interpreting model predictions," in *Advances in Neural Information Processing Systems*, 2017, pp. 4765–4774.
15. D. Cortes, "isotree: Isolation-based outlier detection," Python package, version 0.6.1.post10. [Online]. Available: https://github.com/david-cortes/isotree
16. G. V. Cormack, C. L. A. Clarke, and S. Büttcher, "Reciprocal rank fusion outperforms Condorcet and individual rank learning methods," in *Proc. 32nd Int. ACM SIGIR Conf. Research and Development in Information Retrieval*, 2009, pp. 758–759.
17. S. M. Lundberg *et al.*, "From local explanations to global understanding with explainable AI for trees," *Nature Machine Intelligence*, vol. 2, no. 1, pp. 56–67, 2020.
18. E. Štrumbelj and I. Kononenko, "Explaining prediction models and individual predictions with feature contributions," *Knowledge and Information Systems*, vol. 41, no. 3, pp. 647–665, 2014.
19. United Nations Conference on Trade and Development, *Economic Development in Africa Report 2020: Tackling Illicit Financial Flows for Sustainable Development in Africa*. Geneva, Switzerland: UNCTAD, 2020, ch. 1, sec. 1.2, p. 22 (citing the African Development Bank, 2015). [Online]. Available: https://unctad.org/publication/economic-development-africa-report-2020
