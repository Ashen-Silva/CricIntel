import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import './PlayerAnalysis.css'

type AnalysisOptions = {
  players: string[]
  teams: string[]
  seasons: string[]
  venues: string[]
}

type PlayerAnalysisResult = {
  entity_type: 'player'
  entity: string
  matches: number
  batting_innings: number
  runs: number
  balls_faced: number
  strike_rate: number | null
  fours: number
  sixes: number
  dismissals: number
  batting_average: number | null
  bowling_innings: number
  runs_conceded: number
  legal_balls_bowled: number
  wickets: number
  economy: number | null
  bowling_average: number | null
}

type TeamAnalysisResult = {
  entity_type: 'team'
  entity: string
  matches: number
  wins: number
  losses: number
  unresolved_results: number
  team_innings: number
  runs_scored: number
  batting_balls: number
  run_rate: number | null
  runs_conceded: number
  bowling_balls: number
  economy: number | null
  wickets_lost: number
  wickets_taken: number
}

type AnalysisResult = PlayerAnalysisResult | TeamAnalysisResult

type ApiErrorEnvelope = {
  error?: {
    message?: string
  }
}

async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(path, { signal })
  let body: unknown
  try {
    body = await response.json()
  } catch {
    throw new Error('The analysis API returned an unreadable response.')
  }

  if (!response.ok) {
    const message =
      typeof body === 'object' &&
      body !== null &&
      'error' in body &&
      typeof (body as ApiErrorEnvelope).error?.message === 'string'
        ? (body as ApiErrorEnvelope).error?.message
        : `The analysis request failed (HTTP ${response.status}).`
    throw new Error(message)
  }
  return body as T
}

function metric(value: number | null, suffix = ''): string {
  return value === null ? 'Not available' : `${value.toFixed(2)}${suffix}`
}

function PlayerMetrics({ result }: { result: PlayerAnalysisResult }) {
  return (
    <>
      <div className="analysis-results-heading">
        <div>
          <p className="analysis-kicker">PLAYER SUMMARY</p>
          <h3>{result.entity}</h3>
        </div>
        <p>{result.matches} matches in the selected sample</p>
      </div>
      <div className="analysis-metric-groups">
        <section className="analysis-metric-group" aria-labelledby="batting-title">
          <h4 id="batting-title">Batting</h4>
          <dl>
            <div><dt>Runs</dt><dd>{result.runs}</dd></div>
            <div><dt>Strike rate</dt><dd>{metric(result.strike_rate)}</dd></div>
            <div><dt>Average</dt><dd>{metric(result.batting_average)}</dd></div>
            <div><dt>Balls faced</dt><dd>{result.balls_faced}</dd></div>
            <div><dt>Fours / sixes</dt><dd>{result.fours} / {result.sixes}</dd></div>
            <div><dt>Dismissals</dt><dd>{result.dismissals}</dd></div>
            <div><dt>Innings</dt><dd>{result.batting_innings}</dd></div>
          </dl>
        </section>
        <section className="analysis-metric-group" aria-labelledby="bowling-title">
          <h4 id="bowling-title">Bowling</h4>
          <dl>
            <div><dt>Wickets</dt><dd>{result.wickets}</dd></div>
            <div><dt>Economy</dt><dd>{metric(result.economy)}</dd></div>
            <div><dt>Average</dt><dd>{metric(result.bowling_average)}</dd></div>
            <div><dt>Runs conceded</dt><dd>{result.runs_conceded}</dd></div>
            <div><dt>Legal balls</dt><dd>{result.legal_balls_bowled}</dd></div>
            <div><dt>Innings</dt><dd>{result.bowling_innings}</dd></div>
          </dl>
        </section>
      </div>
      <p className="analysis-footnote">
        Bowling wickets exclude run outs and other dismissals not credited to the bowler.
        Averages are unavailable when their denominator is zero.
      </p>
    </>
  )
}

function TeamMetrics({ result }: { result: TeamAnalysisResult }) {
  return (
    <>
      <div className="analysis-results-heading">
        <div>
          <p className="analysis-kicker">TEAM SUMMARY</p>
          <h3>{result.entity}</h3>
        </div>
        <p>{result.matches} matches in the selected sample</p>
      </div>
      <div className="analysis-metric-groups">
        <section className="analysis-metric-group" aria-labelledby="team-results-title">
          <h4 id="team-results-title">Results</h4>
          <dl>
            <div><dt>Wins</dt><dd>{result.wins}</dd></div>
            <div><dt>Losses</dt><dd>{result.losses}</dd></div>
            <div><dt>Unresolved results</dt><dd>{result.unresolved_results}</dd></div>
            <div><dt>Innings</dt><dd>{result.team_innings}</dd></div>
          </dl>
        </section>
        <section className="analysis-metric-group" aria-labelledby="team-scoring-title">
          <h4 id="team-scoring-title">Scoring</h4>
          <dl>
            <div><dt>Runs scored</dt><dd>{result.runs_scored}</dd></div>
            <div><dt>Run rate</dt><dd>{metric(result.run_rate)}</dd></div>
            <div><dt>Wickets lost</dt><dd>{result.wickets_lost}</dd></div>
            <div><dt>Runs conceded</dt><dd>{result.runs_conceded}</dd></div>
            <div><dt>Economy</dt><dd>{metric(result.economy)}</dd></div>
            <div><dt>Wickets taken</dt><dd>{result.wickets_taken}</dd></div>
          </dl>
        </section>
      </div>
      <p className="analysis-footnote">
        Phase filters affect delivery totals; match results reflect all matches matching
        the season, venue, and opponent filters.
      </p>
    </>
  )
}

