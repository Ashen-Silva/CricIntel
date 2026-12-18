# CricIntel

CricIntel is the Cricket Intelligence & Prediction System, a research project exploring how probability and statistics can help explain T20 cricket matches. The initial scope is historical men's Indian Premier League (IPL) matches.

## First research question

What is the probability that a chasing team wins when it needs 60 runs from 36 legal balls with five wickets remaining?

The first model will estimate that probability from comparable historical chases. I’ll report how many matches support the estimate and compare the baseline with logistic regression on later matches.

## Project status

CricIntel is in early development. The first milestone is to inspect Cricsheet match records and verify how deliveries affect the score, wickets, and legal-ball count.

## Local setup

From the project folder in Windows PowerShell:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe --version
```

## Data source

The project uses historical ball-by-ball data from [Cricsheet](https://cricsheet.org/), available under the [Open Data Commons Attribution License 1.0](https://cricsheet.org/licensing/). The original IPL JSON archive is stored locally under `data/raw/`.

### Archive snapshot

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
| SHA-256 | `96095d5d091d155a459f99c20fcc5e641bcfe1812f81be5514e758a0b0b5f4c` |

The match count and date range describe the contents of this ZIP before any eligibility filtering. The SHA-256 checksum identifies the exact archive used by the project.

### Chase eligibility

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

### Dataset tables

The batch importer will write four related tables under `data/processed/`. Each table has a key that uniquely identifies a row and lets it link back to the source match.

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

### PostgreSQL schema

The initial PostgreSQL migration is
[`database/migrations/001_initial_schema.sql`](database/migrations/001_initial_schema.sql).
[`database/migrations/002_scheduled_overs_numeric.sql`](database/migrations/002_scheduled_overs_numeric.sql)
preserves source values such as 9.2 scheduled overs in a numeric column.
It defines the four dataset tables, their primary and foreign keys, data checks, and
indexes. Match IDs are text; innings, deliveries, and chase states use composite keys
that preserve source ordering. The delivery primary key supports listing one innings
by `delivery_index`, and a match-date index supports chronological match queries.

Apply the migration to an empty PostgreSQL database, then import the validated CSV
tables. Install the Python dependencies first and set `CRICINTEL_DATABASE_URL` in the
current PowerShell session to your PostgreSQL connection URL:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:CRICINTEL_DATABASE_URL = "postgresql://<user>:<password>@localhost:5432/<database>"
psql $env:CRICINTEL_DATABASE_URL -v ON_ERROR_STOP=1 -f .\database\migrations\001_initial_schema.sql
psql $env:CRICINTEL_DATABASE_URL -v ON_ERROR_STOP=1 -f .\database\migrations\002_scheduled_overs_numeric.sql
.\.venv\Scripts\python.exe .\backend\scripts\import_dataset_postgres.py
```

The importer validates CSV columns, primary keys, and foreign-key relationships before
connecting. It loads parent tables before dependent tables, uses PostgreSQL upserts so
re-running the same import does not duplicate IDs, and verifies all four database row
counts against the CSVs inside one transaction. It expects a database containing only
this dataset; extra rows cause the transaction to roll back rather than being deleted.
The import command requires an available PostgreSQL server and the schema migration to
have been applied first.

The full import was verified against PostgreSQL and then repeated. Both runs reported
the expected counts: 1,243 matches, 2,514 innings, 295,732 deliveries, and 137,233
chase states. The second run completed with the same counts, confirming that the
upserts preserve one row per source key.

### Prediction API contract

The request and response contract for chase probabilities and first-innings total
forecasts is defined in
[`backend/openapi.json`](backend/openapi.json). It documents supported 20-over
conditions, forecast checkpoints, confirmed terminal results, model and dataset
versions, training support, validation errors, unsupported conditions, and
insufficient-evidence responses.

### Run the prediction API

Install the requirements and start the local FastAPI server from the project root:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.api.main:app --reload
```

The service loads the saved model artifacts and metadata from `models/` at startup.
Interactive endpoint documentation is available at `http://localhost:8000/docs`.
The prediction endpoints accept the complete match state in the request, so they do
not query PostgreSQL; request validation, model inference, and model artifact loading
are kept in separate modules. Missing artifacts produce a `503 model_unavailable`
response, while supported terminal states are confirmed from cricket rules without
calling the prediction models.

### Run the web interface

