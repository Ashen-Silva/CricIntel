<!-- decorated -->
<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&height=220&color=0:ff2bd6,50:8c7bff,100:00f0ff&text=CricIntel&fontSize=72&fontColor=ffffff&desc=Cricket%20Intelligence%20%26%20Prediction%20System&descAlignY=64" alt="CricIntel banner" width="100%">

### 🏏 Every over changes the equation 🏏

<p>
  <img src="https://img.shields.io/badge/Python-3.14-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/TypeScript-7-3178C6?style=for-the-badge&logo=typescript&logoColor=white" alt="TypeScript">
  <img src="https://img.shields.io/badge/React-19-0a0817?style=for-the-badge&logo=react&logoColor=white" alt="React">
  <img src="https://img.shields.io/badge/Vite-8-646CFF?style=for-the-badge&logo=vite&logoColor=white" alt="Vite">
  <img src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/scikit--learn-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white" alt="scikit">
  <img src="https://img.shields.io/badge/PostgreSQL-optional-4169E1?style=for-the-badge&logo=postgresql&logoColor=white" alt="PostgreSQL">
  <img src="https://img.shields.io/badge/CSS3-663399?style=for-the-badge&logo=css&logoColor=white" alt="CSS3">
  <img src="https://img.shields.io/badge/PowerShell-5391FE?style=for-the-badge" alt="PowerShell">
</p>

<p>
  <img src="https://skillicons.dev/icons?i=py,ts,react,vite,fastapi,sklearn,postgres,css,html,powershell,git,github,vscode&perline=13" alt="Tools used">
</p>

<p>
  <img src="https://img.shields.io/badge/status-research_stage-ff2bd6?style=for-the-badge" alt="status">
  <img src="https://img.shields.io/badge/data-Cricsheet_IPL-00b3bf?style=for-the-badge" alt="data">
  <img src="https://img.shields.io/badge/tests-61_passed-2ea44f?style=for-the-badge" alt="tests">
</p>

