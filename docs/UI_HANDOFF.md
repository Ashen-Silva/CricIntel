Propose a distinctive, interactive redesign of CricIntel, then implement it screen by screen without breaking existing behaviour or inventing data.

# Claude handoff: CricIntel frontend redesign

You are helping Ashen redesign CricIntel. You cannot inspect the repository directly; use this evidence and the files/screenshots Ashen attaches. First present a design direction and screen-by-screen wireframes for approval. Do not write code until Ashen approves. Avoid a generic dashboard look. Keep the product research-led, make evidence and limitations visible, and do not imply that estimates are guarantees.

## 1. Project summary

CricIntel (Cricket Intelligence & Prediction System) is a local research app for historical men's Indian Premier League (IPL) cricket. Its first question is the chasing team's win probability at 60 runs needed, 36 legal balls remaining, and five wickets in hand. Intended audiences named on page 1 of the SRS are cricket fans, researchers/developers, analysts, and coaches/selectors.

**What exists in the frontend and API today**

- **Available:** chase win-probability estimates; rules-confirmed terminal chase results; first-innings total forecasts at supported innings checkpoints; delivery-by-delivery historical chase replay; player and team summary analysis; a Research Lab with dataset, evaluation, calibration, and state-support reports.
- **Available as a research preview:** reproducible chase simulations that resample historical training-period delivery transitions. The UI explicitly says they are exploratory, not match predictions.
- **Limited:** the exact 60/36/5 state has no training or validation matches and only one test match (a loss); the displayed logistic estimate is model-based, not an observed exact-state rate. An estimate can be unavailable if its model has no training evidence.
- **Not served in the app/API:** pre-match predictions and playing-XI selection. Pre-match experiments exist as saved research artifacts; the README and ROADMAP say they underperformed a 50% baseline and are not exposed. The archive does not establish squad availability, roles, or nationality needed for XI selection.
- **Not present in the inspected frontend:** live scores/feeds, accounts, payments, or public multi-user hosting. Page 1 of the SRS puts these outside its initial local release boundary.

The README says the app reads generated CSVs and model artifacts locally; the API does not require PostgreSQL to serve the inspected UI. The README documents a 1,243-record Cricsheet archive, 1,179 eligible chases, and chronological model splits (825 training matches). The currently checked-in model/research artifacts include the chase and first-innings models plus chase coverage/comparison and pre-match comparison files.

**Document discrepancies to retain, not paper over**

- SRS v0.1 page 1 describes an earlier command-line baseline with a two-chase sample, 217 delivery rows, and no exact 60/36/5 matches. The current code/docs describe a later full-archive API and React app. Treat the SRS as an older requirements snapshot, not evidence that the present app is still only a prototype.
- README's API table lists prediction, simulation, forecast, and analysis routes but omits the implemented replay list/detail routes (`GET /api/v1/replay/matches` and `GET /api/v1/replay/matches/{match_id}`).
- The ROADMAP marks Phases 1–6.5 largely complete, but the final Phase 6 item to tag a first release is not marked done; `git tag --list` returned no tags.
- The README says generated datasets and model artifacts are ignored by Git; the model JSON and joblib files are in fact Git-tracked. Ask Ashen which wording is intended before changing project-status docs.

## 2. Frontend stack

From `frontend/package.json` and the lockfile:

| Package | Declared version | Lock-resolved version |
|---|---:|---:|
| `react`, `react-dom` | `^19.3.1` | `19.3.1` |
| `@types/node` | `^26.6.12` | `26.6.12` |
| `@types/react` | `^19.3.3` | `19.3.4` |
| `@types/react-dom` | `^19.3.0` | `19.3.0` |
| `@vitejs/plugin-react` | `^6.3.1` | `6.3.1` |
| `oxlint` | `^1.97.0` | `1.98.0` |
| `typescript` | `~7.0.2` | `7.0.2` |
| `vite` | `^8.4.3` | `8.4.4` |

- Styling is plain CSS; there is no Tailwind or CSS-in-JS dependency.
- No chart, icon, or animation package is declared or imported. Charts are hand-built inline SVG; small arrows/symbols are text glyphs; CSS provides a 120 ms button transition.
- React function components/hooks and local component state are used. No router or external state-management library was found; this is one long page, not separate routed screens.
- Data fetching uses browser `fetch` against `/api/v1/...`. `App.tsx` has JSON helpers and `AbortController` for replay/list loading; `PlayerAnalysis.tsx` owns its options/results fetches and uses `AbortController` for options. Vite proxies `/api` to `http://127.0.0.1:8000`.
- `ResearchLab.tsx` imports local JSON reports at build time rather than fetching them from the API.

