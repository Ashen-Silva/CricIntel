import { useEffect, useState } from 'react'
import type { Dispatch, FormEvent, SetStateAction } from 'react'
import './App.css'
import PlayerAnalysis from './PlayerAnalysis'
import ResearchLab from './ResearchLab'

type ModelSupport = {
  training_matches: number | null
  training_observations: number
}

type ChaseResponse =
  | {
      status: 'estimated'
      chasing_team_win_probability: number
      model_version: string
      dataset_version: string
      support: ModelSupport
    }
  | {
      status: 'confirmed'
      chasing_team_win_probability: number
      confirmed_result: 'chasing_team_won' | 'defending_team_won'
      model_version: string
      dataset_version: string
      support: null
    }
  | {
      status: 'unavailable'
      reason: string
      chasing_team_win_probability: null
      model_version: string
      dataset_version: string
      support: ModelSupport
    }

type ForecastResponse =
  | {
      status: 'estimated'
      predicted_final_total: number
      model_version: string
      dataset_version: string
      support: ModelSupport
    }
  | {
      status: 'confirmed'
      confirmed_final_total: number
      completion_reason: 'all_out' | 'scheduled_balls_exhausted'
      model_version: string
      dataset_version: string
      support: null
    }
  | {
      status: 'unavailable'
      reason: string
      predicted_final_total: null
      model_version: string
      dataset_version: string
      support: ModelSupport
    }

type Submission<T> = {
  response: T
  state: string
}

type RequestState<T> = {
  loading: boolean
  error: string | null
  result: Submission<T> | null
}

type ApiErrorEnvelope = {
  error: {
    message: string
  }
}

type ChaseForm = {
  runsNeeded: string
  ballsLeft: string
  wicketsInHand: string
}

type ForecastForm = {
  currentRuns: string
  legalBallsUsed: string
  wicketsLost: string
}

type ReplayMatch = {
  match_id: string
  match_date: string
  season: string
  team_1: string
  team_2: string
  chasing_team: string
  defending_team: string
  target_runs: number
  recorded_winner: string
  chasing_team_won: boolean
}

type ReplayDelivery = {
  delivery_index: number
  over_index: number
  delivery_in_over: number
  team_runs_added: number
  extra_types: string[]
  dismissal_types: string[]
  total_runs: number
  wickets_lost: number
  legal_balls_used: number
  runs_needed: number
  balls_left: number
  wickets_in_hand: number
  chase_status: 'In progress' | 'Target reached' | 'All out' | 'Balls exhausted'
  win_probability: number | null
  status: 'estimated' | 'confirmed' | 'unavailable'
  model_version: string
}

type HistoricalReplay = {
  match: ReplayMatch
  dataset_version: string
  training_date_range: [string, string]
  replay_estimates_retrospective: boolean
  deliveries: ReplayDelivery[]
}

type ChaseSimulationCheckpoint = {
  simulations: number
  chasing_team_wins: number
  defending_team_wins: number
  chasing_team_win_probability: number
  change_from_previous: number | null
  outcome_distribution: Record<string, number>
}

type ChaseSimulation = {
  state: {
    runs_needed: number
    balls_left: number
    wickets_in_hand: number
  }
  seed: number
  dataset_version: string
  method: 'historical_transition_resampling'
  reference_training_matches: number
  initial_transition_support: number
  checkpoints: ChaseSimulationCheckpoint[]
}

type SimulationForm = {
  runsNeeded: string
  ballsLeft: string
  wicketsInHand: string
}

type ReplayRequestState = {
  loading: boolean
  error: string | null
  result: HistoricalReplay | null
}

const initialChaseForm: ChaseForm = {
  runsNeeded: '60',
  ballsLeft: '36',
  wicketsInHand: '5',
}

const initialForecastForm: ForecastForm = {
  currentRuns: '82',
  legalBallsUsed: '60',
  wicketsLost: '3',
}

const initialSimulationForm: SimulationForm = {
  runsNeeded: '60',
  ballsLeft: '36',
  wicketsInHand: '5',
}

const emptyRequestState = {
  loading: false,
  error: null,
  result: null,
}

function isApiErrorEnvelope(value: unknown): value is ApiErrorEnvelope {
  if (typeof value !== 'object' || value === null || !('error' in value)) {
    return false
  }

  const error = value.error
  return (
    typeof error === 'object' &&
    error !== null &&
    'message' in error &&
    typeof error.message === 'string'
  )
}

async function postJson<T>(path: string, payload: object): Promise<T> {
  const response = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })

  let body: unknown
  try {
    body = await response.json()
  } catch {
    throw new Error('The prediction API returned an unreadable response.')
  }

  if (!response.ok) {
    const message = isApiErrorEnvelope(body)
      ? body.error.message
      : `The prediction request failed (HTTP ${response.status}).`
    throw new Error(message)
  }

  return body as T
}

