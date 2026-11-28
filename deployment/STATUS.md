# ProcureLens: status, decisions and remaining tasks

Updated 29 Nov 2026. The interface is final (v4.3); no further development or rebuilding is planned. The research (Phase 1, Phase 2, model evaluation, freeze and final held-out evaluation) is complete and frozen. This file covers the system work since the freeze: serving, the dashboard and deployment.

Course dates: submission 29 Nov (Canvas and GitHub); technical and cloud evaluation 1 and 4 Dec; presentation 11 Dec.

## 1. Status

### Verified (owner's Mac unless stated)

| Area | Result |
| --- | --- |
| Frozen research | Freeze `737d16d`; final held-out evaluation run once on 19 Nov; EIF 0.446 and IF 0.443 primary synthetic recall (practical tie) |
| Serving artefact | Parity gates G1 to G6 passed; artefact SHA-256 `2082c9f8…`; serving code and manifest on GitHub at `398f74c`; private model bundle is local only |
| API tests | API 66/66, serving core 38/38, schema 36,399 accepted with 0 changed, HTTP 20/20 |
| API images | ARM64 and AMD64 each 50/50 against the official bundle; AMD64 image `907586593598` re-checked 20/20 on 26 Nov (emulated) |
| API latency (local) | ARM64, 1 CPU, 2 GB: single contract p50 134.7 ms, p95 149.0 ms; batch of 20 p50 2,333.4 ms |
| Dashboard tests | v4.1: 173/173 (workspace 77, Blob backend 15, research area 28, workspace app 53) |
| Real-service example check (v4.1) | 7/7 on ARM64 and AMD64 (emulated); 3 prioritised; artefact and thresholds verified; no example buyer id in the frozen table |
| Dashboard images | v4.3 (final): ARM64 `79e98250287f` (2.9 s build), AMD64 `d560b506eb43` (2.2 s build), cached layers. Fallbacks: v4.1 ARM64 `00294ab7647f`, AMD64 `4dd2d47f861b`; v4.2 ARM64 `88c80d62ac9f`, AMD64 `a882a5457e13` (59 s and 61 s builds); both source and images retained |
| Dashboard v4.2 | Auditor-first presentation; 177/177 on the owner's Mac (79, 15, 28, 55) after the UTC date test fix |
| Dashboard v4.3 (final) | Display modes (`TRIAGE_MODE`, auditor default); 185/185 on the owner's Mac (79, 15, 28, 63); auditor mode shows the four intended pages with live scores, screening checks and suggested steps; API image `907586593598` unchanged |
| Two containers at 0.5 vCPU and 1 GiB (v4.1) | ARM64: API 238.9 MiB, dashboard 445.5 MiB. AMD64 (emulated): API 474.1 MiB, dashboard 340.5 MiB. Both healthy, HTTP 200. Snapshots, not peaks |
| Earlier browser verification (ARM64, before v4.3) | Login, empty start, example import, review, duplicate prevention, multiple indicator chips, historical SHAP, frozen against live (EIF 0.712759, IF 0.728552, match), model comparison, About |
| Identity audit | Read-only; no join multiplication in the raw release; 405 groups of identical scoring inputs; OCID not a contract identity |
| Azure preparation | CLI and Container Apps extension ready; credit available to 6 Nov 2027; 5 permitted regions; 4 providers registered with approval |
| Azure infrastructure (27 Nov) | France Central; USD 25 monthly budget; `rg-procurelens`; registry `acrprocurelensab3a47` (Basic, admin off, anonymous pull off, ARM token authentication on, legacy registry permissions, empty); `id-procurelens-pull` with AcrPull at registry scope; environment `cae-procurelens` (consumption profile, no log destination). No images uploaded, no apps, no storage account |
| Repository audit (27 Nov) | 7 modified and 19 new files, as planned; nothing staged; no frozen research files changed; no credentials, keys, `.joblib`, `.csv.gz`, raw data or result tables tracked now or in the history (only `data/raw/.gitkeep`); 14 tracked files in `data/labels/`, 10 with record-level data (see Section 5) |

