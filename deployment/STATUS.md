# ProcureLens: status, decisions and remaining tasks

Updated 29 Nov 2026, after the cloud deployment and its verification. The interface is final (v4.3); no further development or rebuilding is planned. The research (Phase 1, Phase 2, model evaluation, freeze and final held-out evaluation) is complete and frozen. This file covers the system work since the freeze: serving, the dashboard and deployment.

Course dates: GitHub submission 29 Nov (done, tag `submission-2026-11-29`); the owner's technical and cloud evaluation **4 Dec** (the 1 Dec session is for other students); final presentation 11 Dec.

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
| Azure infrastructure (27 Nov) | France Central; USD 25 monthly budget; `rg-procurelens`; registry `acrprocurelensab3a47` (Basic, admin off, anonymous pull off, ARM token authentication on, legacy registry permissions); `id-procurelens-pull` with AcrPull at registry scope; environment `cae-procurelens` (consumption profile, no log destination) |
| Submission (29 Nov) | 26 files committed at `4d3e653`; local and remote `HEAD` equal; tag `submission-2026-11-29` verified locally and on the remote, dereferencing to `4d3e653` |
| Clean clone (29 Nov) | Fresh clone and environment `triage-clean` (Python 3.13.18, macOS ARM64), `pip check` clean: resolver 23/23, pipeline 15/15, tuning 12/12, serving core 38/38, API 66/66, workspace 79/79, Blob backend 15/15, research area 28/28, auditor app 63/63; 339/339; no tracked file changed. `test_final_eval.py` (synthetic, 50 checks) was not run in the clean clone |
| Cloud images (29 Nov) | Both AMD64 images uploaded unchanged (one dashboard upload retried after a network time-out). Digests: API `sha256:907586593598…`, dashboard `sha256:d560b506eb43…` |
| Cloud apps (29 Nov) | API and dashboard on Container Apps: 0.5 vCPU, 1 GiB, 2 GiB ephemeral storage, 1 replica each; external HTTPS, insecure HTTP off; pulls through the managed identity; secrets as Container Apps secrets; API docs off; hosted mode; auditor mode by default |
| Cloud API checks | `/health` 200; HTTP 301; no key 401, wrong key 401, right key 200; `/docs` 401 without a key, `/docs` and `/openapi.json` 404 with a key; 70,000-byte request 413; deployed digest matches |
| Cloud parity | `serving.check_endpoint`: 50/50 random held-out contracts, 20/20 whitespace cases, 70/70 overall; no failed checks |
| Cloud example check | 7 scored, 3 prioritised, 0 failures, 0 pending, against the local and the Azure API; artefact and thresholds verified |
| Blob storage | StorageV2, Standard LRS, private container; shared key off, anonymous access off, HTTPS only, TLS 1.2; identity `id-procurelens-dashboard` with Storage Blob Data Contributor at container scope (verified); both identities on the dashboard (verified); `AZURE_CLIENT_ID` set; temporary workspace exported first |
| Cloud dashboard checks | Wrong passphrase refused, right one accepted; four auditor pages; persistence after application stop and start; duplicate import 7 read, 7 skipped; stale review refused on EX-002 with the newer review kept |
| Research mode on Azure | Workspace kept after the switch; historical cases, precomputed SHAP, model comparison and methodology shown; frozen against live EIF 0.712759 and IF 0.728552, equal at six decimals; provenance verified |
| EX-002 history (29 Nov) | Three accepted entries with original times (08:13, 08:13, 08:29 UTC); the refused review absent; screenshot from the Android phone in research mode |
| Return to auditor mode (29 Nov) | Owner confirmed auditor mode worked; desktop screenshots show the four navigation entries, EX-002 in progress and its three accepted review events. The historical SHAP chart renders on desktop in research mode |
| Mobile access (29 Nov) | Android on Wi-Fi, with screenshots: all seven research-mode pages, seven contracts (six awaiting review, one in progress, none completed, three prioritised), Blob active, scoring service healthy, frozen against live matched, fingerprint verified. iPhone on mobile data: access reported by the owner, no screenshots. Limits: horizontal scrolling on narrow screens, SHAP bars not visible in the Android screenshots (text visible), Android loading problems on cellular (cause not established), imports and new scoring not tested from a phone |
| Cloud latency | `benchmarks/latency_azure-francecentral-0.5cpu-1gib.json`: single contract client p50 717.6 ms, p95 819.2 ms, server p50 247.1 ms (100 requests); batch of 20 client p50 8,354.1 ms, server p50 7,786.4 ms (20 requests); 0 failures |
| Cloud resource use | Azure Metrics maxima in one-hour windows, not aligned with the benchmark: API 0.004 cores and 419.4 MB; dashboard 0.13 cores and 493.4 MB |
| Cost (29 Nov view) | USD 0.42 (registry 0.37, Container Apps 0.05), credit remaining USD 99.58; before the storage account; billing can lag |
| Repository audit (27 Nov) | 7 modified and 19 new files, as planned; nothing staged; no frozen research files changed; no credentials, keys, `.joblib`, `.csv.gz`, raw data or result tables tracked now or in the history (only `data/raw/.gitkeep`); 14 tracked files in `data/labels/`, 10 with record-level data (see Section 5) |

### Not yet verified