## 3. Structure

`frontend/src` contains these eight files; counts below are local line counts:

```text
frontend/src/
├── App.tsx              1,408 lines — page composition, forms, replay, API requests/results
├── App.css              1,038 lines — shared page, replay, forms, results, simulator, responsive styles
├── PlayerAnalysis.tsx     326 lines — analysis filters, API calls, player/team metrics
├── PlayerAnalysis.css    192 lines — analysis layout and responsive styles
├── ResearchLab.tsx       406 lines — local-report summaries, SVG calibration plot, tables
├── ResearchLab.css       370 lines — Research Lab panels, charts, tables, responsive styles
├── index.css              44 lines — global reset, font/color tokens, focus scroll margin
└── main.tsx               10 lines — React StrictMode mount and global imports
```

Composition: `main.tsx` mounts `App`; `App` renders header/intro, `HistoricalReplay`, `ChaseSimulatorPanel`, two prediction tool cards, `PlayerAnalysis`, `ResearchLab`, and footer. Replay and simulator are local functions in `App.tsx`; the analysis and Research Lab are separate imported components. There are no additional frontend source subdirectories.

The largest files are `App.tsx` and `App.css`; `ResearchLab.tsx` and its CSS are also substantial. The JSX for the app's unrelated workflows is concentrated in one 1,408-line file. Keep changes incremental and avoid replacing working behavior with a visual mockup.

## 4. Screens and user flows

This is a **single scrolling page**, not a routed multi-screen app.

### Header and intro

- Header: CricIntel wordmark and “IPL match intelligence”; the wordmark links to `/`.
- Intro: “Every over changes the equation,” states historical men's IPL scope and that estimates are not guarantees, and highlights the 60/36/5 research state.
- No navigation menu, tabs, or section links currently exist.

### Historical match replay

- Purpose: inspect an eligible historical chase one recorded delivery at a time and see the model's retrospective/current estimate.
- On mount, `GET /api/v1/replay/matches` loads the match list; the first match is selected automatically and its detail is fetched. Search filters the already-loaded list by team/date/season/match ID; unfiltered UI shows at most the latest 100 choices and says how many are available.
- User selects a chase, then uses Previous/Next or the range input to move across deliveries. Selection resets to the first delivery. The display includes target/season, score, over, runs/balls/wickets remaining, outcome/status, per-delivery runs/extras/dismissals, probability, model, and dataset.
- Inline SVG plots estimated chasing-team probability across the replay. A banner explicitly says whether the model training date is after the match (retrospective) or before it.
- Loading: “Loading matches…” / “Loading match replay…”. Empty list: “No matches available.” Errors are shown as `role="alert"`. Terminal deliveries show confirmed results; a null probability displays “Unavailable.” The API returns no list pagination parameters.

### Chase simulator

- Purpose: explore paths resampled from similar historical transitions, not predict a live match.
- Inputs default to 60 runs, 36 legal balls, and 5 wickets in hand; UI bounds are runs 1–500, balls 1–120, wickets 1–10. Request uses 20 scheduled overs, no revised target/Super Over, seed 42, checkpoints 100/1,000/5,000.
- Submit “Simulate chase outcomes.” Loading and API errors have status/alert roles. Results include win/loss frequencies, target/all-out/balls-exhausted counts, checkpoint changes, starting transition support/training matches, seed, and dataset. Initial view has a placeholder.
- Keep “research preview,” resampling method, fixed-seed reproducibility, and limitations visible. Do not relabel frequencies as calibrated probabilities.

### Chase win probability

- Inputs default to 60 runs needed, 36 legal balls, 5 wickets in hand; HTML constraints are nonnegative runs, 0–120 balls, 0–10 wickets. The UI sends fixed 20-over/unrevised/non-Super-Over flags to `POST /api/v1/chase/predict`.
- Submit “Estimate chase outcome.” Result statuses are **estimated**, **confirmed** (terminal cricket-rule outcome), and **unavailable** (insufficient model evidence). Results show input state, value/status, support, and expandable model/dataset identifiers. Browser/API errors use an alert; loading and initial placeholder are explicit.
- Runs needed 0 confirms a chasing win; 0 balls or 0 wickets in hand confirms a defending win.

### First-innings forecast

