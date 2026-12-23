# Phase 3 research results

## Research question and conclusion

The question is: **How often does the chasing team win after reaching 60 runs needed
from 36 legal balls with five wickets in hand?**

The archive contains just one eligible match that reached this exact state. It is in
the test split and ended in a chasing-team loss; no training or validation match reached
the exact state. This is not enough direct evidence to estimate the exact-state win rate.
The selected nearby-state baseline is 36.96%, based on 138 training matches in the
narrow comparison window. The logistic model returns 30.06% for 60/36/5, but that is a
model estimate, not an observed exact-state rate.

## Data snapshot and eligibility

| Property | Value |
| --- | --- |
| Source | [Cricsheet men's IPL JSON archive](https://cricsheet.org/downloads/ipl_male_json.zip) |
| Local archive | `data/raw/ipl_male_json.zip` |
| Retrieved | December 7, 2026 |
| JSON match records | 1,243 |
| Observed dates | April 18, 2008 to May 31, 2026 |
| Cricsheet JSON format | 1.3.0 |
| SHA-256 | `96095d5d091d155a459f99c20fcc5e641bcfe1812f81be5514e758a0ba0b5f4c` |
| License | [Open Data Commons Attribution License 1.0](https://cricsheet.org/licensing/) |

The analysis cohort contains 1,179 completed regulation chases with known outcomes,
unrevised targets, and supported 20-over allowances. The other 64 archive records are
excluded using the primary exclusion reasons documented in the [README](../README.md#chase-eligibility).

## Chronological evaluation design

All eligible matches are assigned as whole matches by date, so deliveries from a match
cannot cross splits. The split targets were 70% / 15% / 15%.

| Split | Match dates | Matches | Chasing-team wins | Losses |
| --- | --- | ---: | ---: | ---: |
| Training | 2008-04-18 to 2021-10-13 | 825 | 461 | 364 |
| Validation | 2021-10-15 to 2024-04-16 | 177 | 85 | 92 |
| Test | 2024-04-17 to 2026-05-31 | 177 | 100 | 77 |

The training split fits model parameters and preprocessing. Validation is used for
nearby-baseline selection and interval calibration. The final test split is reserved
for evaluation.

## Evidence for 60/36/5

| Measure | Training | Validation | Test | Total |
| --- | ---: | ---: | ---: | ---: |
| Exact-state observations | 0 | 0 | 1 | 1 |
| Distinct exact-state matches | 0 | 0 | 1 | 1 |
| Exact-state wins | 0 | 0 | 0 | 0 |
| Exact-state losses | 0 | 0 | 1 | 1 |

The sole exact-state observation was match `1529270`, assigned to test. Because no
training match reached the exact state, an empirical training-only exact rate is not
estimable. The one observed test loss is evidence about that match, not a reliable
population probability.

The nearby-state groups use inclusive tolerances around 60 runs needed, 36 balls left,
and five wickets in hand:

| Group | Runs needed | Balls left | Wickets in hand | Training matches | Wins | Losses | Training win rate |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| Narrow | 55-65 | 30-42 | 4-6 | 138 | 51 | 87 | 36.96% |
| Broad | 50-70 | 24-48 | 3-7 | 406 | 170 | 236 | 41.87% |

The narrow estimate was selected using 39 validation matches that reached the narrow
window (15 wins, 24 losses). Its validation Brier score was 0.2369, versus 0.2378 for
the broad estimate. The 36.96% rate is the chosen nearby-state baseline, not an exact
60/36/5 estimate.

## Chase win-probability model

The model artifact is `models/chase_win_probability.joblib`; metadata is in
`models/chase_win_probability.json`.

| Setting | Value |
| --- | --- |
| Model version | `chase-logistic-v1` |
| Target | Chasing-team win (`chasing_team_won`) |
| Features | `runs_needed`, `balls_left`, `wickets_in_hand` |
| Preprocessing | `StandardScaler`, fitted on training observations |
| Estimator | Logistic regression (`lbfgs`, `alpha=1.0`, `max_iter=1000`, `random_state=42`) |
| Training support | 95,136 in-progress states from 825 matches |
| Training dates | 2008-04-18 to 2021-10-13 |
| 60/36/5 prediction | 30.06% |

Terminal chase states are excluded from model fitting. The point estimate is a model
output; the training sample itself contains no exact 60/36/5 observations.

On the test split, both methods were scored on the same 20,146 in-progress observations
from 177 matches:

| Model | Brier score | Log loss |
| --- | ---: | ---: |
| Narrow historical baseline (36.96%) | 0.2775 | 0.7498 |
| Logistic regression | 0.1447 | 0.4542 |

### Test metrics by chase stage

| Stage | Balls left | Baseline Brier | Logistic Brier | Baseline log loss | Logistic log loss |
| --- | --- | ---: | ---: | ---: | ---: |
| Opening | 72+ | 0.2833 | 0.1930 | 0.7617 | 0.5912 |
| Middle | 48-71 | 0.2809 | 0.1268 | 0.7568 | 0.3998 |
| Death | 24-47 | 0.2779 | 0.0976 | 0.7506 | 0.3220 |
| Final | 0-23 | 0.2532 | 0.0896 | 0.7001 | 0.3019 |

The comparison supports using the logistic model over the constant nearby-state baseline
for general in-progress state predictions. It does not remove uncertainty for the exact
60/36/5 state, where direct support is absent from training.

### Logistic calibration on test observations

| Predicted-probability bin | Observations | Mean predicted probability | Observed win rate |
| --- | ---: | ---: | ---: |
| 0.0-0.1 | 5,586 | 4.03% | 8.72% |
| 0.1-0.2 | 2,420 | 14.39% | 27.93% |
| 0.2-0.3 | 1,591 | 24.85% | 45.88% |
| 0.3-0.4 | 1,496 | 34.91% | 59.56% |
| 0.4-0.5 | 1,195 | 45.17% | 64.85% |
| 0.5-0.6 | 1,202 | 54.98% | 79.03% |
| 0.6-0.7 | 1,168 | 65.29% | 90.67% |
| 0.7-0.8 | 1,636 | 75.34% | 95.11% |
| 0.8-0.9 | 2,120 | 85.14% | 98.30% |
| 0.9-1.0 | 1,732 | 94.85% | 96.59% |

The observed win rate exceeds the mean prediction in every bin, indicating that the
probabilities are under-confident on this test period. Bins summarize repeated
observations within matches and are not independent-match confidence intervals.

## First-innings total forecast

The artifact is `models/first_innings_forecast.joblib`; settings and evaluation results
are in `models/first_innings_forecast.json`.

| Setting | Value |
| --- | --- |
| Model version | `first-innings-linear-v1` |
| Target | Final first-innings total |
| Features | `legal_balls_used`, `wickets_lost`, `current_runs` |
| Checkpoints | 36, 60, and 90 legal balls |
| Preprocessing | `StandardScaler`, fitted on training observations |
| Estimator | Ridge regression (`alpha=1.0`) |
| Training support | 2,475 checkpoint observations from 825 matches |
| Baseline | `current_runs * 120 / legal_balls_used` |

The test set contains 530 checkpoint observations from 177 matches. One test innings did
not reach 90 legal balls.

| Checkpoint | Test matches | Run-rate MAE | Model MAE | Run-rate RMSE | Model RMSE |
| --- | ---: | ---: | ---: | ---: | ---: |
| 36 legal balls | 177 | 32.35 | 26.59 | 40.44 | 32.04 |
| 60 legal balls | 177 | 22.65 | 21.00 | 28.19 | 25.75 |
| 90 legal balls | 176 | 13.92 | 11.66 | 17.31 | 14.78 |
| All checkpoints | 177 | 22.99 | 19.76 | 30.18 | 25.24 |

## Forecast interval coverage

Experimental symmetric split-conformal intervals use a 90% intended coverage, with
absolute validation residuals to calibrate a separate radius for each checkpoint. Test
coverage on 177 later matches (530 checkpoint observations) was:

| Checkpoint | Observations | Intended coverage | Observed coverage | Mean width |
| --- | ---: | ---: | ---: | ---: |
| 36 legal balls | 177 | 90% | 82.49% | 87.03 runs |
| 60 legal balls | 177 | 90% | 87.57% | 77.43 runs |
| 90 legal balls | 176 | 90% | 90.91% | 49.14 runs |
| All checkpoints | 530 | 90% | 86.98% | 71.24 runs |

Intervals are diagnostic only and are not exposed by the API or app because coverage at
the first two checkpoints falls below the intended level.

## Reproducibility

Use Python 3.14 and the pinned model dependency in `requirements.txt`. Keep the Cricsheet
archive at `data/raw/ipl_male_json.zip` and verify its SHA-256 against the snapshot above.
From the repository root in Windows PowerShell:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\backend\scripts\import_ipl_batch.py --all
.\backend\scripts\check_import_repeatability.ps1
.\.venv\Scripts\python.exe .\backend\scripts\create_date_splits.py
.\.venv\Scripts\python.exe .\backend\scripts\win_rate_baseline.py
.\.venv\Scripts\python.exe .\backend\scripts\train_chase_model.py
.\.venv\Scripts\python.exe .\backend\scripts\compare_chase_models.py
.\.venv\Scripts\python.exe .\backend\scripts\measure_chase_coverage.py
.\.venv\Scripts\python.exe .\backend\scripts\forecast_first_innings.py
.\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
```

The scripts write the generated CSV datasets under `data/processed/` and the model
artifacts and JSON evaluation reports under `models/`, including the chase-state
coverage snapshot used by the Research Lab. Repeatability and reported
metrics are tied to the archive checksum, eligibility rules, split dates, and model
settings recorded above.

## Limitations

- The exact state has one observed match in the full dataset, no training or validation
  support, and only one test loss; neither the model estimate nor the nearby baseline
  establishes a precise exact-state win probability.
- The chase comparison scores 20,146 states from 177 matches. Multiple states from the
  same match are correlated, so these observation-level metrics should not be read as
  20,146 independent trials.
- The model uses only the listed state features and does not model team strength, venue,
  toss, weather, or other contextual factors.
- The chronological test period may differ from training and validation conditions.
- Forecast intervals fail the 90% target at two checkpoints and must not be presented as
  calibrated intervals to users.
- Results apply only to the stated Cricsheet archive snapshot and eligibility cohort.