Start the API as described above, then open a second PowerShell terminal from the
project root and run the React development server:

```powershell
Set-Location .\frontend
npm install
npm run dev
```

Open the local URL printed by Vite. The interface provides forms for chase-win
probabilities and first-innings total forecasts. During development, Vite forwards
`/api` requests to `http://127.0.0.1:8000`; keep the API running in the other terminal.

The historical replay view lists eligible chases from `data/processed/`. If those
dataset files have not been generated, run the full import described in
[Reproduce the full import](#reproduce-the-full-import) and restart the API. Select a
match, then use the delivery slider or Previous/Next buttons to step through the
chase. The chart shows the model's estimated chasing-team win probability after each
delivery; reaching the target, being all out, or using all scheduled balls is shown as
a rules-confirmed result. Replays are labeled retrospective when their match date is
within the model's training date range.

#### Smoke-test the app

With both servers running, use the browser interface to check the main request flows:

1. Submit the default chase state (60 runs, 36 balls, 5 wickets). It should return an
   estimated probability of about 30.1%. Expand **Model and dataset details** to see
   the model version and archive identifier.
2. Set runs needed to `0` and submit again. The result should be confirmed as a
   chasing-team win.
3. Submit the default forecast (82 runs after 60 balls, 3 wickets lost). It should
   return an estimated total of about 165.8 runs. Expand the details to verify its
   model and dataset versions.
4. To check API validation, open `http://localhost:8000/docs`, expand
   `POST /api/v1/chase/predict`, and submit the example request with `balls_left` set
   to `121`. The API should return HTTP `422` with error code `invalid_input`.
   The interface also prevents out-of-range values in the form before sending them.

The browser's Network panel can be used to inspect each POST request and response.

### Reproduce the full import

Use the ZIP identified by the SHA-256 checksum in [Archive snapshot](#archive-snapshot). From the project root, run the full importer and the optional repeatability check in PowerShell.

```powershell
.\.venv\Scripts\python.exe .\backend\scripts\import_ipl_batch.py --all
.\backend\scripts\check_import_repeatability.ps1
```

The full importer writes `matches.csv`, `innings.csv`, `deliveries.csv`, and `chase_states.csv` under `data/processed/`. For this archive snapshot, the summary reports 1,243 exported matches, 1,179 eligible chases, and 64 exclusions. The repeatability check runs two full imports and verifies that all four CSV hashes and both summaries match.

### Chase-state coverage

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

### Chronological model splits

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

### Historical chase win-rate baseline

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

### First chase logistic model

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
and five wickets in hand. This value is not a held-out estimate and will be evaluated
against the baseline in the next roadmap task.

### Baseline and logistic-model comparison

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

### First-innings score forecast

Build and evaluate the current-run-rate baseline against a training-only linear forecast:

```powershell
.\.venv\Scripts\python.exe .\backend\scripts\forecast_first_innings.py
```

The forecast uses legal balls used, wickets lost, and current runs at 6, 10, and 15 overs
(36, 60, and 90 legal balls). It extrapolates the current-run-rate baseline to 120 legal
balls and fits a standardized Ridge model only on training-split observations.

The held-out test set contained 177 matches and 530 checkpoint observations.

| Checkpoint | Matches | Baseline MAE | Model MAE | Baseline RMSE | Model RMSE |
| --- | ---: | ---: | ---: | ---: | ---: |
| 36 balls | 177 | 32.35 | 26.59 | 40.44 | 32.04 |
| 60 balls | 177 | 22.65 | 21.00 | 28.19 | 25.75 |
| 90 balls | 176 | 13.92 | 11.66 | 17.31 | 14.78 |
| Overall | 177 | 22.99 | 19.76 | 30.18 | 25.24 |

The Ridge model outperformed the run-rate baseline overall and at every checkpoint.
It is saved in `models/first_innings_forecast.joblib`, with reproducible metrics and
feature metadata in `models/first_innings_forecast.json`.

#### Forecast interval coverage

The evaluation also calibrates symmetric 90% split-conformal intervals from absolute
validation residuals, separately for each checkpoint. The later test split is used only
to measure coverage. Interval bounds are not shown in the app: observed coverage fell
short of the 90% target overall and at the 36- and 60-ball checkpoints.

| Checkpoint | Test matches | Observed coverage | Mean interval width (runs) |
| --- | ---: | ---: | ---: |
| 36 balls | 177 | 82.49% | 87.03 |
| 60 balls | 177 | 87.57% | 77.43 |
| 90 balls | 176 | 90.91% | 49.14 |
| Overall | 177 | 86.98% | 71.24 |

The overall figure combines 530 checkpoint observations from 177 matches, so its
observations are repeated within matches. This is enough to expose the current
undercoverage, not to claim reliable coverage on future matches. Keep intervals out of
the app until calibration and later-match coverage improve. The per-checkpoint
calibration radii and observed results are recorded in
`models/first_innings_forecast.json`; rerun the forecast command above to reproduce them.

### Phase 3 research summary

#### Evidence for 60/36/5

The archive contains just one eligible match that reached the exact 60-runs-needed,
36-balls-left, five-wickets-in-hand state; the chasing team lost. No training match
reached the exact state, so the data do not support a reliable empirical win rate for
that precise situation.

The selected historical baseline uses the pre-defined narrow comparison group (55–65
runs needed, 30–42 balls left, 4–6 wickets in hand). It estimates a **36.96%** chase win
rate from 138 training matches (51 wins, 87 losses). The comparison group was selected
on validation data; it is a nearby-state estimate, not the observed rate at exactly
60/36/5. The logistic model's 30.06% output at 60/36/5 is a training-model prediction,
not a held-out estimate for that state.

The logistic model performed better than the selected baseline across 20,146
in-progress observations from 177 test matches (Brier score 0.1447 vs. 0.2775; log loss
0.4542 vs. 0.7498). These are observation-level metrics: multiple states from a match
are included, so they do not represent 20,146 independent matches or direct support
for the exact 60/36/5 estimate.

#### Saved configurations and results

| Model | Features | Training data and preprocessing | Saved metadata and evaluation |
| --- | --- | --- | --- |
| Chase win probability | `runs_needed`, `balls_left`, `wickets_in_hand` | 95,136 in-progress states from 825 training matches; `StandardScaler` fitted on training states; logistic regression (`lbfgs`, `alpha=1`, `max_iter=1000`, `random_state=42`) | [`chase_win_probability.json`](models/chase_win_probability.json), [`chase_model_comparison.json`](models/chase_model_comparison.json); model artifact: `models/chase_win_probability.joblib` |
| First-innings total | `legal_balls_used`, `wickets_lost`, `current_runs` | 2,475 training checkpoint observations; `StandardScaler` fitted on training observations; Ridge (`alpha=1`) | [`first_innings_forecast.json`](models/first_innings_forecast.json); model artifact: `models/first_innings_forecast.joblib` |

The split is chronological by whole match: training, April 18, 2008–October 13, 2021
(825 matches); validation, October 15, 2021–April 16, 2024 (177); and test, April 17,
2024–May 31, 2026 (177). The source archive, retrieval date, format version, license,
and SHA-256 are recorded in [Archive snapshot](#archive-snapshot).

#### Reproduce Phase 3

From the project root in Windows PowerShell, use the archive identified in
[Archive snapshot](#archive-snapshot), then run the following in order:

Install dependencies first if needed:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Then recreate the dataset, split, and model evaluations:

```powershell
.\.venv\Scripts\python.exe .\backend\scripts\import_ipl_batch.py --all
.\.venv\Scripts\python.exe .\backend\scripts\create_date_splits.py
.\.venv\Scripts\python.exe .\backend\scripts\win_rate_baseline.py
.\.venv\Scripts\python.exe .\backend\scripts\train_chase_model.py
.\.venv\Scripts\python.exe .\backend\scripts\compare_chase_models.py
.\.venv\Scripts\python.exe .\backend\scripts\forecast_first_innings.py
```

The import repeatability check is documented under [Reproduce the full import](#reproduce-the-full-import).

#### Limitations

- Results describe eligible historical men's IPL matches from this archive snapshot;
  they do not establish probabilities for other competitions or future rule changes.
- Exact-state support is one match overall and zero in training. The nearby baseline
  and model output are not substitutes for that missing evidence.
- Chase-model scores are calculated over repeated in-progress states and can give more
  weight to matches with more recorded states.
- The first-innings forecast's nominal 90% intervals achieved 86.98% overall test
  coverage and undercovered at the 36- and 60-ball checkpoints. They are not exposed in
  the app.
