# ProcureLens on Azure: cost estimate, staged deployment and retirement

Status on 29 Nov 2026 (infrastructure from 27 Nov; images, apps and storage from 29 Nov):

| Stage | State |
| --- | --- |
| Budget | done: USD 25 monthly; alert thresholds still to be confirmed |
| 1. Resource group | done |
| 2. Registry | done |
| 3. Push images | done with the owner's approval; both images unchanged; one dashboard upload retried after a network time-out |
| 4. Pull identity | done |
| 5. Container Apps environment | done |
| 6. API | done; Gates 6a to 6c passed (security checks, 70/70 parity, example check, latency) |
| 7. Dashboard | done; Gate 7 passed, with the restart replaced by an application stop and start (see Stage 7) |
| 8. Blob Storage | done; persistence, duplicate and review-conflict tests passed |
| 9. Evaluations | in progress: auditor mode is the default; return to auditor mode verified on 29 Nov with EX-002 and its review history accessible; research mode used separately for scientific evidence. Confirm the current setting after the screenshot session |

Results marked "done" were reported by the owner from the terminal, the browser and the Azure portal. The measured values are in the README's Deployment section. Every further change to a cloud resource waits for the owner's explicit approval.

Ground rules for every stage:

- Use the two existing images on the owner's Mac. Never rebuild them for the cloud. (Both were uploaded unchanged on 29 Nov.)
  - Scoring API: `triage-api:amd64`, image `907586593598` (frozen; 20/20 parity on AMD64).
  - Dashboard: the v4.3 AMD64 image, `procurelens:v4.3-amd64`, image `d560b506eb43` (final interface; 185/185 tests on the owner's Mac). The v4.2 image `a882a5457e13` (`procurelens:v4.2-amd64`) and the v4.1 image `4dd2d47f861b` (`procurelens:v4.1-amd64`) are the fallbacks.
- Both images contain PPRA-derived records. They go to the private registry only.
- Secrets (API key, dashboard passphrase) have so far been generated into temporary shell variables. The deployment commands below that read local secret files are an alternative requiring deliberate secure setup; adapt them to the actual secret workflow before execution. Never print secrets or commit them.
- Never run `python -m model_evaluation.final_eval`. Nothing here touches the frozen research.

---

## 1. Cost estimate (France Central and Italy North, to 11 Dec 2026)

These are estimates, not measurements. Actual cost is read from Cost Management after deployment.

### Prices used

Azure retail prices, USD, consumption plan, from the Azure Retail Prices API on 26 Nov 2026:

| Meter | France Central | Italy North |
| --- | ---: | ---: |
| Container Apps vCPU, active (per vCPU-second) | 0.000024 | 0.000034 |
| Container Apps vCPU, idle (per vCPU-second) | 0.000003 | 0.000004 |
| Container Apps memory, active or idle (per GiB-second) | 0.000003 | 0.000004 |
| Container Apps requests (per million) | 0.40 | 0.40 |
| Container Registry Basic (per day, 10 GB included) | 0.1666 | not looked up; assumed the same |

Free grant per subscription and calendar month: 180,000 vCPU-seconds, 360,000 GiB-seconds and 2 million requests.

Sources:

- https://prices.azure.com/api/retail/prices?%24filter=serviceName%20eq%20%27Azure%20Container%20Apps%27%20and%20armRegionName%20eq%20%27francecentral%27
- https://prices.azure.com/api/retail/prices?%24filter=serviceName%20eq%20%27Azure%20Container%20Apps%27%20and%20armRegionName%20eq%20%27italynorth%27
- https://prices.azure.com/api/retail/prices?%24filter=serviceName%20eq%20%27Container%20Registry%27%20and%20armRegionName%20eq%20%27francecentral%27
- https://learn.microsoft.com/en-us/azure/container-apps/billing (free grant, active and idle billing)
- https://azure.microsoft.com/pricing/details/container-apps/

### Assumptions

- Running from 27 Nov to 11 Dec 2026 inclusive: 15 days, 4 in November and 11 in December.
- Two apps, each 0.5 vCPU and 1 GiB, one replica always running (minimum and maximum replicas 1).
- Allocation per day: 86,400 vCPU-seconds and 172,800 GiB-seconds for both apps together.
- The free grant applies once per calendar month to this subscription and nothing else uses it.
- A replica is billed at the idle rate unless it uses more than 0.01 vCPU or receives more than 1,000 bytes per second. "Expected" assumes 10% active time; "worst" assumes 100%.
- Requests stay under 2 million a month, so they cost nothing.
- Blob Storage (a few MB, a few thousand operations) and data transfer are expected to cost cents. Their prices were not looked up, so up to USD 1 is allowed for them.

### Estimate

Billable after the free grant: 936,000 vCPU-seconds and 1,872,000 GiB-seconds over the 15 days.

| Scenario | France Central | Italy North |
| --- | ---: | ---: |
| All idle | 8.42 | 11.23 |
| Expected (10% active) | 10.39 | 14.04 |
| Worst (always active) | 28.08 | 39.31 |
| Container Registry Basic, 15 days | 2.50 | about 2.50 |
| Storage and transfer allowance | up to 1.00 | up to 1.00 |
| **Total, expected** | **about 13** | **about 17** |
| **Total, worst** | **about 31** | **about 43** |

If the free grant did not apply, the France Central worst case would be about USD 42.

Per extra day in France Central: about USD 0.95 if idle and about USD 2.76 if always active, registry included.

**Reading this.** France Central is the cheaper of the two. The expected cost fits the USD 25 budget. The worst case does not, so the budget alerts matter. The subscription has a USD 100 credit until 6 Nov 2027. If the credit runs out the subscription is disabled rather than charged, which would take the demo offline.

---

## 2. Budget and cost monitoring (portal, before Stage 1)

**Gate 0. Owner decisions.**

- Region: **France Central, decided.**
- Data governance: **course approval received 28 Nov.** The TA confirmed that a restricted, credential-protected Azure deployment is acceptable for the coursework, and that the presentation may run locally. Publisher permission for redistribution is still unverified, so access stays limited to course evaluators. Stage 3 still needs the owner's explicit hosting decision after considering unresolved publisher permission; course approval alone is not that permission.

**Done:** a USD 25 monthly budget exists on the subscription. Still to do: open it and check the four alerts below, and that they email the owner.

Budget steps (portal: Cost Management + Billing, then Cost Management, then Budgets, then Add):

1. Scope: the Azure for Students subscription.
2. Name `procurelens-coursework`, reset period monthly, expiry 31 Jan 2027, amount **USD 25**.
3. Alerts, emailed to the owner:
   - actual 50% (USD 12.50);
   - actual 80% (USD 20);
   - actual 100% (USD 25);
   - forecasted 100%.
4. Save. The budget itself costs nothing.

If the portal does not offer budgets for this subscription type, use the daily check below instead and record that in the README.

Daily check during deployment:

- Cost Management, Cost analysis, scope the subscription, group by resource group, daily view.
- Cost data can lag by up to about a day, so a quiet day is not proof of zero cost.
- Also check the remaining credit on the Education hub page.

If the forecast passes USD 25 before 11 Dec: scale the dashboard to zero replicas outside evaluation sessions (Stage 9), with the owner's approval.

---

## 3. Variables (once, on the owner's Mac)

```bash
cd ~/kenya-procurement-triage && conda activate triage
cat > ~/.procurelens_azure <<'EOF'
export RG=rg-procurelens LOC=francecentral
export ENV=cae-procurelens API_APP=procurelens-api DASH_APP=procurelens
export PULL_ID_NAME=id-procurelens-pull DASH_ID_NAME=id-procurelens-dashboard
export BLOB_CONTAINER=procurelens
EOF
echo "export SUFFIX=$(python -c 'import secrets; print(secrets.token_hex(3))')" >> ~/.procurelens_azure
echo 'export ACR=acrprocurelens$SUFFIX SA=stprocurelens$SUFFIX' >> ~/.procurelens_azure
source ~/.procurelens_azure && echo "$RG $LOC $ACR $SA"
```

In every new terminal: `source ~/.procurelens_azure`. The file holds names, not secrets. The initial creation block above is historical; do not rerun it or regenerate the suffix.

**Done.** The saved file gives `SUFFIX=ab3a47`, so the registry is `acrprocurelensab3a47` and the storage account, when created, will be `stprocurelensab3a47`. Keep the file until retirement is confirmed.

---

## 4. Stages

Each stage ends with a gate. Stop and report if a gate fails.

### Stage 1. Resource group (approval needed)

```bash
az group create -n "$RG" -l "$LOC" --tags project=procurelens purpose=coursework retire-after=2026-12-11
```

Gate 1: `az group show -n "$RG" --query "{loc:location, state:properties.provisioningState}" -o table` shows the region and `Succeeded`.

**Done 27 Nov:** `rg-procurelens`, France Central, Succeeded.

### Stage 2. Private registry (approval needed; about USD 0.17 a day)

```bash
az acr create -n "$ACR" -g "$RG" -l "$LOC" --sku Basic --admin-enabled false
```

Gate 2: `az acr show -n "$ACR" --query "{sku:sku.name, admin:adminUserEnabled}" -o table` shows `Basic` and `False`.

Basic registries are reachable over the internet, but every pull needs Entra ID authentication. Anonymous pull stays off.

**Done 27 Nov:** `acrprocurelensab3a47`, Basic, Succeeded, admin user disabled, anonymous pull disabled, ARM token authentication enabled, repositories empty. The registry uses the legacy registry permissions mode, in which a role assigned at registry scope (as in Stage 4) applies to every repository; no repository-level rules are needed.

### Stage 3. Push the two verified images (approval needed; uploads PPRA-derived data)

```bash
docker image inspect triage-api:amd64 --format '{{.Id}} {{.Architecture}}'   # expect sha256:907586593598... amd64
docker image inspect procurelens:v4.3-amd64 --format '{{.Id}} {{.Architecture}}'  # expect sha256:d560b506eb43... amd64

az acr login -n "$ACR"
docker tag triage-api:amd64  "$ACR.azurecr.io/triage-api:frozen-907586593598"
V43=$(docker image inspect procurelens:v4.3-amd64 --format '{{.Id}}' | cut -c8-19)
docker tag procurelens:v4.3-amd64 "$ACR.azurecr.io/procurelens:v4.3-$V43"
docker push "$ACR.azurecr.io/triage-api:frozen-907586593598"
docker push "$ACR.azurecr.io/procurelens:v4.3-$V43"

echo "export API_IMAGE=$(docker image inspect "$ACR.azurecr.io/triage-api:frozen-907586593598" --format '{{index .RepoDigests 0}}')" >> ~/.procurelens_azure
echo "export DASH_IMAGE=$(docker image inspect "$ACR.azurecr.io/procurelens:v4.3-$V43" --format '{{index .RepoDigests 0}}')" >> ~/.procurelens_azure
source ~/.procurelens_azure && echo "$API_IMAGE" && echo "$DASH_IMAGE"
```

Gate 3:

- Both image ids match the verified values before tagging.
- Both pushes complete.
- `az acr repository list -n "$ACR" -o table` lists exactly `procurelens` and `triage-api`.
- The apps are deployed by digest (`…@sha256:…`), so the cloud runs exactly what was pushed.

### Stage 4. Registry pull identity (approval needed; free)

```bash
az identity create -n "$PULL_ID_NAME" -g "$RG" -l "$LOC"
PULL_ID=$(az identity show -n "$PULL_ID_NAME" -g "$RG" --query id -o tsv)
PULL_PRINCIPAL=$(az identity show -n "$PULL_ID_NAME" -g "$RG" --query principalId -o tsv)
ACR_ID=$(az acr show -n "$ACR" --query id -o tsv)
az role assignment create --assignee-object-id "$PULL_PRINCIPAL" --assignee-principal-type ServicePrincipal \
  --role AcrPull --scope "$ACR_ID"
echo "export PULL_ID=$PULL_ID" >> ~/.procurelens_azure
```

Gate 4: `az role assignment list --scope "$ACR_ID" --query "[].roleDefinitionName" -o tsv` shows `AcrPull` only. Wait about two minutes for the role to take effect before Stage 6.

**Done 27 Nov:** `id-procurelens-pull` created; AcrPull verified at registry scope. If a new terminal is used for Stage 6, check that `PULL_ID` is in `~/.procurelens_azure`:

```bash
source ~/.procurelens_azure && echo "$PULL_ID"
# if empty:
echo "export PULL_ID=$(az identity show -n "$PULL_ID_NAME" -g "$RG" --query id -o tsv)" >> ~/.procurelens_azure
```

### Stage 5. Container Apps environment (approval needed)

```bash
az containerapp env create -n "$ENV" -g "$RG" -l "$LOC" --logs-destination none
```

Gate 5: `az containerapp env show -n "$ENV" -g "$RG" --query properties.provisioningState -o tsv` shows `Succeeded`.

**Done 27 Nov:** `cae-procurelens`, Succeeded, consumption workload profile, no log destination and no Log Analytics configuration. `az containerapp env workload-profile list` first returned an internal server error. The settings were then confirmed by reading the resource directly:

```bash
az containerapp env show -n "$ENV" -g "$RG" \
  --query "{state:properties.provisioningState, profiles:properties.workloadProfiles, logs:properties.appLogsConfiguration}" -o json
```

Next stage: Stage 3, after the hosting decision. Then Stage 6.

### Stage 6. Scoring API, authenticated HTTPS (approval needed; starts compute billing)

```bash
export TRIAGE_API_KEY="$(cat ~/.triage_key)"
az containerapp create -n "$API_APP" -g "$RG" --environment "$ENV" \
  --image "$API_IMAGE" --registry-server "$ACR.azurecr.io" \
  --registry-identity "$PULL_ID" --user-assigned "$PULL_ID" \
  --ingress external --target-port 8000 --transport auto \
  --cpu 0.5 --memory 1.0Gi --min-replicas 1 --max-replicas 1 \
  --secrets "api-key=$TRIAGE_API_KEY" \
  --env-vars TRIAGE_API_KEY=secretref:api-key TRIAGE_DOCS=0 \
  --query properties.configuration.ingress.fqdn -o tsv
echo "export API_URL=https://$(az containerapp show -n "$API_APP" -g "$RG" --query properties.configuration.ingress.fqdn -o tsv)" >> ~/.procurelens_azure
source ~/.procurelens_azure && echo "$API_URL"
```

Gate 6a, security. Wait about a minute after start, then:

```bash
hc() { curl -s -o /dev/null -w "%{http_code}\n" "$@"; }
hc "$API_URL/health"                                         # 200
hc "$API_URL/model"                                          # 401 (no key)
hc -H "X-API-Key: wrong-key-0123456789" "$API_URL/model"     # 401
hc "$API_URL/docs"                                           # 401 (every path except /health needs the key)
python - <<'EOF'                                               # with the key: /model 200, /docs and /openapi.json 404
import os, urllib.request, urllib.error
for path in ("/model", "/docs", "/openapi.json"):
    r = urllib.request.Request(os.environ["API_URL"] + path, headers={"X-API-Key": os.environ["TRIAGE_API_KEY"]})
    try:
        print(path, urllib.request.urlopen(r, timeout=60).status)
    except urllib.error.HTTPError as e:
        print(path, e.code)
EOF
hc "http://${API_URL#https://}/health"                       # a redirect (3xx), never 200 over plain HTTP
head -c 70000 /dev/zero | tr '\0' 'a' > /tmp/big.json
python - <<'EOF'                                               # 413 for a 70,000-byte body
import os, urllib.request, urllib.error
body = open("/tmp/big.json", "rb").read()
r = urllib.request.Request(os.environ["API_URL"] + "/score", data=body, method="POST",
                           headers={"X-API-Key": os.environ["TRIAGE_API_KEY"], "Content-Type": "application/json"})
try:
    print(urllib.request.urlopen(r, timeout=60).status)
except urllib.error.HTTPError as e:
    print(e.code)
EOF
```

Gate 6b, parity and integration:

```bash
python -m serving.check_endpoint --url "$API_URL" --n 50          # 50 random held-out contracts
python -m serving.check_endpoint --url "$API_URL" --affected      # the contracts with spaces around names
TRIAGE_API_URL="$API_URL" python -m dashboard.check_example       # RESULT: PASS
```

Gate 6c, latency. This writes a new file in `benchmarks/`, never an existing one:

```bash
python -m serving.benchmark --url "$API_URL" --label azure-francecentral-0.5cpu-1gib \
  --server "Azure Container Apps, France Central, 0.5 vCPU, 1 GiB, measured from the owner's laptop" --n 100
```

The client's own network adds to these times. Record the client location with the result.

### Stage 7. Dashboard with temporary storage (approval needed)

```bash
export TRIAGE_DASHBOARD_PASSPHRASE="$(cat ~/.procurelens_pass)"
az containerapp create -n "$DASH_APP" -g "$RG" --environment "$ENV" \
  --image "$DASH_IMAGE" --registry-server "$ACR.azurecr.io" \
  --registry-identity "$PULL_ID" --user-assigned "$PULL_ID" \
  --ingress external --target-port 8501 --transport auto \
  --cpu 0.5 --memory 1.0Gi --min-replicas 1 --max-replicas 1 \
  --secrets "api-key=$TRIAGE_API_KEY" "passphrase=$TRIAGE_DASHBOARD_PASSPHRASE" \
  --env-vars TRIAGE_API_URL="$API_URL" TRIAGE_API_KEY=secretref:api-key \
             TRIAGE_DASHBOARD_PASSPHRASE=secretref:passphrase \
  --query properties.configuration.ingress.fqdn -o tsv
echo "export DASH_URL=https://$(az containerapp show -n "$DASH_APP" -g "$RG" --query properties.configuration.ingress.fqdn -o tsv)" >> ~/.procurelens_azure
source ~/.procurelens_azure && echo "$DASH_URL"
```

Gate 7:

- `curl -s -o /dev/null -w "%{http_code}\n" "$DASH_URL/_stcore/health"` returns 200.
- The browser opens the ProcureLens login page and nothing else.
- A wrong passphrase is refused; the right one opens an empty workspace with the temporary-storage notice.
- Download the example CSV from the import page and import it: 7 added, 3 prioritised.
- Open a case and record a review.
- The sidebar shows four pages (auditor mode, the default). Help & About opens.
- Research mode, for the technical evaluation only (see the display mode section below): open a historical case; the SHAP panel shows, and "Compare with the live scoring service" matches for EIF and IF with the artefact verified. Methodology and limitations shows the temporary storage line.
- **Restart (corrected procedure).** In this environment `az containerapp revision restart` was refused: Azure returned an error stating that Express environments do not support revision restart. The query for `latestReadyRevisionName` also returned an empty value; the active revision was `procurelens--latest`. The environment type was not investigated further. Use the application-level stop and start instead, which worked on 29 Nov:

  ```bash
  APP_ID=$(az containerapp show -n "$DASH_APP" -g "$RG" --query id -o tsv)
  az rest --method post --url "https://management.azure.com${APP_ID}/stop?api-version=2026-01-01"
  az containerapp show -n "$DASH_APP" -g "$RG" --query properties.runningStatus -o tsv   # Stopped
  az rest --method post --url "https://management.azure.com${APP_ID}/start?api-version=2026-01-01"
  az containerapp show -n "$DASH_APP" -g "$RG" --query properties.runningStatus -o tsv   # Running
  ```

  With temporary storage, the workspace is empty after the start. With Blob Storage (Stage 8) it is unchanged. Wait for `Running` and the health check before logging in.
- Resource use: `az containerapp show -n "$DASH_APP" -g "$RG" --query "properties.template.containers[0].resources"` shows 0.5 vCPU and 1Gi. Memory metrics are visible in the portal under the app's Metrics page. Application logs are not kept (logs destination none).

**Display mode.** The dashboard reads `TRIAGE_MODE` at start-up: `auditor` (default, four pages) or `research` (seven pages, with the historical cases, model comparison and methodology). It is a display configuration, not access control or data isolation. The research pages are in the image either way, and anyone who can change the app's settings can turn them on. Access to the application itself is still decided by the passphrase.

To switch for the technical evaluation, and back afterwards:

```bash
az containerapp update -n "$DASH_APP" -g "$RG" --set-env-vars TRIAGE_MODE=research
az containerapp update -n "$DASH_APP" -g "$RG" --set-env-vars TRIAGE_MODE=auditor
```

Changing the mode updates application configuration and may temporarily interrupt access. A distinct new revision for every switch has not been established in this environment. Without persistent storage, a container replacement may discard temporary records. With Blob Storage, persistence was verified on 29 Nov: all seven contracts and their statuses remained after the switch to research mode, and EX-002 and its three accepted review entries remained accessible after returning to auditor mode.

The fail-closed check (no passphrase means no access) was verified locally. It is not repeated in the cloud, because that would mean deploying a revision without its passphrase.

### Stage 8. Persistent Blob Storage (separate approval, after Gates 6 and 7 pass)

Switching storage starts a new, empty workspace record. Export the temporary workspace first if anything in it should be kept.

```bash
az storage account create -n "$SA" -g "$RG" -l "$LOC" --sku Standard_LRS --kind StorageV2 \
  --allow-shared-key-access false --allow-blob-public-access false --min-tls-version TLS1_2 --https-only true
az storage container-rm create --storage-account "$SA" -g "$RG" -n "$BLOB_CONTAINER" --public-access off

az identity create -n "$DASH_ID_NAME" -g "$RG" -l "$LOC"
DASH_ID=$(az identity show -n "$DASH_ID_NAME" -g "$RG" --query id -o tsv)
DASH_PRINCIPAL=$(az identity show -n "$DASH_ID_NAME" -g "$RG" --query principalId -o tsv)
DASH_CLIENT=$(az identity show -n "$DASH_ID_NAME" -g "$RG" --query clientId -o tsv)
SCOPE="$(az storage account show -n "$SA" -g "$RG" --query id -o tsv)/blobServices/default/containers/$BLOB_CONTAINER"
az role assignment create --assignee-object-id "$DASH_PRINCIPAL" --assignee-principal-type ServicePrincipal \
  --role "Storage Blob Data Contributor" --scope "$SCOPE"
```

Wait about two minutes for the role, then attach the identity and switch the backend:

```bash
az containerapp identity assign -n "$DASH_APP" -g "$RG" --user-assigned "$DASH_ID"
az containerapp update -n "$DASH_APP" -g "$RG" --set-env-vars \
  TRIAGE_STORE=blob TRIAGE_BLOB_ACCOUNT_URL="https://$SA.blob.core.windows.net" \
  TRIAGE_BLOB_CONTAINER="$BLOB_CONTAINER" TRIAGE_BLOB_NAME=events.jsonl AZURE_CLIENT_ID="$DASH_CLIENT"
```

Also check that adding the storage identity kept the pull identity:

```bash
az containerapp identity show -n "$DASH_APP" -g "$RG" --query "userAssignedIdentities" -o json   # both identities listed
```

Least privilege:

- The dashboard identity can read and write blobs in one container only. It has no rights on the account, the registry or anything else.
- The pull identity can only pull images.
- No account keys or connection strings exist anywhere, because shared-key access is disabled.
- Append-only is a property of the application, not of the storage: the role could delete or overwrite the blob. The workspace is not an immutable or tamper-proof ledger.
- Your own account has no data-plane role, so `az storage blob` commands will fail for you; read the record through the dashboard's export.

Gate 8:

- `az storage account show -n "$SA" -g "$RG" --query "{sharedKey:allowSharedKeyAccess, publicBlob:allowBlobPublicAccess, tls:minimumTlsVersion}" -o table` shows `False`, `False` and `TLS1_2`.
- `az role assignment list --scope "$SCOPE" --query "[].roleDefinitionName" -o tsv` shows only `Storage Blob Data Contributor`.
- **Help & About** (auditor mode) reports "Azure Blob Storage append blob (persistent)" as the workspace storage, and the temporary-storage notice is gone. In research mode, Methodology and limitations shows the same line.
- **Persistence test:** import the example CSV and record one review. Stop and start the application (Stage 7 commands). Log in again: all seven cases and the review, with its original time, are still there.
- **Duplicate test:** import the example CSV again. Nothing is added; the rows appear as skipped re-imports.
- **Concurrency test:** in two browser windows, open the same case and submit a review in each. The second is refused with the newer review shown.

**Gate 8 result (29 Nov).** All checks above passed. Persistence after stop and start; duplicate import 7 read and 7 skipped; on fictional contract EX-002 the stale review was refused and the newer one kept. Simultaneous low-level blob appends were not tested in the cloud; they are covered by the in-memory tests only.

### Stage 9. During the evaluations (technical evaluation 4 Dec; presentation 11 Dec)

- Keep one replica per app.
- Mode: **auditor by default** (decision S27, revised 29 Nov). For the scientific part of an evaluation, switch to research with the Stage 7 command, wait until the updated application is running and `/_stcore/health` returns 200, then log in again; switch back to auditor afterwards. Blob keeps the workspace across switches (verified on 29 Nov).
- Mobile access was checked on 29 Nov (Android on Wi-Fi with screenshots; iPhone on mobile data, owner-reported). The demonstrations run from the owner's laptop.
- If cost needs cutting between sessions, with the owner's approval:
  - `az containerapp update -n "$DASH_APP" -g "$RG" --min-replicas 0`;
  - restore with `--min-replicas 1` at least an hour before an evaluation.
- The API key and passphrase stay the same until 11 Dec, as decided.
- Check cost every few days (Section 2). The 29 Nov billing view showed USD 0.42 in total, before the storage account existed.

---

## 5. Retirement after 11 Dec 2026 (each step needs the owner's confirmation)

1. **Export.** From the dashboard, export cases, reviews and all records (JSON lines). Keep them privately, outside the repository.
2. **Retire access.** Stop the shared key and passphrase from working by deleting the apps:

   ```bash
   az containerapp delete -n "$DASH_APP" -g "$RG" --yes
   az containerapp delete -n "$API_APP" -g "$RG" --yes
   ```

3. **Delete everything else** (registry and images, storage account and workspace records, identities, environment):

   ```bash
   az group delete -n "$RG" --yes
   az group exists -n "$RG"        # false
   ```

4. **Budget.** Delete `procurelens-coursework` in the portal, or leave it at no cost.
5. **Locally.** Remove the secret files once the local demo is no longer needed: `rm ~/.triage_key ~/.procurelens_pass`. Keep `~/.procurelens_azure` until the group is confirmed deleted.
6. **Record.** Add the retirement date and the final cost from Cost Management to the README.