async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(path, { signal })
  let body: unknown
  try {
    body = await response.json()
  } catch {
    throw new Error('The prediction API returned an unreadable response.')
  }

  if (!response.ok) {
    const message = isApiErrorEnvelope(body)
      ? body.error.message
      : `The prediction request failed (HTTP ${response.status}).`
    throw new Error(message)
  }

  return body as T
}

async function submitRequest<T>(
  endpoint: string,
  payload: object,
  stateDescription: string,
  setRequest: Dispatch<SetStateAction<RequestState<T>>>,
) {
  setRequest({ loading: true, error: null, result: null })
  try {
    const response = await postJson<T>(endpoint, payload)
    setRequest({
      loading: false,
      error: null,
      result: { response, state: stateDescription },
    })
  } catch (error) {
    setRequest({
      loading: false,
      error:
        error instanceof Error
          ? error.message
          : 'The prediction request could not be completed.',
      result: null,
    })
  }
}

function NumberField({
  id,
  label,
  value,
  min,
  max,
  helper,
  onChange,
}: {
  id: string
  label: string
  value: string
  min: number
  max?: number
  helper?: string
  onChange: (value: string) => void
}) {
  const helperId = helper ? `${id}-help` : undefined

  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        type="number"
        inputMode="numeric"
        min={min}
        max={max}
        step="1"
        required
        value={value}
        aria-describedby={helperId}
        onChange={(event) => onChange(event.target.value)}
      />
      {helper && (
        <p className="field-help" id={helperId}>
          {helper}
        </p>
      )}
    </div>
  )
}

function Support({ support }: { support: ModelSupport | null }) {
  if (!support) {
    return <p className="support-note">Rules-based result; no model support needed.</p>
  }

  return (
    <p className="support-note">
      Training support:{' '}
      {support.training_matches === null
        ? 'match count unavailable'
        : `${support.training_matches.toLocaleString()} ${
            support.training_matches === 1 ? 'match' : 'matches'
          }`}
      {' · '}
      {support.training_observations.toLocaleString()}{' '}
      {support.training_observations === 1 ? 'observation' : 'observations'}
    </p>
  )
}

function ModelDetails({
  modelVersion,
  datasetVersion,
}: {
  modelVersion: string
  datasetVersion: string
}) {
  return (
    <details className="model-details">
      <summary>Model and dataset details</summary>
      <dl>
        <div>
          <dt>Model</dt>
          <dd>{modelVersion}</dd>
        </div>
        <div>
          <dt>Dataset</dt>
          <dd>{datasetVersion}</dd>
        </div>
      </dl>
    </details>
  )
}

function ChaseResult({ result }: { result: Submission<ChaseResponse> }) {
  const response = result.response
  const heading =
    response.status === 'estimated'
      ? 'Estimated chance to win'
      : response.status === 'confirmed'
        ? 'Result confirmed'
        : 'Estimate unavailable'
  const resultText =
    response.status === 'estimated'
      ? `${(response.chasing_team_win_probability * 100).toFixed(1)}%`
      : response.status === 'confirmed'
        ? response.confirmed_result === 'chasing_team_won'
          ? 'Chasing team won'
          : 'Defending team won'
        : 'Not enough model evidence'

  return (
    <ResultPanel
      status={response.status}
      title={heading}
      state={result.state}
      value={resultText}
    >
      {response.status === 'unavailable' && (
        <p className="result-explanation">
          The model cannot provide a reliable estimate for this chase state.
        </p>
      )}
      <Support support={response.support} />
      <ModelDetails
        modelVersion={response.model_version}
        datasetVersion={response.dataset_version}
      />
    </ResultPanel>
  )
}

function ForecastResult({ result }: { result: Submission<ForecastResponse> }) {
  const response = result.response
  const heading =
    response.status === 'estimated'
      ? 'Estimated final total'
      : response.status === 'confirmed'
        ? 'Innings total confirmed'
        : 'Forecast unavailable'
  const resultText =
    response.status === 'estimated'
      ? `${response.predicted_final_total.toFixed(1)} runs`
      : response.status === 'confirmed'
        ? `${response.confirmed_final_total} runs`
        : 'Not enough model evidence'

  return (
    <ResultPanel
      status={response.status}
      title={heading}
      state={result.state}
      value={resultText}
    >
      {response.status === 'unavailable' && (
        <p className="result-explanation">
          The model cannot provide a reliable forecast for this innings state.
        </p>
      )}
      <Support support={response.support} />
      <ModelDetails
        modelVersion={response.model_version}
        datasetVersion={response.dataset_version}
      />
    </ResultPanel>
  )
}