function PlayerAnalysis() {
  const [options, setOptions] = useState<AnalysisOptions | null>(null)
  const [optionsError, setOptionsError] = useState<string | null>(null)
  const [entityType, setEntityType] = useState<'player' | 'team'>('player')
  const [entity, setEntity] = useState('')
  const [season, setSeason] = useState('')
  const [venue, setVenue] = useState('')
  const [opponent, setOpponent] = useState('')
  const [phase, setPhase] = useState('')
  const [result, setResult] = useState<AnalysisResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    getJson<AnalysisOptions>('/api/v1/analysis/options', controller.signal)
      .then(setOptions)
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name !== 'AbortError') {
          setOptionsError(reason.message)
        }
      })
    return () => controller.abort()
  }, [])

  const entities = options
    ? entityType === 'player'
      ? options.players
      : options.teams
    : []
  const selectedEntity = entities.includes(entity) ? entity : entities[0] ?? ''

  async function submitAnalysis(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setLoading(true)
    setError(null)
    setResult(null)
    const params = new URLSearchParams({
      entity_type: entityType,
      entity: selectedEntity,
    })
    if (season) params.set('season', season)
    if (venue) params.set('venue', venue)
    if (opponent) params.set('opponent', opponent)
    if (phase) params.set('phase', phase)
    try {
      setResult(await getJson<AnalysisResult>(`/api/v1/analysis?${params}`))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to load analysis.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="player-analysis" aria-labelledby="player-analysis-title">
      <div className="analysis-intro">
        <div>
          <p className="analysis-kicker">PLAYER &amp; TEAM ANALYSIS</p>
          <h2 id="player-analysis-title">Explore the numbers behind the game</h2>
        </div>
        <p>Historical regulation-innings statistics from the Cricsheet IPL archive.</p>
      </div>

      <div className="analysis-card">
        {optionsError ? (
          <p className="analysis-error" role="alert">{optionsError}</p>
        ) : (
          <form className="analysis-form" onSubmit={submitAnalysis}>
            <div className="analysis-filter">
              <label htmlFor="analysis-type">Analyze</label>
              <select
                id="analysis-type"
                value={entityType}
                onChange={(event) => {
                  const nextType = event.target.value === 'team' ? 'team' : 'player'
                  setEntityType(nextType)
                  setOpponent('')
                  setEntity(
                    nextType === 'player'
                      ? options?.players[0] ?? ''
                      : options?.teams[0] ?? '',
                  )
                  setResult(null)
                }}
              >
                <option value="player">Player</option>
                <option value="team">Team</option>
              </select>
            </div>
            <div className="analysis-filter">
              <label htmlFor="analysis-entity">{entityType === 'player' ? 'Player' : 'Team'}</label>
              <select
                id="analysis-entity"
                required
                value={selectedEntity}
                onChange={(event) => {
                  setEntity(event.target.value)
                  if (entityType === 'team' && opponent === event.target.value) {
                    setOpponent('')
                  }
                }}
                disabled={!options || entities.length === 0}
              >
                {entities.map((name) => <option key={name} value={name}>{name}</option>)}
              </select>
            </div>
            <div className="analysis-filter">
              <label htmlFor="analysis-season">Season</label>
              <select id="analysis-season" value={season} onChange={(event) => setSeason(event.target.value)}>
                <option value="">All seasons</option>
                {options?.seasons.map((value) => <option key={value} value={value}>{value}</option>)}
              </select>
            </div>
            <div className="analysis-filter">
              <label htmlFor="analysis-venue">Venue</label>
              <select id="analysis-venue" value={venue} onChange={(event) => setVenue(event.target.value)}>
                <option value="">All venues</option>
                {options?.venues.map((value) => <option key={value} value={value}>{value}</option>)}
              </select>
            </div>
            <div className="analysis-filter">
              <label htmlFor="analysis-opponent">Opponent</label>
              <select id="analysis-opponent" value={opponent} onChange={(event) => setOpponent(event.target.value)}>
                <option value="">All opponents</option>
                {options?.teams
                  .filter((team) => entityType === 'player' || team !== entity)
                  .map((team) => <option key={team} value={team}>{team}</option>)}
              </select>
            </div>
            <div className="analysis-filter">
              <label htmlFor="analysis-phase">Phase</label>
              <select id="analysis-phase" value={phase} onChange={(event) => setPhase(event.target.value)}>
                <option value="">All phases</option>
                <option value="powerplay">Powerplay (overs 1–6)</option>
                <option value="middle">Middle (overs 7–15)</option>
                <option value="death">Death (overs 16–20)</option>
              </select>
            </div>
            <button className="submit-button analysis-submit" type="submit" disabled={loading || !selectedEntity}>
              {loading ? 'Loading statistics…' : 'Show analysis'}
              <span aria-hidden="true">↗</span>
            </button>
          </form>
        )}

        {error && <p className="analysis-error" role="alert">{error}</p>}
        {result && (
          <div className="analysis-results" aria-live="polite">
            {result.entity_type === 'player'
              ? <PlayerMetrics result={result} />
              : <TeamMetrics result={result} />}
          </div>
        )}
      </div>
    </section>
  )
}

export default PlayerAnalysis
