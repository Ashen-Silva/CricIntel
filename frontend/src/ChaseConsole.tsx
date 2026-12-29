import { useEffect, useState } from 'react'
import './ChaseConsole.css'

type Prediction = {
  status: 'estimated' | 'confirmed' | 'unavailable'
  chasing_team_win_probability: number | null
  model_version: string
  dataset_version: string
  support: { training_matches: number; training_observations: number } | null
}

type State = { runs: number; balls: number; wickets: number }
type Result = { key: string; data?: Prediction; error?: string }

const DEFAULT: State = { runs: 60, balls: 36, wickets: 5 }

const PRESETS: (State & { label: string })[] = [
  { label: '60 off 36, 5 wickets', ...DEFAULT },
  { label: '24 off 12, 3 wickets', runs: 24, balls: 12, wickets: 3 },
  { label: '100 off 60, 8 wickets', runs: 100, balls: 60, wickets: 8 },
]

const clamp = (n: number, max: number) => Math.min(max, Math.max(0, Math.round(n || 0)))

type ControlProps = {
  id: string
  label: string
  value: number
  max: number
  sliderMax: number
  onChange: (n: number) => void
}

function Control({ id, label, value, max, sliderMax, onChange }: ControlProps) {
  const set = (n: number) => onChange(clamp(n, max))
  return (
    <div className="cc-control">
      <label htmlFor={id}>{label}</label>
      <div className="cc-stepper">
        <button type="button" onClick={() => set(value - 1)} aria-label={`Decrease ${label}`}>−</button>
        <input id={id} type="number" min={0} max={max} value={value}
          onChange={(e) => set(Number(e.target.value))} />
        <button type="button" onClick={() => set(value + 1)} aria-label={`Increase ${label}`}>+</button>
      </div>
      <input type="range" min={0} max={sliderMax} value={Math.min(value, sliderMax)}
        aria-label={`${label} slider`} onChange={(e) => set(Number(e.target.value))} />
    </div>
  )
}

export default function ChaseConsole() {
  const [state, setState] = useState<State>(DEFAULT)
  const [result, setResult] = useState<Result | null>(null)
  const [attempt, setAttempt] = useState(0)
  const { runs, balls, wickets } = state
  const key = `${runs}-${balls}-${wickets}`

  useEffect(() => {
    const controller = new AbortController()
    const timer = window.setTimeout(async () => {
      try {
        const response = await fetch('/api/v1/chase/predict', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          signal: controller.signal,
          body: JSON.stringify({
            runs_needed: runs,
            balls_left: balls,
            wickets_in_hand: wickets,
            scheduled_overs: 20,
            target_revised: false,
            super_over: false,
          }),
        })
        const body = await response.json()
        if (!response.ok) throw new Error(body.error?.message ?? 'The request failed.')
        setResult({ key, data: body })
      } catch (error) {
        if (controller.signal.aborted) return
        setResult({ key, error: error instanceof Error ? error.message : 'The request failed.' })
      }
    }, 250)
    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [runs, balls, wickets, key, attempt])

  const loading = result?.key !== key
  const data = result?.data
  const probability = data?.chasing_team_win_probability
  const percent = probability == null ? null : probability * 100
  const isResearchState = runs === 60 && balls === 36 && wickets === 5
  const update = (patch: Partial<State>) => setState((s) => ({ ...s, ...patch }))

  return (
    <section className="cc" aria-labelledby="cc-title">
      <h2 id="cc-title">{runs} needed from {balls} balls</h2>
      <p className="cc-rate">
        {balls > 0 ? `Required rate ${((runs * 6) / balls).toFixed(2)} an over` : 'No balls remaining'}
        {`, ${wickets} wickets in hand`}
      </p>

      <div className="cc-balls" aria-hidden="true">
        {Array.from({ length: Math.ceil(balls / 6) }, (_, over) => (
          <span className="cc-over" key={over}>
            {Array.from({ length: Math.min(6, balls - over * 6) }, (_, ball) => <i key={ball} />)}
          </span>
        ))}
      </div>

      <div className="cc-grid">
        <div>
          <Control id="cc-runs" label="Runs needed" value={runs} max={500} sliderMax={250}
            onChange={(n) => update({ runs: n })} />
          <Control id="cc-balls" label="Balls left" value={balls} max={120} sliderMax={120}
            onChange={(n) => update({ balls: n })} />
          <Control id="cc-wickets" label="Wickets in hand" value={wickets} max={10} sliderMax={10}
            onChange={(n) => update({ wickets: n })} />
          <div className="cc-presets">
            {PRESETS.map(({ label, ...preset }) => (
              <button type="button" key={label} onClick={() => setState(preset)}>{label}</button>
            ))}
          </div>
        </div>

        <div className="cc-result" aria-live="polite">
          {loading && <p role="status">Updating estimate…</p>}

          {!loading && result?.error && (
            <div role="alert">
              <p>{result.error}</p>
              <button type="button" onClick={() => { setResult(null); setAttempt((a) => a + 1) }}>
                Try again
              </button>
            </div>
          )}

          {!loading && data && (
            <>
              <p className="cc-status">
                {data.status === 'estimated' && 'Model estimate'}
                {data.status === 'confirmed' && 'Confirmed by cricket rules'}
                {data.status === 'unavailable' && 'Not enough evidence for an estimate'}
              </p>
              {percent != null && (
                <>
                  <p className="cc-percent">{percent.toFixed(1)}%</p>
                  <div className="cc-bar" aria-hidden="true">
                    <span style={{ width: `${percent}%` }} />
                  </div>
                  <p>Chasing side {percent.toFixed(1)}%, defending side {(100 - percent).toFixed(1)}%</p>
                </>
              )}
              {data.support && (
                <p>
                  Model trained on {data.support.training_matches.toLocaleString()} matches.
                  This is not the number of matches that reached this exact state.
                </p>
              )}
              {isResearchState && (
                <p className="cc-note">
                  Exact-state evidence is very limited: no training or validation matches,
                  and one test match, which the chasing side lost.
                </p>
              )}
              <details>
                <summary>Model and dataset</summary>
                <p>{data.model_version}</p>
                <p>{data.dataset_version}</p>
              </details>
            </>
          )}
        </div>
      </div>
    </section>
  )
}