function ResultPanel({
  status,
  title,
  state,
  value,
  children,
}: {
  status: 'estimated' | 'confirmed' | 'unavailable'
  title: string
  state: string
  value: string
  children: React.ReactNode
}) {
  return (
    <section className={`result-panel result-${status}`} aria-live="polite">
      <div className="result-heading">
        <div>
          <p className="eyebrow">Match state</p>
          <p className="result-state">{state}</p>
        </div>
        <span className="status-tag">{status}</span>
      </div>
      <h3>{title}</h3>
      <p className="result-value">{value}</p>
      {children}
    </section>
  )
}

function RequestFeedback<T>({
  request,
  result,
}: {
  request: RequestState<T>
  result: (submission: Submission<T>) => React.ReactNode
}) {
  if (request.loading) {
    return (
      <p className="request-message" role="status">
        Calculating…
      </p>
    )
  }
  if (request.error) {
    return (
      <p className="request-error" role="alert">
        {request.error}
      </p>
    )
  }
  if (request.result) {
    return result(request.result)
  }
  return (
    <div className="result-placeholder">
      Your result will appear here after you submit the form.
    </div>
  )
}

function ReplayProbabilityChart({
  deliveries,
  selectedIndex,
}: {
  deliveries: ReplayDelivery[]
  selectedIndex: number
}) {
  const width = 720
  const height = 220
  const left = 84
  const right = 18
  const top = 14
  const bottom = 36
  const chartWidth = width - left - right
  const chartHeight = height - top - bottom
  const x = (index: number) =>
    left + (index / Math.max(deliveries.length - 1, 1)) * chartWidth
  const y = (probability: number) =>
    top + (1 - probability) * chartHeight
  const points = deliveries
    .map((delivery, index) =>
      delivery.win_probability === null
        ? null
        : `${x(index)},${y(delivery.win_probability)}`,
    )
    .filter((point): point is string => point !== null)
    .join(' ')
  const current = deliveries[selectedIndex]
  const currentProbability = current?.win_probability

  return (
    <div className="replay-chart">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label="Chasing team win probability across the match replay"
      >
        {[0, 0.5, 1].map((probability) => (
          <g key={probability}>
            <line
              x1={left}
              x2={width - right}
              y1={y(probability)}
              y2={y(probability)}
              className="chart-grid"
            />
            <text
              x={left - 9}
              y={y(probability) + 4}
              textAnchor="end"
              className="chart-axis"
            >
              {Math.round(probability * 100)}%
            </text>
          </g>
        ))}
        <polyline points={points} className="chart-line" />
        {currentProbability !== null && currentProbability !== undefined && (
          <circle
            cx={x(selectedIndex)}
            cy={y(currentProbability)}
            r="6"
            className="chart-current-point"
          />
        )}
        <text
          x={left}
          y={height - 8}
          textAnchor="start"
          className="chart-axis"
        >
          Start of chase
        </text>
        <text
          x={width - right}
          y={height - 8}
          textAnchor="end"
          className="chart-axis"
        >
          End of chase
        </text>
      </svg>
      <p className="chart-caption">
        Estimated chance of a chasing-team win after each recorded delivery.
      </p>
    </div>
  )
}