### Not yet verified

- v4.3 manual review-save and research-mode browser walk-through (including historical comparison), the v4.3 example check against the real API, and v4.3 container memory figures.
- The budget's individual alert settings.
- Everything in the cloud from the image upload on: deployment, parity (50 plus affected), example check, security checks, latency, Blob persistence, actual cost.
- Clean-clone check of the final repository.
- Publisher permission for redistribution. The teaching team confirmed on 28 Nov that private, credential-protected Azure hosting is acceptable for the coursework and that the demonstration may run locally.
- The exact Canvas deliverables.

## 2. Decisions since the freeze

| # | Decision | Reason |
| --- | --- | --- |
| S1 | Serving history = training awards plus test-period awards, used strictly by earlier tender closing date; fitted references unchanged | Reproduces the frozen batch run exactly. The earlier statement that serving history excludes 2024 to 2026 awards was wrong and is corrected |
| S2 | Incoming contracts get negative indices and are scored one by one | No collision with history; contracts in one request do not affect each other |
| S3 | Schema keeps text exactly, allows null status and blank supplier, forbids unknown fields | Matches the frozen pipeline; earlier stricter rules rejected real records |
| S4 | API image on Debian trixie (GCC 14) with `DONT_SET_MARCH=1`; non-root; allowlist build context | GCC 12.2 crashed on ARM64; image independent of the build CPU |
| S5 | API external over HTTPS with one shared key until 11 Dec; `/docs` off when hosted | Evaluators must call the endpoint directly |
| S6 | Application name ProcureLens; academic title kept for reports | Product identity without changing the research record |
| S7 | Two separate areas: Review and a read-only Research and evaluation section (renamed in v4.2) | Daily auditor work kept apart from frozen evidence; the split is not access control |
| S8 | Three identities: scoring fingerprint (9 inputs), case key (fingerprint, OCID, currency, contract_ref), frozen row_id | The identity audit showed OCID is not a contract identity |
| S9 | Empty cell = not reported; `[empty]` = empty text; spaces kept | The frozen API treats the three cases differently |
| S10 | Scoring only after `/model` provenance and every reply's metadata match the frozen artefact and thresholds | No silent model drift |
| S11 | Buyer id must be 1 to 18 ASCII digits | The pipeline converts it with `to_numeric` to int64; text fails and decimals truncate |
| S12 | Hosted dashboard fails closed without a valid passphrase | No accidental public access |
| S13 | Append-only event storage; temporary first, then Blob with managed identity and length-conditional appends | Safe retries, conflict detection, no shared keys |
| S14 | Native Streamlit theming and indicator chips; no custom CSS | Robust to updates; deadline |
| S15 | Azure Container Apps consumption plan, 1 replica per app, 0.5 vCPU and 1 GiB, logs destination none, private ACR Basic, AcrPull identity | Low cost; verified locally at those limits |
| S16 | Region France Central (decided 27 Nov) | Cheaper than Italy North in the retail price list; the other permitted regions were not compared |
| S19 | Infrastructure without project data (Stages 1, 2, 4, 5) built before the hosting reply; uploads wait | Saves time without exposing data before the decision |
| S20 | The submission goes ahead from the local, verified system; cloud fields stay TBC until observed | The 29 Nov deadline does not depend on the cloud |
| S21 | v4.2 auditor-first presentation before submission: plain wording, screening checks with fixed suggested steps, technical details collapsed, research grouped separately; no new thresholds, categories, model, API or export changes; v4.1 kept as fallback | TA guidance (28 Nov) to make the system accessible to non-technical people |
| S22 | v4.3 display modes: `TRIAGE_MODE=auditor` (default, four pages) or `research` (adds historical cases, model comparison, methodology); every research route guarded in auditor mode; training period kept to Help & About in auditor mode; the final interface change; v4.2 and v4.1 kept as fallbacks | Auditors see only what they use; evaluators still see the research. A display setting, not access control or data isolation |
| S17 | USD 25 budget with alerts; all cost figures are estimates until measured | Student credit; worst case can exceed 25 |
| S18 | After 11 Dec: retire the key, export, delete data and the resource group after the owner's confirmation | Data minimisation |

