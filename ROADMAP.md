# CricIntel Roadmap

Follow the tasks in order within each phase. Start with the historical men's IPL archive from Cricsheet. The first research question is **how often does the chasing team win after reaching 60 runs needed from 36 legal balls with five wickets in hand?**

## Phase 1 — Strengthen the single-match tools

1. **Make the chase-state checker configurable.** Start with [check_chase_state.py](backend/scripts/check_chase_state.py). Let the user supply a CSV path, runs needed, balls left, and wickets in hand from the command line. Keep the current two-match sample and the 60/36/5 state as defaults. Reject negative or impossible values with a clear message.
2. **Give the checker a few real-data checks.** Use the two-match sample to verify three cases. The 60/36/5 state should have zero matches, 78/36/5 should find one loss, and 72/36/8 should find one win. Print the number of distinct matches, the number with decided outcomes, and the observed win rate when there are decided outcomes.
3. **Make the exported columns consistent.** Give each field a stable name and document its meaning. Keep total runs, wickets lost, legal balls used, and delivery order as separate numeric fields. Retain the match ID and outcome label. Keep the readable score string for display.
4. **Define how to handle delivery events.** Check how the existing calculation treats wides, no-balls, byes, leg-byes, and dismissals against real match records. Track team wickets separately from dismissals credited to a bowler. Record chase completion when a team reaches its target, runs out of legal balls, or is all out.
5. **Check three chases against the source records.** Use the original full chase, the shortened chase, and a third match covering a different outcome or delivery event. Record checkpoints from the JSON and add tests for cumulative totals, target and ball limits, and outcome labels.
6. **Keep data loading and chase calculations reusable.** Keep ZIP reading, chase-state calculation, terminal display, and CSV export in their own modules. Have the command-line scripts call those functions. This gives the batch importer and the API one place to get the chase rules.

## Phase 2 — Build the IPL dataset

1. **Record the archive version.** Note the Cricsheet download URL, retrieval date, SHA-256 checksum, license, JSON match count, and observed date coverage. Keep the original ZIP in `data/raw/` and generated files in `data/processed/`.
2. **Define the first research cohort.** Start with completed regulation chases with known outcomes and a supported 20-over target. Decide how to classify shortened or revised-target chases, ties, Super Overs, abandonments, and records with missing fields. Keep the exclusion reason for each match so the research sample is traceable.
3. **Define the dataset tables.** Plan separate records for matches, innings, deliveries, and chase states. Include the source match ID, date, season, and teams. Use inning and delivery indexes to link records and preserve their order. Keep the eventual winner available as a label for research.
4. **Build a batch import command.** Read match JSON files directly from the ZIP and reuse the single-match calculation. Start with a small batch that includes supported matches and at least one excluded match. Check the output for missing columns, duplicate IDs, and differences from the single-match export.
5. **Run the import across the archive.** Write the structured dataset and an import report. Include counts for archive records, imported matches, eligible chases, and exclusions by reason. Reconcile the counts and spot-check the generated rows against the source JSON.
6. **Make the import repeatable.** Run the same archive through the importer twice. Verify that row ordering, dataset contents, and quality counts agree. Document the commands and the archive checksum needed to rebuild the output.
7. **Measure chase-state coverage.** Run the checker on the full eligible dataset. Report distinct matches, wins, and losses for 60/36/5, with one contribution per match. Also record how many observations are available near that state so the first model can use a well-defined comparison group if exact matches are scarce.

## Phase 3 — Estimate win probability and forecast scores

1. **Split matches by date (done).** Use older matches for training, a later period for validation, and the latest period for testing. Assign each whole match to one split so its deliveries stay together. Record the date boundaries and counts for each split.
2. **Build the historical win-rate baseline (done).** Calculate the share of wins among eligible training matches that reached 60/36/5. If support is sparse, define a nearby-state rule using runs, balls, and wickets and choose its limits using training and validation data. Report the match count with every estimate.
3. **Train a first win-probability model (done).** Fit logistic regression using runs needed, balls left, and wickets in hand. Use only information available at the point of prediction. Keep the final winner as the prediction target and fit any preprocessing using the training data.
4. **Compare the baseline and model (done).** Evaluate both on the same held-out matches and record Brier score, log loss, and calibration. Check results at several stages of the chase and inspect where the model gives confident predictions with limited support. Record the reasons for choosing which model to serve.
5. **Build a first-innings score forecast (done).** Start with a current-run-rate baseline and compare it with a model that also uses overs or legal balls used and wickets lost. Evaluate at consistent points in the innings using mean absolute error and root mean squared error.
6. **Add forecast intervals after testing coverage (done).** Calibrate 90% intervals on validation residuals and evaluate coverage on later matches. Coverage is below target overall and at the 36- and 60-ball checkpoints, so intervals are documented but not displayed in the app.
7. **Save reproducible research results (done).** Record the archive version, feature list, chronological split, preprocessing, model settings, metrics, limitations, and reproduction commands. The exact 60/36/5 state has only one eligible historical match and none in training, so its empirical win rate is not reliably estimable.