function HistoricalReplay({
  matches,
  matchesLoading,
  matchesError,
  selectedMatchId,
  onSelectMatch,
  replay,
  selectedDeliveryIndex,
  onSelectDelivery,
}: {
  matches: ReplayMatch[]
  matchesLoading: boolean
  matchesError: string | null
  selectedMatchId: string
  onSelectMatch: (matchId: string) => void
  replay: ReplayRequestState
  selectedDeliveryIndex: number
  onSelectDelivery: (index: number) => void
}) {
  const [matchSearch, setMatchSearch] = useState('')
  const replayData = replay.result
  const currentDelivery = replayData?.deliveries[selectedDeliveryIndex]
  const deliveryCount = replayData?.deliveries.length ?? 0
  const match = replayData?.match
  const searchTerm = matchSearch.trim().toLocaleLowerCase()
  const matchingMatches = searchTerm
    ? matches.filter((item) =>
        [
          item.match_id,
          item.match_date,
          item.season,
          item.team_1,
          item.team_2,
          item.chasing_team,
          item.defending_team,
        ]
          .join(' ')
          .toLocaleLowerCase()
          .includes(searchTerm),
      )
    : matches.slice(0, 100)
  const displayedMatches = [...matchingMatches]
  const currentMatch = matches.find(
    (item) => item.match_id === selectedMatchId,
  )
  if (
    currentMatch &&
    !displayedMatches.some((item) => item.match_id === currentMatch.match_id)
  ) {
    displayedMatches.unshift(currentMatch)
  }
  const legalOvers = currentDelivery
    ? `${Math.floor(currentDelivery.legal_balls_used / 6)}.${
        currentDelivery.legal_balls_used % 6
      }`
    : ''

  return (
    <section className="replay-section" aria-labelledby="replay-title">
      <div className="replay-intro">
        <div>
          <p className="eyebrow">Historical match replay</p>
          <h2 id="replay-title">One delivery at a time.</h2>
        </div>
        <p>
          Step through an eligible IPL chase and see how the model’s estimated
          win probability changes.
        </p>
      </div>

      <div className="replay-card">
        <div className="replay-selector">
          <div className="replay-match-select">
            <div className="replay-search">
              <label htmlFor="replay-match-search">
                Find by team, date, season, or match ID
              </label>
              <input
                id="replay-match-search"
                type="search"
                value={matchSearch}
                onChange={(event) => setMatchSearch(event.target.value)}
                placeholder="For example, Kolkata or 335982"
                disabled={matchesLoading || matches.length === 0}
              />
            </div>
            <label htmlFor="replay-match">Select an eligible chase</label>
            <select
              id="replay-match"
              value={selectedMatchId}
              onChange={(event) => onSelectMatch(event.target.value)}
              disabled={matchesLoading || matches.length === 0}
            >
              {matches.length === 0 && (
                <option value="">
                  {matchesLoading ? 'Loading matches…' : 'No matches available'}
                </option>
              )}
              {displayedMatches.map((item) => (
                <option key={item.match_id} value={item.match_id}>
                  {item.match_id === selectedMatchId &&
                  searchTerm &&
                  !matchingMatches.some(
                    (candidate) => candidate.match_id === item.match_id,
                  )
                    ? 'Current selection · '
                    : ''}
                  {item.match_date} · {item.chasing_team} vs {item.defending_team}
                  {' · '}
                  {item.chasing_team_won ? 'Chasing win' : 'Defending win'}
                </option>
              ))}
            </select>
            <p className="field-help">
              {searchTerm
                ? `${matchingMatches.length.toLocaleString()} matching ${
                    matchingMatches.length === 1 ? 'match' : 'matches'
                  }`
                : `Showing the latest ${Math.min(
                    matches.length,
                    100,
                  )} of ${matches.length.toLocaleString()} eligible chases; search to find others.`}
            </p>
          </div>
          {match && (
            <p className="replay-target">
              Target <strong>{match.target_runs}</strong>
              <span aria-hidden="true"> · </span>
              Season {match.season}
            </p>
          )}
        </div>

        {matchesError && (
          <p className="request-error" role="alert">
            {matchesError}
          </p>
        )}
        {replay.loading && (
          <p className="request-message" role="status">
            Loading match replay…
          </p>
        )}
        {replay.error && (
          <p className="request-error" role="alert">
            {replay.error}
          </p>
        )}
        {replayData && match && currentDelivery && (
          <>
            <div
              className={`retrospective-banner ${
                replayData.replay_estimates_retrospective
                  ? 'retrospective-warning'
                  : ''
              }`}
              role="note"
            >
              <span className="retrospective-icon" aria-hidden="true">
                {replayData.replay_estimates_retrospective ? '↶' : 'i'}
              </span>
              <span>
                {replayData.replay_estimates_retrospective
                  ? `Retrospective replay: this model was trained through ${replayData.training_date_range[1]}, after this match took place.`
                  : `The model was trained through ${replayData.training_date_range[1]}, before this match.`}
              </span>
            </div>

            <ReplayProbabilityChart
              deliveries={replayData.deliveries}
              selectedIndex={selectedDeliveryIndex}
            />

            <div className="replay-current-state" aria-live="polite">
              <div className="replay-score">
                <p className="eyebrow">Chase state</p>
                <p className="replay-score-value">
                  {currentDelivery.total_runs}/{currentDelivery.wickets_lost}
                </p>
                <p className="replay-overs">
                  {legalOvers} overs · Target {match.target_runs}
                </p>
              </div>
              <div className="replay-stat">
                <span>Runs needed</span>
                <strong>{currentDelivery.runs_needed}</strong>
              </div>
              <div className="replay-stat">
                <span>Balls left</span>
                <strong>{currentDelivery.balls_left}</strong>
              </div>
              <div className="replay-stat">
                <span>Wickets in hand</span>
                <strong>{currentDelivery.wickets_in_hand}</strong>
              </div>
              <div className="replay-stat replay-probability">
                <span>Chase win probability</span>
                <strong>
                  {currentDelivery.win_probability === null
                    ? 'Unavailable'
                    : `${(
                        currentDelivery.win_probability * 100
                      ).toFixed(1)}%`}
                </strong>
              </div>
            </div>

            <div className="delivery-controls">
              <button
                type="button"
                className="step-button"
                onClick={() =>
                  onSelectDelivery(Math.max(0, selectedDeliveryIndex - 1))
                }
                disabled={selectedDeliveryIndex === 0}
                aria-label="Previous delivery"
              >
                ← Previous
              </button>
              <label htmlFor="replay-delivery">
                Delivery {currentDelivery.over_index + 1}.
                {currentDelivery.delivery_in_over}
                {' · '}
                {selectedDeliveryIndex + 1} of {deliveryCount}
              </label>
              <button
                type="button"
                className="step-button"
                onClick={() =>
                  onSelectDelivery(
                    Math.min(deliveryCount - 1, selectedDeliveryIndex + 1),
                  )
                }
                disabled={selectedDeliveryIndex >= deliveryCount - 1}
                aria-label="Next delivery"
              >
                Next →
              </button>
            </div>
            <input
              id="replay-delivery"
              className="delivery-range"
              type="range"
              min={0}
              max={deliveryCount - 1}
              step={1}
              value={selectedDeliveryIndex}
              onChange={(event) =>
                onSelectDelivery(Number(event.target.value))
              }
              aria-label="Choose replay delivery"
            />
            <div className="delivery-outcome">
              <span className={`delivery-status status-${currentDelivery.status}`}>
                {currentDelivery.chase_status}
              </span>
              <span>
                Delivery runs: {currentDelivery.team_runs_added}
                {currentDelivery.extra_types.length > 0 &&
                  ` · Extras: ${currentDelivery.extra_types.join(', ')}`}
                {currentDelivery.dismissal_types.length > 0 &&
                  ` · Wickets: ${currentDelivery.dismissal_types.join(', ')}`}
              </span>
            </div>
            <ModelDetails
              modelVersion={currentDelivery.model_version}
              datasetVersion={replayData.dataset_version}
            />
          </>
        )}
      </div>
    </section>
  )
}