## 3. Remaining tasks, in priority order

### A. Submission by 29 Nov (does not depend on the hosting reply)

1. Owner review of the README and both deployment documents.
2. Owner decision on `data/labels/` (Section 5). Nothing is deleted or rewritten without that decision.
3. Stage and commit the 26 planned files locally (Section 6, steps 1 to 3), with the owner's approval.
4. Clean-clone check (Section 6, step 4).
5. Push and tag the submitted commit after resolving repository visibility and evaluator access (step 5); submit on Canvas once the exact deliverables are confirmed (step 6).

### B. Cloud (each stage approved separately; see `AZURE_DEPLOYMENT.md`)

6. Confirm the budget's alert settings.
7. Hosting decision (Gate 0). Then Stage 3, the image push by digest.
8. Stage 6: API; then security, parity (50 plus affected), example check and latency.
9. Stage 7: dashboard with temporary storage; browser checks.
10. Stage 8: Blob Storage; persistence, duplicate and concurrency tests.
11. Fill the README's **TBC** fields from observed results only; commit that update separately.

### C. Evaluations, presentation and retirement

12. Keep both apps running 1 to 11 Dec; check cost daily.
13. Prepare the 10-minute, 8 to 10 slide presentation for 11 Dec, with the live demonstration: import, inference, queue, review, historical SHAP, frozen against live.
14. Retirement after 11 Dec (Section 5 of `AZURE_DEPLOYMENT.md`).

## 4. Constraints that still apply

- Never rerun `python -m model_evaluation.final_eval`.
- Never change the frozen models, thresholds, features, historical semantics, SHAP explanations or saved results.
- Do not rebuild the frozen API image.
- No raw PPRA data, artefacts or secrets in the repository or in public images.
- No claim of automatic PPRA import, continuous monitoring, data freshness or live SHAP.
- Do not claim that publisher permission for redistribution has been verified. Course approval for private hosting was given on 28 Nov.

## 5. Audit of `data/labels/` (27 Nov, read-only)

Counted with scripts that printed column names and counts only; no record was displayed or changed.

| File | Rows | Record-level content | Read by |
| --- | ---: | --- | --- |
| `entity_pair_strata.csv` | 9 | none (stratum counts) | Phase 2 notebook |
| `entity_pair_fresh_strata.csv` | 4 | none | notebook, `er_expanded.py` |
| `entity_pair_new_strata.csv` | 4 | none | `er_expanded.py` |
| `entity_pairs_new_key.csv` | 160 | none (pair ids, scores, batch) | `er_expanded.py` |
| `entity_pairs_to_label.csv` | 200 | supplier-name pairs, award counts | notebook |
| `entity_pairs_labelled.csv` | 200 | the same plus labels and 2 notes | notebook, `er_expanded.py`, protocol |
| `entity_pairs_fresh_to_label.csv` | 60 | supplier-name pairs, award counts | notebook |
| `entity_pairs_fresh_labelled.csv` | 60 | the same plus labels | notebook, `er_expanded.py`, protocol |
| `entity_pairs_new_to_label.csv` | 160 | supplier-name pairs, award counts | `er_expanded.py` |
| `entity_pairs_new_labelled.csv` | 160 | the same plus labels | `er_expanded.py` |
| `f6_manual_check.csv` | 50 | OCIDs, tender ids and titles, buyer and supplier names, values, dates, party lists | notebook |
| `f6_manual_check_done.csv` | 50 | the same plus portal source and 3 notes | notebook |
| `face_validity_fold5_to_code.csv` | 91 | OCIDs, buyer and supplier names, titles, values, dates, indicators and scores | `face_validity.py`, freeze record, coding guide |
| `face_validity_fold5_coded.csv` | 91 | the same plus the owner's provisional codes (91 reasons, 89 notes) and 8 public web links (government sites and a tender aggregator) | `face_validity.py`, freeze record, coding guide |