- Defaults to 82 runs, 60 legal balls, and 3 wickets lost. Ball selector offers 36/60/90 and 120; 36/60/90 are in-progress checkpoints, while 120 or 10 wickets returns the confirmed innings total.
- Submit “Forecast final total” to `POST /api/v1/first-innings/forecast`; same estimated/confirmed/unavailable result pattern, support, version details, loading/error/placeholder behavior.
- Forecast is only for scheduled 20-over regulation play; the UI fixes those flags. The UI does not offer a 30-ball checkpoint.

### Player & team analysis

- `GET /api/v1/analysis/options` supplies player/team/season/venue choices. User chooses player or team, entity, optional season/venue/opponent/phase, then submits.
- Player output shows batting and bowling totals/rates/averages; team output shows results and scoring/bowling totals. Null averages/rates display “Not available.” Footnotes explain bowling-wicket attribution and phase-filter behavior.
- Query loading disables the submit button; request errors are alerts. Options loading has no visible loading message; options failure replaces the form with an alert. There is no initial empty-results illustration.

### Research Lab

- A static, non-interactive page from bundled `models/chase_state_coverage.json` and `models/chase_model_comparison.json`.
- Shows archive/split summaries, baseline-vs-logistic Brier/log-loss bars, an inline-SVG calibration plot plus table, exact/narrow/broad chase support and outcomes.
- No network request/loading/empty/error UI. It throws if expected exact/narrow report groups are missing; these imports are required at build time.

## 5. Current visual design and confirmed usability/accessibility

- Palette in `index.css`: page `#fbfcf9`, paper `#fff`, ink `#1d2b22`, green `#235e42`, dark green `#194b34`, muted `#748077`, line `#e4e9e2`. Additional component colors are hard-coded, including chart green and status colors.
- Font stack starts with Inter, then system UI/Segoe UI; no local font asset or font loader is present.
- Main shell max width 1,180 px; side padding 56 px, 28 px below 900 px, 18 px below 520 px. Body minimum width is 320 px. Breakpoints: `App.css` 900/520/380 px, `PlayerAnalysis.css` 760/520 px, `ResearchLab.css` 900/600 px.
- Light styling only: no theme toggle or `prefers-color-scheme` styles. No `prefers-reduced-motion` override was found. Cards use borders, 8–12 px corner radii, pale backgrounds, subtle shadows, and generous section gaps.
- Repeated control styling exists across `App.css` and `PlayerAnalysis.css` (labels, select/input borders, focus ring); color/spacing values are also mixed between tokens and literals. No definite harmful CSS collision was verified.
- Confirmed in code: form controls have associated labels; focus-visible styles exist for inputs/selects, submit/step buttons and replay range; errors use `role="alert"` and loading uses `role="status"`; replay and calibration SVGs have accessible image labels; result/live state regions use `aria-live`; tables use row/column headers.
- Gaps Claude should preserve/improve: many supporting labels/table headings are 9–12 px; no dark theme or reduced-motion handling; one long page has no in-page navigation; player-options initial loading has no textual status. Do not claim a WCAG audit from this inspection.
- README records prior checks at 320/375/390/520/768/1,280 px with no horizontal page overflow, visible keyboard focus for replay/simulator controls, an accessible simulated 422 alert, and a 5.09:1 replay-axis/caption contrast ratio after a mobile chart fix. These are README-reported prior checks, not a new audit in this handoff task.

## 6. API contract

The API is FastAPI at `http://127.0.0.1:8000`; frontend development uses Vite's `/api` proxy. Request models reject extra fields and require strict typed values unless noted. Every supported prediction/simulation requires 20 scheduled overs, no revised target, and no Super Over.

