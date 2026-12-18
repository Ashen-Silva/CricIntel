import { useState } from 'react'
import type { Dispatch, FormEvent, SetStateAction } from 'react'
import './App.css'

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

function App() {
  const [chaseForm, setChaseForm] = useState(initialChaseForm)
  const [forecastForm, setForecastForm] = useState(initialForecastForm)
  const [chaseRequest, setChaseRequest] = useState<RequestState<ChaseResponse>>(
    emptyRequestState,
  )
  const [forecastRequest, setForecastRequest] = useState<
    RequestState<ForecastResponse>
  >(emptyRequestState)

  function updateChaseField(field: keyof ChaseForm, value: string) {
    setChaseForm((current) => ({ ...current, [field]: value }))
  }

  function updateForecastField(field: keyof ForecastForm, value: string) {
    setForecastForm((current) => ({ ...current, [field]: value }))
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