- Confirm the current auditor-mode setting and all seven workspace contracts after the temporary research-mode screenshot session, before evaluator access.
- The saved outputs of the relative-value and f4-percentile experiments, against the reported figures.
- Comprehensive mobile use (see the limits above); no claim of full mobile compatibility.
- The budget's alert thresholds, and costs after the storage account was added.
- Simultaneous low-level blob appends in the cloud (tested only against an in-memory double).
- Revision restart: refused by Azure with an error stating that Express environments do not support it; the application stop and start was used instead (see `AZURE_DEPLOYMENT.md`, Stage 7).
- The exact Canvas deliverables, and the TA's answer on private repository access.
- Publisher permission for hosting and redistribution. The teaching team's 28 Nov acceptance of restricted, credential-protected Azure hosting is course-level acceptance only.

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
| S23 | Repository stays public for now, by the owner's decision, pending the TA's answer on private access | Evaluator access; the `data/labels/` exposure (Section 5) is unchanged and disclosed |
| S24 | Images uploaded and both apps deployed with the owner's approval; temporary storage first | Stages 3, 6 and 7 approved separately |
| S25 | Blob Storage enabled through settings only, with a dedicated identity at container scope and shared keys disabled | Persistence across the verified stop/start and configuration changes without account keys; no rebuild |
| S26 | Application stop and start replaces revision restart in the procedure | Azure refused revision restart in this environment |
| S27 | **Revised 29 Nov:** auditor mode is the default hosted interface for the professor and evaluators. Research mode is a supplementary academic demonstration, switched on by the administrator through `TRIAGE_MODE` only when explaining the scientific evidence. Same URL, API, frozen models and persistent workspace in both modes. No mode button, redesign, rebuild or second deployment. The owner presents from a laptop on 4 and 11 Dec | Auditor mode is the product for oversight officers; the repository already holds the scientific record. Blob keeps the workspace across switches. The return to auditor mode and retained EX-002 review history were verified on 29 Nov; confirm the current setting after the screenshot session |
| S28 | Post-submission documentation in a separate commit; the tag is never moved | The submission reference stays exact |
| S17 | USD 25 budget with alerts; all cost figures are estimates until measured | Student credit; worst case can exceed 25 |
| S18 | After 11 Dec: retire the key, export, delete data and the resource group after the owner's confirmation | Data minimisation |

## 3. Remaining tasks, in priority order

### A. Before the 4 Dec technical evaluation

1. Confirm the dashboard is in auditor mode (`TRIAGE_MODE=auditor`) after the temporary research-mode screenshot session; check the complete seven-contract queue and storage health.
2. Confirm the budget alert thresholds; read the current cost after the storage account was added.
3. Check the saved relative-value and f4-percentile outputs (read-only; commands in the change log). Qualify or omit any figure that cannot be found.
4. Commit this documentation update separately (Section 6); do not move the submission tag.
5. Optional: run `tests/test_final_eval.py` (synthetic only) in the clean clone and record the result. Report 389/389 only if it is actually run and passes.
6. Rehearse: auditor workflow first, then switch to research mode for the scientific evidence (allow time for the updated application to become healthy).

### B. Open with the course and the publisher

7. Exact Canvas requirements.
8. The TA's answer on private repository access; then the decision on `data/labels/` (Section 5).
9. Publisher permission for hosting and redistribution: unverified.

### C. Presentation and retirement

10. Keep both apps running until 11 Dec; check cost every few days.
11. Prepare the 10-minute, 8 to 10 slide presentation for 11 Dec, with the live demonstration: import, inference, queue, review, historical SHAP, frozen against live.
12. Retirement after 11 Dec (Section 5 of `AZURE_DEPLOYMENT.md`).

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

## 6. Prepared commands: documentation commit after the submission tag (not executed)

The tag `submission-2026-11-29` stays on `4d3e653` and is never moved or deleted. This update is a separate commit of four files: `README.md`, `deployment/STATUS.md`, `deployment/AZURE_DEPLOYMENT.md` and `benchmarks/latency_azure-francecentral-0.5cpu-1gib.json`. The benchmark file was inspected: it holds timings, the client platform, the artefact hash and a commit id, and no address, key or record.

```bash
cd ~/kenya-procurement-triage && conda activate triage
git fetch origin && git status -sb | head -1     # "## main...origin/main", nothing ahead or behind
git rev-parse HEAD submission-2026-11-29^{commit} # both 4d3e653...
unzip -o ~/Downloads/procurelens_docs_github_checked.zip -d .
git status --short                                # the four files only
git diff --stat -- src model_evaluation results models serving dashboard tests data   # expect no output
grep -nE "https?://[[:alnum:].-]+\.(azurecontainerapps\.io|blob\.core\.windows\.net)" README.md deployment/*.md   # expect no concrete deployment URLs
git add -- README.md deployment/STATUS.md deployment/AZURE_DEPLOYMENT.md benchmarks/latency_azure-francecentral-0.5cpu-1gib.json
git diff --cached --name-only | wc -l             # 4
git diff --cached --check                         # no whitespace errors
git commit -m "Record verified Azure deployment, cloud checks and benchmark"
git push origin main
git rev-parse submission-2026-11-29^{commit}      # still 4d3e653...
git ls-remote --tags origin 'refs/tags/submission-2026-11-29*' # dereferenced commit unchanged
```

Optional, in the existing clean clone, synthetic only (it builds its own throwaway Git repositories and never loads project data):

```bash
cd <clean clone> && conda activate triage-clean
python tests/test_final_eval.py | tail -1         # expect 50/50
```

Never run `python -m model_evaluation.final_eval`.