| Method and path | Request fields / validation | Response |
|---|---|---|
| `GET /api/v1/replay/matches` | No query fields | `{matches:[ReplayMatchSummary...]}`; each match includes ID/date/season/teams/chasing & defending teams/target/winner/chase outcome. |
| `GET /api/v1/replay/matches/{match_id}` | Path `match_id` | Match summary, dataset version, training date range, retrospective flag, and ordered delivery states. Each delivery includes runs, wickets, legal balls, extras/dismissals, state, chase status, nullable probability, result status, model version. |
| `POST /api/v1/chase/predict` | `runs_needed` integer ≥0; `balls_left` integer 0–120; `wickets_in_hand` integer 0–10; `scheduled_overs` 1–20; required bools `target_revised`, `super_over`. | Estimated / confirmed / unavailable discriminated by `status`; probability may be null only when unavailable. |
| `POST /api/v1/first-innings/forecast` | `current_runs` integer ≥0; `legal_balls_used` integer 0–120; `wickets_lost` integer 0–10; `scheduled_overs` 1–20; required bool `super_over`. In-progress supported checkpoints: 36, 60, 90 balls. | Estimated final total / confirmed total with `all_out` or `scheduled_balls_exhausted` / unavailable. |
| `POST /api/v1/chase/simulate` | `runs_needed` 1–500, `balls_left` 1–120, `wickets_in_hand` 1–10, schedule 1–20, required revised/Super Over bools; optional `simulation_counts` (2–4 strictly increasing integers, each 1–20,000; default 100/1,000/5,000), `seed` 0–2,147,483,647 (default 42). | State, seed, dataset version, method, reference matches, initial transition support, cumulative outcome checkpoints. |
| `GET /api/v1/analysis/options` | None | `{players: string[], teams: string[], seasons: string[], venues: string[]}`. |
| `GET /api/v1/analysis` | Required `entity_type=player|team`, `entity` min length 1; optional `season`, `venue`, `opponent`; optional `phase=powerplay|middle|death`. | Discriminated player batting/bowling or team results/scoring metrics; undefined denominators are null. |

Error envelope is `{error:{code,message,details?}}`. `422` codes: `invalid_input` and `unsupported_condition`; `404`: `match_not_found` and `analysis_not_found`; `503`: `model_unavailable`, `dataset_unavailable`, `simulation_unavailable`, `analysis_unavailable`. Valid model requests with no training evidence return HTTP 200 and `status:"unavailable"` / `reason:"insufficient_evidence"`. Replay detail can return 503 if replay/model artifacts are missing.

### Local responses actually checked

The backend was run locally. These are shortened responses from this checkout; model/dataset IDs are left intact where useful.

`POST /api/v1/chase/predict` for the required 60/36/5 state (HTTP 200):

```json
{"status":"estimated","chasing_team_win_probability":0.3006097440833739,"model_version":"chase-logistic-v1","dataset_version":"cricsheet-ipl-male-2026-12-07-sha256-96095d5d091d155a459f99c20fcc5e641bcfe1812f81be5514e758a0ba0b5f4c","support":{"training_matches":825,"training_observations":95136}}
```

Terminal chase request with `runs_needed:0` (HTTP 200):

```json
{"status":"confirmed","chasing_team_win_probability":1.0,"confirmed_result":"chasing_team_won","model_version":"cricket-rules-v1","dataset_version":"cricsheet-ipl-male-2026-12-07-sha256-96095d5d091d155a459f99c20fcc5e641bcfe1812f81be5514e758a0ba0b5f4c","support":null}
```

Invalid `balls_left:121` (HTTP 422):

```json
{"error":{"code":"invalid_input","message":"Input should be less than or equal to 120","details":{"field":"balls_left"}}}
```

Unsupported `scheduled_overs:15` (HTTP 422):

```json
{"error":{"code":"unsupported_condition","message":"Prediction models support only scheduled 20-over regulation play.","details":{"field":"scheduled_overs","supported_value":20}}}
```

Forecast request 82 runs / 60 balls / 3 wickets (HTTP 200):

```json
{"status":"estimated","predicted_final_total":165.75553719828034,"model_version":"first-innings-linear-v1","dataset_version":"cricsheet-ipl-male-2026-12-07-sha256-96095d5d091d155a459f99c20fcc5e641bcfe1812f81be5514e758a0ba0b5f4c","support":{"training_matches":825,"training_observations":2475}}
```

Missing replay ID (HTTP 404):

```json
{"error":{"code":"match_not_found","message":"No eligible historical chase was found for match not-a-match."}}
```

Replay list returned 1,179 matches. The first detail response was match `1535465` (Gujarat Titans vs Royal Challengers Bengaluru, 2026-05-31), 109 deliveries; its first delivery had 1 run, 0 wickets, 1 legal ball, 155 needed from 119, 10 wickets in hand, estimated probability `0.7027238292262785`. Analysis options returned 806 players, 19 teams, 19 seasons, and 41 venues.

The 60/36/5 simulator request returned HTTP 200 with 825 reference training matches and 300 initial transitions. At 100/1,000/5,000 paths, chasing-win frequencies were 30.0% / 25.4% / 25.54%; at 5,000, 1,277 chase wins and 3,723 defending wins. This is a separate exploratory method, not the model estimate above.