Findings:

- **10 of 14 files hold record-level data** from the release: names, OCIDs, tender ids, titles, values and dates. No e-mail addresses were found. The seven phone-like matches were numeric values, not phone numbers.
- **The most sensitive file is `face_validity_fold5_coded.csv`.** It pairs named buyers and suppliers with provisional judgements ("likely data error", "unexplained"). The coding guide says these are not findings, but they sit next to real names.
- Supplier names in the entity-resolution pairs may include sole traders, that is, people's names; this was not checked record by record.
- **The reported results depend on these files.** Removing them would break `face_validity.py`, `er_expanded.py` and the Phase 2 notebook's label-dependent cells, and the published figures could no longer be reproduced from the repository.
- **They are already in the Git history** since Phase 2. Removing them from the current commit would not remove them from history; only a history rewrite would, and that is not planned.
- **Elsewhere:**
  - 8 output cells of the Phase 2 notebook show record-level fields (6 OCID mentions);
  - no other tracked text file contains an OCID;
  - the two report PDFs contain none;
  - figures were not inspected for names.

Options for the owner, none taken yet:

1. Keep them as they are. The README disclosure does not establish permission to redistribute the data.
2. Stop tracking the most sensitive file(s) from the next commit onwards and keep them privately. This needs `git rm --cached` and a `.gitignore` line, and is reversible. The face-validity numbers stay in the freeze record.
3. Make the repository private until permission is confirmed, if the course allows a private repository.

## 6. Prepared commands: staging, commit, push, clean-clone check and submission tag (not executed)

Run only after the owner has reviewed the three documents and decided on `data/labels/` (Section 5). The preferred approach is option 3, restricting repository access if the course permits it, while preserving research evidence. The staging list assumes no changes to the existing data files. Do not push until repository visibility and evaluator access have been resolved. If option 2 is chosen, review the changed staging list separately. A private repository does not establish publisher permission.

**1. Pre-checks.** Nothing is staged or changed by these.

```bash
cd ~/kenya-procurement-triage && conda activate triage
git branch --show-current               # main
git fetch origin && git status -sb | head -1   # "## main...origin/main" with no "ahead" or "behind"
git log --oneline -1                    # 398f74c
git status --short | wc -l              # 25 lines: 7 modified, 18 untracked (deployment/ is one line holding two files)
git diff --stat -- src model_evaluation results models serving data   # expect no output
git ls-files --others --exclude-standard | grep -E '\.(joblib|pkl|csv|gz|parquet|sqlite|db|env)$|^data/|^results/|workspace_data'   # expect no output
```

**2. Stage the 26 planned files explicitly** (never `git add .`).

```bash
git add -- .gitignore .streamlit/config.toml README.md \
  dashboard/app.py dashboard/bundle.py dashboard/text.py tests/test_dashboard.py \
  Dockerfile.dashboard Dockerfile.dashboard.dockerignore \
  deployment/AZURE_DEPLOYMENT.md deployment/STATUS.md \
  dashboard/access.py dashboard/api_client.py dashboard/check_example.py dashboard/content.py \
  dashboard/indicators.py dashboard/live.py dashboard/requirements-dashboard.txt dashboard/store.py \
  dashboard/theme.py dashboard/views_history.py dashboard/views_workspace.py dashboard/workspace.py \
  tests/test_blob_store.py tests/test_dashboard_auditor.py tests/test_workspace.py

git diff --cached --name-only | wc -l    # 26
git status --short | grep -v '^[AM] '    # expect no output: nothing left unstaged or untracked
git diff --cached --name-only | grep -E '\.(joblib|pkl|csv|gz|parquet|sqlite|db|env)$|^data/|^results/|^models/|^src/|^serving/|workspace_data'   # expect no output
git diff --cached --check              # expect no output
git grep --cached -IlE 'Account[K]ey=[A-Za-z0-9+/=]{20,}|SharedAccess[S]ignature=[^[:space:]]{20,}|BEGIN [A-Z ]*PRIVATE [K]EY|gh[p]_[A-Za-z0-9]{20,}|s[k]-[A-Za-z0-9]{20,}|TRIAGE_API_[K]EY=[A-Za-z0-9_-]{20,}' -- $(git diff --cached --name-only)   # review any filenames; heuristic, not proof of absence
```