**[🚀 Setup](#local-setup)** • **[▶️ Run](#run-the-application)** • **[🎯 Demo](#source-to-estimate-demo)** • **[🗂️ Data](#data-source)** • **[🎲 Simulator](#chase-simulator)** • **[🔌 API](#prediction-api-contract)** • **[🔬 Research Lab](#research-lab)**

</div>

---

## ✨ At a glance

| 🗃️ Matches | 🏃 Eligible chases | 🎯 Estimate at 60/36/5 | 📉 Test Brier score | ⚡ Median API time |
| :---: | :---: | :---: | :---: | :---: |
| **1,243** | **1,179** | **30.06%** (model) | **0.1447** | **5.16 ms** |

## 🧭 How it works

```mermaid
flowchart LR
    A[(📦 Cricsheet ZIP)] --> B[🐍 Import and validate]
    B --> C[📄 CSV datasets]
    C --> D[🤖 Train and evaluate]
    D --> E[🧠 Model artifacts]
    E --> F[⚡ FastAPI]
    C --> F
    A --> F
    F --> G[⚛️ React app]
    D --> H[🔬 Research Lab reports]
    H --> G
```

CricIntel is the Cricket Intelligence & Prediction System, a research project exploring how probability and statistics can help explain T20 cricket matches. The initial scope is historical men's Indian Premier League (IPL) matches.

---

<a id="first-research-question"></a>

## ❓ First research question

> [!IMPORTANT]
> The whole project starts from this one question.

What is the probability that a chasing team wins when it needs 60 runs from 36 legal balls with five wickets remaining?

The results, supporting evidence, model comparison, limitations, and reproduction commands
are collected in the [research report](reports/phase3_research_results.md).

---

<a id="project-status"></a>

## 🚦 Project status

> [!NOTE]
> Research-stage software. Estimates are not guarantees.

CricIntel is a research-stage local app for historical men's IPL matches. It serves
chase win-probability and first-innings total estimates, match replay, and descriptive
player/team analysis. The chase simulator is a research preview; pre-match predictions
and playing-XI selection are not served. Estimates describe the documented archive and
are not guarantees about future matches.

---

<a id="project-layout"></a>

## 🗂️ Project layout

| Path | Purpose |
| --- | --- |
| `backend/api/` | FastAPI routes and prediction, replay, analysis, and simulator services |
| `backend/scripts/` | Archive import, dataset splits, model training, and evaluation commands |
| `backend/tests/` | Backend and API tests |
| `backend/openapi.json` | Versioned API request and response contract |
| `data/raw/` | Downloaded Cricsheet archive; ignored by Git |
| `data/processed/` | Generated CSV datasets and chronological splits; ignored by Git |
| `database/` | Optional PostgreSQL migrations and import notes |
| `frontend/src/` | React application, replay, research views, and player/team analysis |
| `models/` | Trained model artifacts and saved evaluation reports |
| `reports/` | Reproducible research findings and limitations |
| `requirements.txt`, `frontend/package.json` | Python and frontend dependencies |

---

<a id="local-setup"></a>

## 🚀 Local setup

> [!TIP]
> Run these commands in Windows PowerShell from the project folder.

The generated datasets and model artifacts are ignored by Git, so a clean checkout
needs the source archive and a rebuild before the app can run. From the project
folder in Windows PowerShell, create the Python environment, install dependencies,
and install the frontend packages:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Push-Location .\frontend
npm ci
Pop-Location
```

Download the archive snapshot and verify its checksum before importing it:

```powershell
New-Item -ItemType Directory -Force .\data\raw | Out-Null
Invoke-WebRequest -Uri "https://cricsheet.org/downloads/ipl_male_json.zip" -OutFile ".\data\raw\ipl_male_json.zip"
$expectedHash = "96095d5d091d155a459f99c20fcc5e641bcfe1812f81be5514e758a0ba0b5f4c"
$actualHash = (Get-FileHash ".\data\raw\ipl_male_json.zip" -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actualHash -ne $expectedHash) { throw "Cricsheet archive checksum does not match the documented snapshot." }
```

Rebuild the datasets, splits, and research artifacts in this order:

```powershell
.\.venv\Scripts\python.exe .\backend\scripts\import_ipl_batch.py --all
.\backend\scripts\check_import_repeatability.ps1
.\.venv\Scripts\python.exe .\backend\scripts\create_date_splits.py
.\.venv\Scripts\python.exe .\backend\scripts\measure_chase_coverage.py
.\.venv\Scripts\python.exe .\backend\scripts\win_rate_baseline.py
.\.venv\Scripts\python.exe .\backend\scripts\train_chase_model.py
.\.venv\Scripts\python.exe .\backend\scripts\compare_chase_models.py
.\.venv\Scripts\python.exe .\backend\scripts\forecast_first_innings.py
.\.venv\Scripts\python.exe .\backend\scripts\train_prematch_model.py
```

To run the checks used for a clean rebuild:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s backend\tests -p "test_*.py"
Push-Location .\frontend
npm run build
npm run lint
Pop-Location
```

The full import writes four CSVs under `data/processed/`. For this archive it
reports 1,243 records, 1,179 eligible chases, and 64 exclusions. The repeatability
check runs the importer twice and compares all four CSV hashes and both summaries.
The optional PostgreSQL migration/import is separate; see the
[database notes](database/README.md).

<a id="clean-checkout-verification"></a>

### 🧼 Clean-checkout verification

<details>
<summary><b>🔍 Click to expand the details</b></summary>

The Phase 6.1 rebuild was verified on Windows with Python 3.14.0, Node.js 24.14.0,
and npm 11.9.0. All 61 backend tests passed, and the frontend build and lint
passed. The generated CSVs matched across repeat imports. Published chase metrics
were reproduced at their reported precision: the logistic model scored 0.1447
Brier / 0.4542 log loss, versus 0.2775 / 0.7498 for the baseline. Forecast metrics
also matched at the precision shown in the forecast table.

The forecast model's serialized artifacts are not byte-identical across rebuilds:
13 numeric fields in the JSON evaluation report differed by at most
`1.14e-13`, while the published metrics remained unchanged at their displayed
precision. The clean-checkout API and Vite frontend also passed local smoke tests
for replay listing, chase prediction, first-innings forecasting, and simulation.

</details>

<a id="final-end-to-end-verification"></a>

### ✅ Final end-to-end verification

<details>
<summary><b>🔍 Click to expand the details</b></summary>

The Phase 6.2 checks used the verified archive and generated CSVs (1,243 match
records, 1,179 eligible chases, 2,514 innings, 295,732 deliveries, and 137,233
chase states). The archive SHA-256 matched the snapshot above. All 61 backend
tests passed, including invalid and unsupported requests, terminal chase and
innings states, and a missing-model-artifact response (HTTP 503).

Against the running local API and Vite app, valid chase and forecast requests
returned estimates; terminal states returned confirmed results; invalid chase
values and unsupported chase/forecast conditions returned HTTP 422 with their
documented error codes. Replay listed all 1,179 eligible chases and advanced
between deliveries. Both player and team analysis rendered results. The seeded
simulator completed its 100, 1,000, and 5,000-path checkpoints; at 5,000 it
reported 1,277 chasing wins and 3,723 defending wins (25.5% chase-win
frequency). No PostgreSQL connection was required because the running API reads
the rebuilt CSV artifacts.

</details>

<a id="usability-and-response-time-check"></a>

### ⏱️ Usability and response-time check

<details>
<summary><b>🔍 Click to expand the details</b></summary>

The interface was checked at viewport widths of 320, 375, 390, 520, 768, and
1,280 pixels; none produced horizontal page overflow. Keyboard Tab navigation
reaches the replay search, match selector, delivery controls, and simulator
inputs with visible focus indicators. The replay chart has an accessible
description, and its axis labels were enlarged and aligned for small screens
after testing showed they rendered below 5 pixels at 375 pixels wide. Axis and
caption text use `#667168` on white, a 5.09:1 contrast ratio. A simulated HTTP
422 response was also verified to appear in the UI as an accessible alert.

For a local API timing check, 100 warmed sequential `POST /api/v1/chase/predict`
requests for 60/36/5 were sent over loopback to Uvicorn on the same Windows
machine using Python 3.14.0 and the saved model artifacts. Median response time
was **5.16 ms**, p95 was **7.69 ms**, and the maximum was **9.72 ms**. Five
warm-up requests were excluded; these measurements include local HTTP and JSON
handling but not browser rendering or network latency.

</details>

<a id="run-the-application"></a>

### ▶️ Run the application

After rebuilding the artifacts, start the API and frontend in separate PowerShell
terminals from the project folder:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000
```

```powershell
Set-Location frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173/`. The Vite development server proxies `/api`
requests to the local FastAPI server. The API loads prediction artifacts from
`models/` and replay data from `data/processed/`. Player and team analysis reads
the Cricsheet source archive from `data/raw/ipl_male_json.zip` when first requested.

---

<a id="source-to-estimate-demo"></a>

## 🎯 Source-to-estimate demo

Start with the Cricsheet men's IPL archive described below. Cricsheet provides the
data under the [Open Data Commons Attribution License 1.0](https://cricsheet.org/licensing/).
After checksum verification and dependency installation in [Local setup](#local-setup),
run these commands from the repository root to reproduce the chase estimate:

```powershell
.\.venv\Scripts\python.exe .\backend\scripts\import_ipl_batch.py --all
.\backend\scripts\check_import_repeatability.ps1
.\.venv\Scripts\python.exe .\backend\scripts\create_date_splits.py
.\.venv\Scripts\python.exe .\backend\scripts\measure_chase_coverage.py
.\.venv\Scripts\python.exe .\backend\scripts\win_rate_baseline.py
.\.venv\Scripts\python.exe .\backend\scripts\train_chase_model.py
.\.venv\Scripts\python.exe .\backend\scripts\compare_chase_models.py
```

The archive import produces 1,179 eligible chases from 1,243 match records. Whole
matches are assigned chronologically: 825 training, 177 validation, and 177 test
matches. At 60/36/5, the training data has no exact-state match. The validation-selected
narrow nearby baseline is 36.96% (138 training matches); broadening the window changes
that training rate to 41.87% (406 matches). The trained logistic model's estimate is
about 30.06%; it is not an observed exact-state rate.

With the API running as described above, submit the same state:

```powershell
$predictionRequest = @{
    runs_needed = 60
    balls_left = 36
    wickets_in_hand = 5
    scheduled_overs = 20
    target_revised = $false
    super_over = $false
}
$prediction = Invoke-RestMethod `
    -Uri "http://127.0.0.1:8000/api/v1/chase/predict" `
    -Method Post `
    -ContentType "application/json" `
    -Body ($predictionRequest | ConvertTo-Json)
$prediction | ConvertTo-Json -Depth 5
```

The response is `estimated`, identifies model `chase-logistic-v1` and the archive
dataset version, and reports support of 825 training matches and 95,136 observations.
The probability is approximately `0.3006` (30.06%; the app displays 30.1%). Only one
eligible test match reached exactly 60/36/5, and it was a loss, so this model result
must not be interpreted as a directly measured probability for that exact state. The
[research report](reports/phase3_research_results.md) explains the evaluation and
limitations.

---

<a id="data-source"></a>

## 📚 Data source

The project uses historical ball-by-ball data from [Cricsheet](https://cricsheet.org/), available under the [Open Data Commons Attribution License 1.0](https://cricsheet.org/licensing/). The original IPL JSON archive is stored locally under `data/raw/`.

<a id="archive-snapshot"></a>

### 📸 Archive snapshot

This snapshot contains historical men's IPL ball-by-ball records from Cricsheet.

| Field | Value |
| --- | --- |
| Source archive | [Cricsheet men's IPL JSON ZIP](https://cricsheet.org/downloads/ipl_male_json.zip) |
| Local path | `data/raw/ipl_male_json.zip` |
| Retrieved | December 7, 2026 |
| Match JSON files | 1,243 |
| Observed match dates | April 18, 2008 to May 31, 2026 |
| Cricsheet JSON format version | `1.3.0` |
| License | [Open Data Commons Attribution License 1.0](https://cricsheet.org/licensing/) |
| SHA-256 | `96095d5d091d155a459f99c20fcc5e641bcfe1812f81be5514e758a0ba0b5f4c` |

The match count and date range describe the contents of this ZIP before any eligibility filtering. The SHA-256 checksum identifies the exact archive used by the project.

<a id="chase-eligibility"></a>

### 📏 Chase eligibility

The first win-probability dataset includes completed men's IPL regulation chases with a known winner, an unrevised target, and a 20-over allowance. A chase can qualify if the team reaches its target or is all out before the 20 overs are used.

A match qualifies when all of these conditions hold:

- The regulation chase has a recorded target and enough delivery data to reconstruct the score, wickets, and legal-ball count.
- The chase had a 20-over allowance and the target was unrevised.
- The regulation chase ended with a winner. The chasing team reached the target, or the defending team won after the chase ended.
- The recorded winner is one of the two teams in the match.

For each excluded match, record its source match ID and one primary exclusion reason. If several reasons apply, use the first applicable reason in this order:

| Exclusion reason | When to use it |
| --- | --- |
| `abandoned_or_no_result` | The match was abandoned or recorded as having no result. |
| `tie_or_super_over` | The regulation scores were tied or a Super Over or eliminator decided the winner. |
| `shortened_or_revised_target` | The chase allowance was below 20 overs or the target was revised. |
| `missing_required_data` | Required information such as the chase, target, delivery records, or winner is missing. |
| `unsupported_chase` | The record cannot be reconstructed reliably or falls outside the rules above. |

For eligible matches, `Chasing team won` is `1` for a chasing-team win and `0` for a defending-team win.

| Example match ID | Classification |
| --- | --- |
| `1082591` | Eligible. The scheduled 20-over chase ended all out. |
| `1082595` | Eligible. The defending team won after the chase used all 120 legal balls. |
| `1370353` | `shortened_or_revised_target`. The revised chase had a 15-over allowance. |
| `1082625` | `tie_or_super_over`. Regulation play ended in a tie and an eliminator decided the match. |

<a id="dataset-tables"></a>

### 🧱 Dataset tables

The batch importer will write four related tables under `data/processed/`. Each table has a key that uniquely identifies a row and lets it link back to the source match.

The PostgreSQL table definitions, constraints, indexes, migration order, and repeatable
import command are documented in the [database notes](database/README.md).

| Table | One row represents | Unique key | Main fields |
| --- | --- | --- | --- |
| `matches` | One IPL match | `match_id` | Match date, season, both team names, recorded winner, chase eligibility, exclusion reason, chasing-team win label |
| `innings` | One recorded innings | `match_id`, `innings_number` | Batting team, scheduled overs when available, target runs when applicable |
| `deliveries` | One recorded delivery | `match_id`, `innings_number`, `delivery_index` | Source over index, delivery number within the over, team runs added, extra types, dismissal types, whether the ball was legal |
| `chase_states` | The chase situation immediately after one delivery | `match_id`, `innings_number`, `delivery_index` | Total runs, wickets lost, legal balls used, runs needed, balls left, wickets in hand, chase status |

**Keys and numbering**

- `match_id` comes from the Cricsheet JSON filename. Store it as text and use the same value in all four tables.
- `innings_number` starts at `1`. The first regulation innings is `1` and the regulation chase is `2`.
- `delivery_index` starts at `1` in each innings. It advances for every delivery record, including wides and no-balls.
- Keep the source over index zero-based. The delivery number within an over starts at `1` and restarts with each over.
- Each chase-state row uses the same key as the delivery that produced it.

**Outcome labels**

Store the chasing-team win label in `matches`. For an eligible chase, `1` means the chasing team won and `0` means the defending team won. Leave the label blank for excluded matches and record their primary exclusion reason.

**Example**

The key `(1082591, 2, 38)` links the 38th delivery record of the chase to its resulting chase state. At that point the score was 54/1 after 36 legal balls, leaving 154 runs needed from 84 balls with 9 wickets in hand.

<a id="reproduce-the-full-import"></a>

### 🔁 Reproduce the full import

Use the ZIP identified by the SHA-256 checksum in [Archive snapshot](#archive-snapshot). From the project root, run the full importer and the optional repeatability check in PowerShell.

```powershell
.\.venv\Scripts\python.exe .\backend\scripts\import_ipl_batch.py --all
.\backend\scripts\check_import_repeatability.ps1
```

The full importer writes `matches.csv`, `innings.csv`, `deliveries.csv`, and `chase_states.csv` under `data/processed/`. For this archive snapshot, the summary reports 1,243 exported matches, 1,179 eligible chases, and 64 exclusions. The repeatability check runs two full imports and verifies that all four CSV hashes and both summaries match.

<a id="chase-state-coverage"></a>

### 🗺️ Chase-state coverage

Measure exact and nearby coverage with:

```powershell
.\.venv\Scripts\python.exe .\backend\scripts\measure_chase_coverage.py
```

For the archived eligible dataset, the 60/36/5 state has 1 distinct match: 0 wins and 1 loss. The defined nearby comparison groups are:

| Group | Runs needed | Balls left | Wickets in hand | Observations | Distinct matches | Wins | Losses |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Exact | 60 | 36 | 5 | 1 | 1 | 0 | 1 |
| Narrow | 55-65 | 30-42 | 4-6 | 1,059 | 204 | 79 | 125 |
| Broad | 50-70 | 24-48 | 3-7 | 6,147 | 579 | 252 | 327 |

<a id="chronological-model-splits"></a>

### ✂️ Chronological model splits

Create reproducible train, validation, and test assignments for eligible matches:

```powershell
.\.venv\Scripts\python.exe .\backend\scripts\create_date_splits.py
```

The script targets 70% training, 15% validation, and 15% testing by eligible match count. It assigns whole match dates together and places each split strictly after the previous one in time. Because matches on a date cannot be divided across splits, actual counts may differ slightly from the targets. The output is `data/processed/match_splits.csv`; it records each eligible match ID, date, split, and chasing-team outcome. The command reports each split's date range, match count, and outcome counts.

| Split | Match dates | Matches | Chasing-team wins | Losses |
| --- | --- | ---: | ---: | ---: |
| Training | 2008-04-18 to 2021-10-13 | 825 | 461 | 364 |
| Validation | 2021-10-15 to 2024-04-16 | 177 | 85 | 92 |
| Test | 2024-04-17 to 2026-05-31 | 177 | 100 | 77 |

<a id="historical-chase-win-rate-baseline"></a>

### 📊 Historical chase win-rate baseline

After generating the match split file, run the training-only baseline:

```powershell
.\.venv\Scripts\python.exe .\backend\scripts\win_rate_baseline.py
```

An exact-state rate is considered too sparse when it has fewer than 30 training matches. This is a practical support threshold, not a guarantee of statistical precision. When exact support is sparse, the script compares the pre-defined narrow and broad windows below. It estimates each rate from training matches and selects the window with the lower Brier score on the same validation matches that reached the narrow window. The test split is not used in fitting or selection.

| Estimate | State range (runs / balls / wickets) | Training matches | Wins | Losses | Win rate |
| --- | --- | ---: | ---: | ---: | ---: |
| Exact | 60 / 36 / 5 | 0 | 0 | 0 | Not estimable |
| Narrow | 55-65 / 30-42 / 4-6 | 138 | 51 | 87 | 36.96% |
| Broad | 50-70 / 24-48 / 3-7 | 406 | 170 | 236 | 41.87% |

The validation selection cohort contained 39 narrow-window matches (15 wins, 24 losses). The narrow estimate's validation Brier score was 0.2369, compared with 0.2378 for broad, so the narrow baseline is selected. Its reported estimate is 36.96%, supported by 138 training matches. Validation scores are used only to select the comparison window; final held-out evaluation belongs to the later model-comparison task.

<a id="first-chase-logistic-model"></a>

### 🤖 First chase logistic model

Install the model dependency and train the first in-progress chase model:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\backend\scripts\train_chase_model.py
```

The model uses `runs_needed`, `balls_left`, and `wickets_in_hand` from each non-terminal
chase-state row. It excludes target reached, balls exhausted, and all-out terminal rows,
so the features contain only information available at the prediction point. The chasing
team outcome remains the target. `StandardScaler` and logistic regression are fitted only
on the 825 training matches, with no validation or test data used.

The command writes `models/chase_win_probability.joblib` and
`models/chase_win_probability.json`. The training run produced 95,136 in-progress
observations and a training-model probability of 30.06% at 60 runs needed, 36 balls left,
and five wickets in hand. This value is not a held-out estimate; see the test-set
comparison below.

<a id="baseline-and-logistic-model-comparison"></a>

### ⚖️ Baseline and logistic-model comparison

Compare the selected training-derived baseline with the logistic model on the untouched
test split:

```powershell
.\.venv\Scripts\python.exe .\backend\scripts\compare_chase_models.py
```

The comparison uses 177 test matches and 20,146 in-progress observations. The selected
narrow baseline remains 36.96%, supported by 138 training matches. It scored 0.2775
Brier and 0.7498 log loss on the test observations. The logistic model scored 0.1447
Brier and 0.4542 log loss.

| Chase stage | Balls left | Baseline Brier | Logistic Brier | Baseline log loss | Logistic log loss |
| --- | ---: | ---: | ---: | ---: | ---: |
| Opening | 72+ | 0.2833 | 0.1930 | 0.7617 | 0.5912 |
| Middle | 48-71 | 0.2809 | 0.1268 | 0.7568 | 0.3998 |
| Death | 24-47 | 0.2779 | 0.0976 | 0.7506 | 0.3220 |
| Final | 0-23 | 0.2532 | 0.0896 | 0.7001 | 0.3019 |

The logistic model was selected because it materially improved both scoring metrics and
provided useful state-dependent calibration. Calibration buckets and stage metrics are
saved with the comparison in `models/chase_model_comparison.json`. This is an
observation-level held-out check: repeated states from the same match are retained rather
than treated as independent matches.

<a id="first-innings-total-forecast"></a>

### 🔮 First-innings total forecast

Rebuild and evaluate the first-innings total forecast:

```powershell
.\.venv\Scripts\python.exe .\backend\scripts\forecast_first_innings.py
```

The forecast uses the same chronological match splits and first innings from eligible,
scheduled 20-over matches. It compares current-run-rate extrapolation
(`current_runs * 120 / legal_balls_used`) with a Ridge regression (`alpha=1.0`) using
legal balls used, wickets lost, and current runs. A `StandardScaler` is fitted only on
training data. Checkpoints are 36, 60, and 90 legal balls (6, 10, and 15 overs).

The model trained on 2,475 checkpoint observations from 825 training matches and was
evaluated on 530 observations from 177 test matches. One test innings did not reach the
90-ball checkpoint.

| Checkpoint | Test matches | Run-rate MAE | Model MAE | Run-rate RMSE | Model RMSE |
| --- | ---: | ---: | ---: | ---: | ---: |
| 36 legal balls | 177 | 32.35 | 26.59 | 40.44 | 32.04 |
| 60 legal balls | 177 | 22.65 | 21.00 | 28.19 | 25.75 |
| 90 legal balls | 176 | 13.92 | 11.66 | 17.31 | 14.78 |
| All checkpoints | 177 | 22.99 | 19.76 | 30.18 | 25.24 |

The script saves `models/first_innings_forecast.joblib` and the JSON evaluation report
at `models/first_innings_forecast.json`. The report also includes experimental interval
coverage diagnostics. Symmetric split-conformal intervals target 90% coverage, using
absolute residuals from the validation split to calibrate a separate radius at each
checkpoint. On the later test split, coverage was:

| Checkpoint | Test predictions | Intended coverage | Observed coverage | Mean interval width |
| --- | ---: | ---: | ---: | ---: |
| 36 legal balls | 177 | 90% | 82.49% | 87.03 runs |
| 60 legal balls | 177 | 90% | 87.57% | 77.43 runs |
| 90 legal balls | 176 | 90% | 90.91% | 49.14 runs |
| All checkpoints | 530 | 90% | 86.98% | 71.24 runs |

The test set contains 177 distinct matches; matches contribute up to three checkpoint
predictions, so these observation counts are not independent-match counts. Since the
first two checkpoints fall below the intended coverage, intervals remain diagnostic and
are not exposed by the API or app. Revisit calibration before serving them.

---

<a id="pre-match-model-experiment"></a>

## 🧪 Pre-match model experiment

Reproduce the team-and-venue pre-match experiment with:

```powershell
.\.venv\Scripts\python.exe .\backend\scripts\train_prematch_model.py
```

The script uses 1,218 matches with a recorded winner from the archive and chronological
date splits: 852 training, 183 validation, and 183 test matches. It predicts whether the
first-listed team wins. The inputs are pre-match Elo difference, each team's smoothed
prior win-rate difference at that venue, venue-experience difference, and the difference
in each team's share of prior matches played at the venue. Same-date matches share one
pre-date history snapshot. Elo and venue records are updated only after each date, so
known earlier results can inform later predictions. The scaler and logistic model are fit
on training matches only. Known franchise renames are normalized as listed in the JSON
report; other names are left distinct.

The saved artifacts are `models/prematch_win_probability.joblib` and
`models/prematch_model_comparison.json`. On the held-out test period (April 16, 2024 to
May 31, 2026), the 50% baseline scored **0.2500 Brier / 0.6931 log loss**. Elo alone
scored **0.2590 / 0.7116**, and the Elo-plus-venue logistic model scored **0.2586 /
0.7108**. Both learned approaches also trailed the baseline on validation. Although both
teams had five or more prior matches at the venue in 84 of 183 test matches, this
team-and-venue signal did not improve prediction enough to justify serving it. The model
is retained for research and is not exposed by the API or app. It also lacks toss,
lineup, player-availability, and explicit home-team inputs.

---

<a id="chase-simulator"></a>

## 🎲 Chase simulator

> [!WARNING]
> Research preview only, not a reliable forecast.

The research-preview simulator samples observed delivery transitions from eligible
training-period chases. For each step it selects up to 300 historical transitions with
similar overs remaining and wickets in hand, preferring the closest required run rates;
if the local pool is sparse it expands to nearby overs and wicket counts. It advances
runs, wickets, and legal balls until the chase is won, the side is all out, or the
scheduled balls are exhausted.

The app runs cumulative checkpoints at 100, 1,000, and 5,000 paths with seed 42. The API
allows a caller to provide a seed and increasing simulation checkpoints (up to 20,000
paths per checkpoint). The response includes the chase-win frequency and outcome counts
at each checkpoint, its change from the previous checkpoint, and the historical
transition support at the initial state. The same seed and request reproduce the same
paths. This is a historical transition-resampling experiment, not the calibrated chase
model or a reliable forecast: source deliveries are sampled independently, rare events
may be poorly represented, and no uncertainty guarantee is implied.

---

<a id="prediction-api-contract"></a>

## 🔌 Prediction API contract

The request and response schemas, examples, and error formats are specified in the
[OpenAPI contract](backend/openapi.json). FastAPI also serves interactive documentation
at `/docs`.

| Operation | Required request state | Supported conditions |
| --- | --- | --- |
| `POST /api/v1/chase/predict` | `runs_needed`, `balls_left`, `wickets_in_hand`, `scheduled_overs`, `target_revised`, `super_over` | Unrevised, non-Super-Over regulation chases scheduled for 20 overs. |
| `POST /api/v1/chase/simulate` | `runs_needed`, `balls_left`, `wickets_in_hand`, `scheduled_overs`, `target_revised`, `super_over`; optional `simulation_counts`, `seed` | Unrevised, non-Super-Over in-progress regulation chase scheduled for 20 overs; samples historical delivery transitions and reports cumulative outcomes at increasing simulation counts. |
| `POST /api/v1/first-innings/forecast` | `current_runs`, `legal_balls_used`, `wickets_lost`, `scheduled_overs`, `super_over` | Non-Super-Over regulation innings scheduled for 20 overs; in-progress estimates at 36, 60, or 90 legal balls. |
| `GET /api/v1/analysis/options` | None | Lists available players, teams, seasons, and venues from the source archive. |
| `GET /api/v1/analysis` | `entity_type`, `entity`; optional `season`, `venue`, `opponent`, `phase` | Historical player batting/bowling or team scoring/results, filtered to recorded regulation innings. |

Both operations return HTTP 200 with a discriminated `status`: `estimated` includes
the estimate, model and dataset versions, and available training support; `confirmed`
returns a rules-derived terminal result with `support: null`; `unavailable` identifies
`insufficient_evidence` and includes the support available. Invalid values or unsupported
conditions return HTTP 422 with `error.code` set to `invalid_input` or
`unsupported_condition`. The simulator returns cumulative outcome frequencies and
training transition support; missing transition data returns HTTP 503 with
`simulation_unavailable`. Missing prediction model artifacts return HTTP 503 with
`model_unavailable`. The OpenAPI document defines the response fields and examples.

---

<a id="player-and-team-analysis"></a>

## 👥 Player and team analysis

The app's analysis view uses Cricsheet's source JSON so player names, batter runs,
bowlers, and venue are retained without changing the validated prediction CSVs.
The archive is loaded on the first analysis request; analysis reports an unavailable
state if that archive is missing or invalid. Super Over innings are excluded.

The filters cover season, recorded venue, opponent, and innings phase. Phases use
legal balls within each innings: powerplay is the first 36 legal balls, middle overs
are legal balls 37–90, and death overs start after 90 legal balls. A phase filter
limits delivery metrics; team match results continue to reflect all matches matching
the season, venue, and opponent filters.

Batting runs use Cricsheet's batter-run field. Wides do not count as balls faced;
no-balls do. Batting dismissals exclude retired hurt. Bowling runs conceded include
wides and no-balls but exclude byes, leg-byes, and penalty runs; bowling balls exclude
wides and no-balls. Bowler wickets include bowled, caught, caught and bowled, hit the
ball twice, hit wicket, lbw, and stumped, and exclude run outs. Averages are not
reported where their denominator is zero. Each result includes its match or innings
sample size, and the interface labels unsupported averages as unavailable rather than
displaying a misleading zero.

---

<a id="playing-xi-selection-feasibility"></a>

## 🧩 Playing XI selection feasibility

The Cricsheet archive snapshot contains per-match `info.players` lists for all 1,243
matches (2,486 team-match lists total). Those lists contain names only: 1,929 lists
contain 11 names, 551 contain 12, and 6 contain 13. The records have player registry
IDs, but no player-role, current availability, squad-membership, or nationality fields.
A historical match list therefore cannot establish a present-day selection pool, who is
available, wicketkeeper or bowling roles, or the IPL overseas-player limit.

A future selector's proposed objective is to maximize projected net runs above a
defined replacement level for one fixture: projected batting runs plus expected
bowling runs saved, using only pre-fixture player history and reporting the supporting
sample. Proposed constraints are exactly 11 distinct players from the confirmed,
available match squad; at least one designated wicketkeeper; at least five designated
bowling options; and no more than four overseas players. These constraints require
explicit squad, availability, role, and nationality inputs.

This selection problem is **not currently feasible to evaluate from the archive**:
the candidate pool and required composition constraints cannot be verified, and there
is no validated projection objective to report. No optimization method was selected,
and no XI or objective value is fabricated. Revisit after adding a dated squad and
availability source with player roles and nationality.

---

<a id="research-lab"></a>

## 🔬 Research Lab

The app's Research Lab reads the saved evaluation reports in
`models/chase_state_coverage.json` and `models/chase_model_comparison.json`. It shows
the dataset and chronological split coverage, held-out Brier and log-loss scores,
probability calibration, and exact/narrow/broad support for the 60/36/5 state.
The exact state has one test match and no training or validation support; the
nearby-state baseline is displayed separately.

After updating the dataset or model evaluation reports, rebuild the frontend from
`frontend/` with `npm run build` so the view bundles the current saved report data.

---

<div align="center">

**Made with 🏏, 🐍 and ⚛️ at the University of Moratuwa**

[⬆️ Back to top](#first-research-question)

<img src="https://capsule-render.vercel.app/api?type=waving&height=120&section=footer&color=0:00f0ff,50:8c7bff,100:ff2bd6" alt="" width="100%">

</div>