The following status examples were also exercised against an in-memory instance of the same API with intentionally missing local artifacts (not the normal running app). These are failure-fixture outputs, not the current app's normal data state:

```json
{"error":{"code":"model_unavailable","message":"Required prediction model artifacts are unavailable."}}
{"error":{"code":"dataset_unavailable","message":"The historical replay dataset is not available."}}
{"error":{"code":"simulation_unavailable","message":"Historical delivery data for the chase simulator is unavailable."}}
{"error":{"code":"analysis_unavailable","message":"The Cricsheet source archive is not available for player and team analysis."}}
{"status":"unavailable","reason":"insufficient_evidence","chasing_team_win_probability":null,"model_version":"chase-logistic-v1","dataset_version":"cricsheet-ipl-male-2026-12-07-sha256-96095d5d091d155a459f99c20fcc5e641bcfe1812f81be5514e758a0ba0b5f4c","support":{"training_matches":0,"training_observations":0}}
```

## 7. Data available for visuals

| Visual / feature | Availability |
|---|---|
| Win probability over a chase | **(a) API now:** replay detail includes per-delivery probability/status and match metadata. `POST /chase/predict` is a scalar for a submitted state. |
| Match replay | **(a) API now:** replay list and detail routes return eligible matches and ordered delivery states; 1,179 were returned by the local API. |
| Calibration plot / chase model comparison | **(b) local files, already rendered in UI:** `models/chase_model_comparison.json` and `models/chase_state_coverage.json` are bundled into `ResearchLab`; there is no API report endpoint. |
| 60/36/5 direct, nearby, split support | **(b) local files, already rendered in UI:** coverage report has state groups/outcomes/split support. Exact state has one test match (loss), no exact train/validation support. |
| Player/team summary metrics | **(a) API now:** analysis options and analysis endpoints return historical aggregated metrics. They do not return a delivery-level player time series. |
| First-innings forecast | **(a) API now:** one forecast at supported state; the model artifact and evaluation JSON are local. Forecast comparison visuals beyond this result would need a new endpoint or bundled report data. |
| Simulation distribution / checkpoint convergence | **(a) API now:** the simulator returns cumulative outcome counts and frequencies; the UI displays these as text/table, not a chart. |
| Pre-match model comparison | **(b) files exist, not served:** `models/prematch_model_comparison.json` and model artifacts; README/ROADMAP say not exposed because held-out results underperformed the 50% baseline. |
| Playing-XI visual / selection | **(c) required data not available:** verified squad availability, roles, and nationality are absent per README/ROADMAP; do not make a selector or imply a valid lineup. |

## 8. Constraints, requirements, and Windows commands

### Requirements and non-negotiable behavior

- SRS file is `CricIntel SRS.pdf` (8 pages, version 0.1). I could visually inspect the first page and part of page 2 in the local PDF viewer, but could not extract/read all eight pages in this run. **The complete SRS UI requirements are NOT VERIFIED.** Page 1 visibly states the research focus, intended users, evidence/support emphasis, and a local-only initial-release boundary. Attach the PDF and treat its exact accessibility, error, sample-support, and attribution requirements as unverified until Ashen confirms them.
- Do not hide whether a result is estimated, rules-confirmed, unavailable, retrospective, or an exploratory simulation. Keep state, training support, model/dataset identity, and sample limitations legible.
- Do not invent exact-state evidence. The 60/36/5 estimate is about 30.06% from the logistic model; exact training support is zero and there is only one held-out exact-state loss. The nearby historical baseline is a different method and support group.
- Preserve Cricsheet attribution and the Open Data Commons Attribution License 1.0 link. The existing footer links to Cricsheet and says probabilities describe the documented dataset, not the future.
- Preserve labeled controls, keyboard-visible focus, meaningful chart descriptions, accessible loading/errors, and mobile behavior. Verify against the attached SRS; the README's prior checks are useful but not a full WCAG audit.
- Do not add a backend endpoint or imply new data exists without Ashen's approval. Prefer visuals driven by existing response fields or bundled report JSON.

### Windows PowerShell setup and commands

Run from the repository root. A clean checkout needs the documented Cricsheet source archive and generated artifacts before the complete app works:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Push-Location .\frontend
npm ci
Pop-Location
```

The README documents checksum verification for `data\raw\ipl_male_json.zip` and dataset/model rebuild scripts. After those artifacts exist, run the API and frontend in separate terminals:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000
```