If anything unexpected appears, unstage with `git restore --staged -- <file>` and stop.

**3. Commit locally.**

```bash
git commit -F - <<'MSG'
Add ProcureLens dashboard, workspace storage and deployment docs

Auditor-first dashboard on the frozen scoring API (final interface, v4.3):
review queue, CSV import, single scoring, screening checks with suggested
steps, reviews and Help & About. A read-only research and evaluation
section is shown only with TRIAGE_MODE=research (a display setting, not
access control). Append-only storage (local file or Azure append blob),
provenance checks, hosted passphrase gate, dashboard Docker image, tests
and README update. No change to the frozen models, features, thresholds,
API or results.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
MSG
git log --oneline -2                     # new commit on top of 398f74c
git show --stat --oneline HEAD | tail -1 # 26 files changed
git status -sb | head -1                 # expect ahead 1, before push
```

**4. Clean-clone check**, in a new folder and a new environment:

```bash
CLEAN_DIR=$(mktemp -d /tmp/pl-clean.XXXXXX)
git clone --no-local ~/kenya-procurement-triage "$CLEAN_DIR"
cd "$CLEAN_DIR" && git log --oneline -1          # the new local commit
ls results 2>/dev/null; ls -A data/raw       # no results folder; only .gitkeep
conda create -y -n triage-clean python=3.13 && conda activate triage-clean
pip install -r requirements.txt -r serving/requirements-serving.txt -r dashboard/requirements-dashboard.txt httpx==0.28.1
unset TRIAGE_MODE
(
  set -e
  for t in test_resolver test_pipeline test_tuning test_serving_core test_serving_api \
           test_workspace test_blob_store test_dashboard test_dashboard_auditor; do
    python "tests/$t.py" > "$CLEAN_DIR/$t.log" 2>&1 || { tail -40 "$CLEAN_DIR/$t.log"; exit 1; }
    echo "$t PASS $(grep -E 'passed|checks' "$CLEAN_DIR/$t.log" | tail -1)"
  done
)
# Stop if the block exits nonzero. The logs are untracked in the temporary clone.
git status --short --untracked-files=no      # expect no output: the tests write nothing tracked
```

Expected:
- resolver 23/23, pipeline 15/15, tuning 12/12;
- serving core 38/38, API 66/66;
- workspace 79/79, Blob 15/15, dashboard 28/28, auditor 63/63.

Claude reports `test_final_eval.py` passed 50/50 on synthetic data in temporary repositories. Inspect that test independently before including it in a clean-clone run; never execute the real held-out evaluation. The clean-clone tests should not require private `results/` or `data/raw/`. If any test fails, do not push or tag; record the failure and review it. The clone proves source-level tests, not reproduction of the private serving bundle.

**5. Push and submission tag**, only after the clean-clone check passes and repository visibility and evaluator access have been resolved:

```bash
cd ~/kenya-procurement-triage && conda activate triage
git push origin main
git fetch origin && git rev-parse HEAD origin/main   # the two hashes must be identical
git tag -a submission-2026-11-29 -m "Course submission: frozen research, scoring API, ProcureLens dashboard v4.3"
git push origin submission-2026-11-29
git ls-remote --tags origin submission-2026-11-29    # one line, pointing at the tag object
conda env remove -y -n triage-clean
# Retain the temporary clone and logs until submission is confirmed.
```

**6. Submission notes.** The repository link and tag go to Canvas once the exact deliverables are confirmed. Any description of hosting should say that the TA accepted a private, credential-protected Azure deployment for the coursework on 28 Nov. That is course approval only. Permission from the data publisher to redistribute the release has not been verified, and no submitted text should say it has. Cloud results stay **TBC** until observed, and their later update is a separate commit after the tag.