## Phase 4 — Build the database, API, and frontend

1. **Define the PostgreSQL schema (done).** The initial migration in `database/migrations/` maps the validated dataset fields, keys, relationships, constraints, and indexes for match/date lookup and ordered deliveries.
2. **Import the validated dataset into PostgreSQL (done).** Add a repeatable import command and check database counts against the generated dataset. Running the import a second time should preserve one record per source ID.
3. **Define the API requests and responses (done).** Specify the inputs for chase prediction and first-innings forecasting. Include the estimate, model version, and available support in the response. Define how the API reports invalid inputs, completed innings, unsupported conditions, and insufficient evidence.
4. **Build the FastAPI endpoints (done).** Keep request handling separate from database access and model inference. Load the selected model artifacts and validate score, wicket, and ball values before prediction. Use the chase rules to return confirmed results for supported completed chases.
5. **Build the React interface (done).** Added responsive, keyboard-accessible chase and first-innings forecast forms. The interface displays match state, result, support counts, model and dataset versions, and loading, validation, API error, and unavailable states.
6. **Connect the app from end to end (done).** Browser-tested an estimated chase, a rules-confirmed completed chase, invalid API input, and a first-innings forecast. Verified the requests and responses, displayed results, and model/dataset identifiers. Reproduction steps are documented in the README.

## Phase 5 — Add replay and analysis features

1. **Build historical match replay (done).** Added API endpoints and a responsive replay view for eligible IPL chases. Replay reads the importer’s recorded delivery and chase-state tables, steps through deliveries, plots the chase model probability, confirms terminal states by cricket rules, and labels estimates retrospective when the match date is within the model’s training period.
2. **Create a Research Lab view.** Show the dataset coverage, model comparison metrics, calibration, and the number of comparable chases for the 60/36/5 question. Use the saved evaluation results so the page can be reproduced when the dataset or model changes.
3. **Add player and team analysis.** Calculate batting and bowling statistics using the correct attribution rules. Add filters for phase, season, venue, and opponent as the data supports them. Show sample sizes and identify metrics that cannot be calculated for the selected group.
4. **Explore pre-match predictions.** Add a separate pre-match model if historical team and venue information gives it enough support. Calculate inputs using information available before the match date. Evaluate the result against a simple historical baseline.
5. **Add a chase simulator if the core app is stable.** Simulate deliveries from an eligible chase state with a fixed random seed. Show the distribution of outcomes, the number of simulations, and how much the estimate changes as you increase the number of simulated chases.
6. **Explore playing XI selection if the player data supports it.** Define the selection objective and constraints for availability and squad composition before choosing an optimization method. Return the selected XI and its objective value, or explain which constraints prevented a feasible selection.

## Phase 6 — Verify and release

1. **Rebuild the project from a clean checkout.** Follow the setup instructions to install dependencies, obtain the archive, generate the dataset, recreate the models, and start the app. Record any missing setup steps and check that the published metrics can be reproduced.
2. **Run the final end-to-end checks.** Verify the archive import, prediction and forecast endpoints, and browser flows. Include cases for valid inputs, terminal states, unsupported situations, and missing model artifacts. Check any replay or analysis features included in the release.
3. **Review the app’s usability and response time.** Test keyboard navigation, chart labels, readability on narrow screens, and error messages. Time a typical local prediction request and record the conditions under which it was measured.
4. **Write the research report.** Explain the source data, eligibility rules, chronological split, models, evaluation results, and limitations. Give the observed support for 60/36/5 and show how the estimate changes when the comparison group changes.
5. **Prepare the README and demo.** Document the project layout, setup commands, one example prediction, and steps to reproduce the results. Prepare a short walkthrough from source data to the final estimate and cite the Cricsheet data license.
6. **Tag the first release on `main`.** Identify the archive and model versions used in the demo, summarize the features in the release, and record remaining work. Use the release tag as the reference point for future experiments.