```powershell
Set-Location .\frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

Frontend verification:

```powershell
Set-Location .\frontend
npm run build
npm run lint
```

`build` runs `tsc -b && vite build`; `lint` runs Oxlint. There is **no frontend test script** in `package.json`. Backend suite from root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s backend\tests -p "test_*.py"
```

## 9. Key source code and files to attach

The inspected frontend source is 3,794 lines total, so duplicating the full 1,408-line `App.tsx` plus the 1,038-line `App.css` and all page components here would make the handoff unwieldy. This prompt contains the verified component map and API/UI behavior instead. **Attach the original source files below to Claude**; do not paste a rewritten or partial mockup in their place:

1. `frontend/src/App.tsx` — main page, API helpers, forms, result states, replay and simulator.
2. `frontend/src/App.css` — shared/main responsive styles.
3. `frontend/src/main.tsx` and `frontend/src/index.css` — app entry and global styles/tokens.
4. `frontend/src/PlayerAnalysis.tsx` and `frontend/src/PlayerAnalysis.css`.
5. `frontend/src/ResearchLab.tsx` and `frontend/src/ResearchLab.css`.
6. `frontend/package.json`, `frontend/package-lock.json`, and `frontend/vite.config.ts`.
7. `backend/openapi.json` plus `backend/api/schemas.py` for the exact contract. Do not attach local environment files or credentials.

Please inspect each attached source file before proposing edits. The files are currently the authority for actual behavior; this handoff's summaries are not a substitute for preserving the implementation details.

## 10. Redesign ideas (suggestions, not existing features)

Ranked by likely user value versus effort; these are proposals only:

1. **High / medium:** Add compact in-page navigation or a guided section index so users can reach replay, prediction, analysis, and evidence without losing the single-page story.
2. **High / medium:** Make the 60/36/5 research state an interactive evidence card: distinguish model estimate, exact-state support, nearby baseline, and test evidence without conflating them.
3. **High / medium:** Improve replay as a match narrative with over/delivery markers, result event cues, and a usable mobile timeline, all sourced from current delivery fields.
4. **High / medium:** Add a clear visual breakdown to the existing simulator checkpoints and outcome categories; preserve the fixed seed, transition support, and research-preview caveat.
5. **High / medium:** Strengthen visual hierarchy for model/sample provenance and status labels so “estimated,” “confirmed,” “unavailable,” and “retrospective” are never color-only.
6. **Medium / low:** Add scenario presets for the existing supported prediction inputs and a reset-to-default action; do not imply presets are live match data.
7. **Medium / medium:** Add a theme choice and reduced-motion behavior, respecting contrast and user preferences.
8. **Medium / medium:** Visualize current player/team aggregate metrics (for example batting vs bowling or team outcomes) using only the API's actual totals and null handling; do not fabricate historical trend points.
9. **Medium / low:** Improve options-loading and empty-result guidance for player/team analysis while preserving its existing filters and error semantics.
10. **Medium / medium:** Add shareable URL state for selected section/filter/scenario only if Ashen wants deep links; no router or URL-synced state currently exists.

### Questions for Ashen

- Which audience should the first screen prioritize: casual cricket fan, researcher, analyst, or coach/selector?
- Should the page stay a single scroll, or may the redesign introduce section navigation or routes?
- Is a dark theme desired, and should it follow the OS or be user-selectable?
- Which existing view should receive the first implementation pass: replay, 60/36/5 evidence, simulator, predictions, or player/team analysis?
- What accessibility target should be used for acceptance, beyond the checks documented in the README?
- Should the current research-preview simulator stay prominent or be visually secondary to the evidence-backed estimate?
- Can the complete SRS be treated as current where it conflicts with the later README/ROADMAP, or should the README/current implementation take precedence?

### Files and screenshots Ashen should attach

- Attach the seven source/config groups listed in section 9, the complete `CricIntel SRS.pdf`, and (if useful) `README.md`, `ROADMAP.md`, and `backend/openapi.json`.
- Provide current screenshots at desktop (around 1,280–1,440 px) and mobile (390 px, plus 320 px) showing the full page sections. Include a replay with its retrospective banner/chart, a chase estimate and terminal result, forecast result, simulator output, player and team analysis, and the Research Lab.
- If possible, include screenshots of loading, empty match list, API error, unsupported forecast, unavailable estimate, and mobile replay states. These are useful approval references; do not fabricate screenshots if a state cannot be produced.