function ChaseSimulatorPanel({
  form,
  request,
  onFieldChange,
  onSubmit,
}: {
  form: SimulationForm
  request: RequestState<ChaseSimulation>
  onFieldChange: (field: keyof SimulationForm, value: string) => void
  onSubmit: (event: FormEvent<HTMLFormElement>) => void
}) {
  const result = request.result?.response
  const finalCheckpoint = result?.checkpoints.at(-1)

  return (
    <section className="simulator-section" aria-labelledby="simulator-title">
      <div className="replay-intro">
        <div>
          <p className="eyebrow">Chase simulator · research preview</p>
          <h2 id="simulator-title">Explore possible chase outcomes.</h2>
        </div>
        <p>
          Simulated deliveries are resampled from similar states in historical
          training chases. Results are exploratory, not match predictions.
        </p>
      </div>
      <div className="simulator-card">
        <form className="simulator-form" onSubmit={onSubmit}>
          <div className="field-grid">
            <NumberField
              id="simulation-runs-needed"
              label="Runs still needed"
              value={form.runsNeeded}
              min={1}
              max={500}
              onChange={(value) => onFieldChange('runsNeeded', value)}
            />
            <NumberField
              id="simulation-balls-left"
              label="Legal balls left"
              value={form.ballsLeft}
              min={1}
              max={120}
              onChange={(value) => onFieldChange('ballsLeft', value)}
            />
            <NumberField
              id="simulation-wickets-in-hand"
              label="Wickets in hand"
              value={form.wicketsInHand}
              min={1}
              max={10}
              onChange={(value) => onFieldChange('wicketsInHand', value)}
            />
          </div>
          <p className="form-note">
            Fixed seed 42 · checkpoints at 100, 1,000, and 5,000 simulations.
          </p>
          <button
            className="submit-button"
            type="submit"
            disabled={request.loading}
          >
            {request.loading ? 'Simulating…' : 'Simulate chase outcomes'}
            <span aria-hidden="true">↗</span>
          </button>
        </form>

        {request.loading && (
          <p className="request-message" role="status">
            Simulating historical delivery paths…
          </p>
        )}
        {request.error && (
          <p className="request-error" role="alert">
            {request.error}
          </p>
        )}
        {result && finalCheckpoint && (
          <div className="simulation-results" aria-live="polite">
            <p className="eyebrow">
              Outcome frequencies at {finalCheckpoint.simulations.toLocaleString()}{' '}
              simulations
            </p>
            <div className="simulation-outcome-summary">
              <p>
                Chasing wins <strong>{finalCheckpoint.chasing_team_wins.toLocaleString()}</strong>
              </p>
              <p>
                Defending wins <strong>{finalCheckpoint.defending_team_wins.toLocaleString()}</strong>
              </p>
              <p>
                Chase-win frequency{' '}
                <strong>
                  {(finalCheckpoint.chasing_team_win_probability * 100).toFixed(1)}%
                </strong>
              </p>
            </div>
            <ul className="simulation-reasons" aria-label="Final outcome breakdown">
              {Object.entries(finalCheckpoint.outcome_distribution).map(
                ([reason, count]) => (
                  <li key={reason}>
                    <span>
                      {reason === 'target_reached'
                        ? 'Target reached'
                        : reason === 'all_out'
                          ? 'All out'
                          : 'Balls exhausted'}
                    </span>
                    <strong>{count.toLocaleString()}</strong>
                  </li>
                ),
              )}
            </ul>
            <div className="simulation-table-wrap">
              <table className="simulation-table">
                <thead>
                  <tr>
                    <th scope="col">Simulations</th>
                    <th scope="col">Chasing wins</th>
                    <th scope="col">Defending wins</th>
                    <th scope="col">Chase-win frequency</th>
                    <th scope="col">Change from prior</th>
                  </tr>
                </thead>
                <tbody>
                  {result.checkpoints.map((checkpoint) => (
                    <tr key={checkpoint.simulations}>
                      <th scope="row">{checkpoint.simulations.toLocaleString()}</th>
                      <td>{checkpoint.chasing_team_wins.toLocaleString()}</td>
                      <td>{checkpoint.defending_team_wins.toLocaleString()}</td>
                      <td>
                        {(checkpoint.chasing_team_win_probability * 100).toFixed(1)}%
                      </td>
                      <td>
                        {checkpoint.change_from_previous === null
                          ? '—'
                          : `${(checkpoint.change_from_previous * 100).toFixed(1)} points`}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="simulation-note">
              Resampled {result.initial_transition_support.toLocaleString()} nearby
              historical delivery transitions at the starting state from{' '}
              {result.reference_training_matches.toLocaleString()} training matches.
              A fixed seed makes this run reproducible; later checkpoints reuse the
              same path sequence. Frequencies depend on this historical sample and
              the transition-matching method.
            </p>
            <ModelDetails
              modelVersion="historical-transition-resampling-v1"
              datasetVersion={result.dataset_version}
            />
          </div>
        )}
        {!request.loading && !request.error && !result && (
          <div className="result-placeholder">
            Simulation outcomes and convergence will appear here.
          </div>
        )}
      </div>
    </section>
  )
}

function App() {
  const [chaseForm, setChaseForm] = useState(initialChaseForm)
  const [forecastForm, setForecastForm] = useState(initialForecastForm)
  const [simulationForm, setSimulationForm] = useState(initialSimulationForm)
  const [chaseRequest, setChaseRequest] = useState<RequestState<ChaseResponse>>(
    emptyRequestState,
  )
  const [forecastRequest, setForecastRequest] = useState<
    RequestState<ForecastResponse>
  >(emptyRequestState)
  const [simulationRequest, setSimulationRequest] = useState<
    RequestState<ChaseSimulation>
  >(emptyRequestState)
  const [replayMatches, setReplayMatches] = useState<ReplayMatch[]>([])
  const [replayMatchesLoading, setReplayMatchesLoading] = useState(true)
  const [replayMatchesError, setReplayMatchesError] = useState<string | null>(
    null,
  )
  const [selectedMatchId, setSelectedMatchId] = useState('')
  const [replayRequest, setReplayRequest] = useState<ReplayRequestState>({
    loading: false,
    error: null,
    result: null,
  })
  const [selectedDeliveryIndex, setSelectedDeliveryIndex] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    async function loadMatches() {
      setReplayMatchesLoading(true)
      setReplayMatchesError(null)
      try {
        const response = await getJson<{ matches: ReplayMatch[] }>(
          '/api/v1/replay/matches',
          controller.signal,
        )
        setReplayMatches(response.matches)
        const firstMatchId = response.matches[0]?.match_id ?? ''
        if (firstMatchId) {
          setReplayRequest({ loading: true, error: null, result: null })
        }
        setSelectedMatchId(firstMatchId)
      } catch (error) {
        if (!controller.signal.aborted) {
          setReplayMatchesError(
            error instanceof Error
              ? error.message
              : 'Unable to load historical matches.',
          )
        }
      } finally {
        if (!controller.signal.aborted) {
          setReplayMatchesLoading(false)
        }
      }
    }

    void loadMatches()
    return () => controller.abort()
  }, [])

  useEffect(() => {
    if (!selectedMatchId) {
      return
    }

    const controller = new AbortController()
    async function loadReplay() {
      try {
        const result = await getJson<HistoricalReplay>(
          `/api/v1/replay/matches/${encodeURIComponent(selectedMatchId)}`,
          controller.signal,
        )
        setReplayRequest({ loading: false, error: null, result })
      } catch (error) {
        if (!controller.signal.aborted) {
          setReplayRequest({
            loading: false,
            error:
              error instanceof Error
                ? error.message
                : 'Unable to load this match replay.',
            result: null,
          })
        }
      }
    }

    void loadReplay()
    return () => controller.abort()
  }, [selectedMatchId])

  function updateChaseField(field: keyof ChaseForm, value: string) {
    setChaseForm((current) => ({ ...current, [field]: value }))
  }

  function updateForecastField(field: keyof ForecastForm, value: string) {
    setForecastForm((current) => ({ ...current, [field]: value }))
  }

  function updateSimulationField(field: keyof SimulationForm, value: string) {
    setSimulationForm((current) => ({ ...current, [field]: value }))
  }

  function selectReplayMatch(matchId: string) {
    setSelectedDeliveryIndex(0)
    setReplayRequest({
      loading: Boolean(matchId),
      error: null,
      result: null,
    })
    setSelectedMatchId(matchId)
  }

  function handleChaseSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!event.currentTarget.reportValidity()) return

    const runsNeeded = Number(chaseForm.runsNeeded)
    const ballsLeft = Number(chaseForm.ballsLeft)
    const wicketsInHand = Number(chaseForm.wicketsInHand)

    void submitRequest(
      '/api/v1/chase/predict',
      {
        runs_needed: runsNeeded,
        balls_left: ballsLeft,
        wickets_in_hand: wicketsInHand,
        scheduled_overs: 20,
        target_revised: false,
        super_over: false,
      },
      `${runsNeeded} runs needed · ${ballsLeft} balls left · ${wicketsInHand} wickets in hand`,
      setChaseRequest,
    )
  }

  function handleForecastSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!event.currentTarget.reportValidity()) return

    const currentRuns = Number(forecastForm.currentRuns)
    const legalBallsUsed = Number(forecastForm.legalBallsUsed)
    const wicketsLost = Number(forecastForm.wicketsLost)

    void submitRequest(
      '/api/v1/first-innings/forecast',
      {
        current_runs: currentRuns,
        legal_balls_used: legalBallsUsed,
        wickets_lost: wicketsLost,
        scheduled_overs: 20,
        super_over: false,
      },
      `${currentRuns} runs · ${legalBallsUsed} legal balls · ${wicketsLost} wickets lost`,
      setForecastRequest,
    )
  }

  function handleSimulationSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!event.currentTarget.reportValidity()) return

    const runsNeeded = Number(simulationForm.runsNeeded)
    const ballsLeft = Number(simulationForm.ballsLeft)
    const wicketsInHand = Number(simulationForm.wicketsInHand)

    void submitRequest(
      '/api/v1/chase/simulate',
      {
        runs_needed: runsNeeded,
        balls_left: ballsLeft,
        wickets_in_hand: wicketsInHand,
        scheduled_overs: 20,
        target_revised: false,
        super_over: false,
        simulation_counts: [100, 1000, 5000],
        seed: 42,
      },
      `${runsNeeded} runs needed · ${ballsLeft} balls left · ${wicketsInHand} wickets in hand`,
      setSimulationRequest,
    )
  }

  return (
    <div className="app-shell">
      <header className="site-header">
        <a className="wordmark" href="/" aria-label="CricIntel home">
          <span className="wordmark-mark" aria-hidden="true">
            CI
          </span>
          CricIntel
        </a>
        <span className="header-note">IPL match intelligence</span>
      </header>

      <main>
        <section className="intro" aria-labelledby="page-title">
          <p className="eyebrow">A data-led view of the game</p>
          <h1 id="page-title">
            Every over changes
            <br />
            <span>the equation.</span>
          </h1>
          <p className="intro-copy">
            Explore a historical IPL chase or forecast a first-innings total.
            Estimates use past men’s IPL matches; they are not guarantees.
          </p>
          <div className="research-question">
            <span className="research-dot" aria-hidden="true" />
            <p>
              Research state <strong>60 needed · 36 balls · 5 wickets</strong>
            </p>
          </div>
        </section>

        <HistoricalReplay
          matches={replayMatches}
          matchesLoading={replayMatchesLoading}
          matchesError={replayMatchesError}
          selectedMatchId={selectedMatchId}
          onSelectMatch={selectReplayMatch}
          replay={replayRequest}
          selectedDeliveryIndex={selectedDeliveryIndex}
          onSelectDelivery={setSelectedDeliveryIndex}
        />

        <ChaseSimulatorPanel
          form={simulationForm}
          request={simulationRequest}
          onFieldChange={updateSimulationField}
          onSubmit={handleSimulationSubmit}
        />

        <section className="tools-grid" aria-label="Prediction tools">
          <article className="tool-card">
            <div className="card-kicker">
              <span>01</span>
              <span>CHASE WIN PROBABILITY</span>
            </div>
            <h2>Can they get there?</h2>
            <p className="card-description">
              Enter the current chase state for an estimate of the batting
              team’s chance to win.
            </p>

            <form className="prediction-form" onSubmit={handleChaseSubmit}>
              <div className="field-grid">
                <NumberField
                  id="runs-needed"
                  label="Runs still needed"
                  value={chaseForm.runsNeeded}
                  min={0}
                  helper="Zero confirms the chase as won."
                  onChange={(value) => updateChaseField('runsNeeded', value)}
                />
                <NumberField
                  id="balls-left"
                  label="Legal balls left"
                  value={chaseForm.ballsLeft}
                  min={0}
                  max={120}
                  helper="Between 0 and 120."
                  onChange={(value) => updateChaseField('ballsLeft', value)}
                />
                <NumberField
                  id="wickets-in-hand"
                  label="Wickets in hand"
                  value={chaseForm.wicketsInHand}
                  min={0}
                  max={10}
                  helper="Between 0 and 10."
                  onChange={(value) =>
                    updateChaseField('wicketsInHand', value)
                  }
                />
              </div>
              <p className="form-note">
                For an unrevised, 20-over regulation chase.
              </p>
              <button
                className="submit-button"
                type="submit"
                disabled={chaseRequest.loading}
              >
                {chaseRequest.loading ? 'Calculating…' : 'Estimate chase outcome'}
                <span aria-hidden="true">↗</span>
              </button>
            </form>

            <RequestFeedback
              request={chaseRequest}
              result={(submission) => <ChaseResult result={submission} />}
            />
          </article>

          <article className="tool-card">
            <div className="card-kicker">
              <span>02</span>
              <span>FIRST-INNINGS FORECAST</span>
            </div>
            <h2>Where might the total land?</h2>
            <p className="card-description">
              Forecast the final score at a supported point in the innings.
            </p>

            <form className="prediction-form" onSubmit={handleForecastSubmit}>
              <div className="field-grid">
                <NumberField
                  id="current-runs"
                  label="Current runs"
                  value={forecastForm.currentRuns}
                  min={0}
                  onChange={(value) =>
                    updateForecastField('currentRuns', value)
                  }
                />
                <div className="field">
                  <label htmlFor="legal-balls-used">Legal balls used</label>
                  <select
                    id="legal-balls-used"
                    value={forecastForm.legalBallsUsed}
                    onChange={(event) =>
                      updateForecastField('legalBallsUsed', event.target.value)
                    }
                  >
                    <option value="36">36 balls (6 overs)</option>
                    <option value="60">60 balls (10 overs)</option>
                    <option value="90">90 balls (15 overs)</option>
                    <option value="120">120 balls (innings complete)</option>
                  </select>
                </div>
                <NumberField
                  id="wickets-lost"
                  label="Wickets lost"
                  value={forecastForm.wicketsLost}
                  min={0}
                  max={10}
                  helper="Ten wickets confirms the innings."
                  onChange={(value) =>
                    updateForecastField('wicketsLost', value)
                  }
                />
              </div>
              <p className="form-note">
                In-progress forecasts support 6, 10, or 15 overs.
              </p>
              <button
                className="submit-button"
                type="submit"
                disabled={forecastRequest.loading}
              >
                {forecastRequest.loading
                  ? 'Calculating…'
                  : 'Forecast final total'}
                <span aria-hidden="true">↗</span>
              </button>
            </form>

            <RequestFeedback
              request={forecastRequest}
              result={(submission) => <ForecastResult result={submission} />}
            />
          </article>
        </section>
        <PlayerAnalysis />
        <ResearchLab />
      </main>

      <footer className="site-footer">
        <p>
          Historical men’s IPL data from{' '}
          <a href="https://cricsheet.org/" target="_blank" rel="noreferrer">
            Cricsheet
          </a>
          . Probabilities describe the documented dataset, not the future.
        </p>
        <span>CRICINTEL · RESEARCH PROJECT</span>
      </footer>
    </div>
  )
}

export default App
