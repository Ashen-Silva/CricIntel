import coverageReport from '../../models/chase_state_coverage.json'
import modelComparison from '../../models/chase_model_comparison.json'
import './ResearchLab.css'

const calibrationModels = ['baseline', 'logistic'] as const
const evaluationSplits = ['training', 'validation', 'test'] as const

function formatNumber(value: number): string {
  return value.toLocaleString()
}

function formatPercent(value: number): string {
  return `${(value * 100).toFixed(1)}%`
}

function outcomeCount(wins: number, losses: number): string {
  return `${formatNumber(wins)}W / ${formatNumber(losses)}L`
}

function CalibrationPlot() {
  const bins = modelComparison.comparison.calibration.logistic
  const width = 620
  const height = 270
  const left = 48
  const right = 18
  const top = 14
  const bottom = 38
  const plotWidth = width - left - right
  const plotHeight = height - top - bottom
  const x = (value: number) => left + value * plotWidth
  const y = (value: number) => top + (1 - value) * plotHeight
  const points = bins
    .map(
      (bin) =>
        `${x(bin.mean_predicted_probability)},${y(bin.observed_win_rate)}`,
    )
    .join(' ')

  return (
    <svg
      className="research-calibration-plot"
      viewBox={`0 0 ${width} ${height}`}
      role="img"
      aria-label="Logistic model calibration: predicted win probability compared with observed win rate"
    >
      {[0, 0.5, 1].map((tick) => (
        <g key={tick}>
          <line
            x1={left}
            x2={width - right}
            y1={y(tick)}
            y2={y(tick)}
            className="research-grid-line"
          />
          <line
            x1={x(tick)}
            x2={x(tick)}
            y1={top}
            y2={height - bottom}
            className="research-grid-line"
          />
          <text
            x={left - 8}
            y={y(tick) + 4}
            textAnchor="end"
            className="research-chart-label"
          >
            {formatPercent(tick)}
          </text>
          <text
            x={x(tick)}
            y={height - 13}
            textAnchor="middle"
            className="research-chart-label"
          >
            {formatPercent(tick)}
          </text>
        </g>
      ))}
      <line
        x1={x(0)}
        y1={y(0)}
        x2={x(1)}
        y2={y(1)}
        className="research-ideal-line"
      />
      <polyline points={points} className="research-calibration-line" />
      {bins.map((bin) => (
        <circle
          key={bin.probability_bin}
          cx={x(bin.mean_predicted_probability)}
          cy={y(bin.observed_win_rate)}
          r="4.5"
          className="research-calibration-point"
        >
          <title>
            {`${bin.probability_bin}: predicted ${formatPercent(
              bin.mean_predicted_probability,
            )}, observed ${formatPercent(bin.observed_win_rate)}`}
          </title>
        </circle>
      ))}
      <text
        x={width / 2}
        y={height - 1}
        textAnchor="middle"
        className="research-chart-label"
      >
        Mean predicted win probability
      </text>
      <text
        x="12"
        y={height / 2}
        textAnchor="middle"
        transform={`rotate(-90 12 ${height / 2})`}
        className="research-chart-label"
      >
        Observed win rate
      </text>
    </svg>
  )
}

function ResearchLab() {
  const dataset = coverageReport.dataset
  const evaluation = modelComparison.evaluation
  const baseline = modelComparison.comparison.overall.baseline
  const logistic = modelComparison.comparison.overall.logistic
  const exactGroup = coverageReport.state_groups.find(
    (group) => group.name === 'exact',
  )
  const narrowGroup = coverageReport.state_groups.find(
    (group) => group.name === 'narrow',
  )
  const baselineSupport = modelComparison.baseline.training_match_support

  if (!exactGroup || !narrowGroup) {
    throw new Error('Research coverage report is missing a required state group.')
  }

  const summaries = [
    { label: 'Archive records', value: dataset.archive_records },
    { label: 'Eligible chases', value: dataset.eligible_matches },
    { label: 'Excluded records', value: dataset.excluded_records },
    {
      label: 'Test matches',
      value: evaluation.distinct_matches,
      detail: `${formatNumber(evaluation.observation_count)} state observations`,
    },
  ]

  return (
    <section className="research-lab" aria-labelledby="research-lab-title">
      <header className="research-lab-heading">
        <div>
          <p className="eyebrow">Research lab</p>
          <h2 id="research-lab-title">Evidence behind the estimates.</h2>
        </div>
        <p>
          Dataset coverage, held-out model performance, calibration, and the
          historical support behind the 60/36/5 chase state.
        </p>
      </header>

      <div className="research-summary-grid">
        {summaries.map((summary) => (
          <article className="research-summary-card" key={summary.label}>
            <p>{summary.label}</p>
            <strong>{formatNumber(summary.value)}</strong>
            {'detail' in summary && summary.detail && (
              <span>{summary.detail}</span>
            )}
          </article>
        ))}
      </div>

      <section className="research-panel" aria-labelledby="coverage-title">
        <div className="research-panel-heading">
          <div>
            <p className="eyebrow">Dataset coverage</p>
            <h3 id="coverage-title">Chronological match splits</h3>
          </div>
          <p>
            {dataset.date_range[0]} to {dataset.date_range[1]}
          </p>
        </div>
        <div className="research-table-wrap">
          <table className="research-table">
            <thead>
              <tr>
                <th scope="col">Split</th>
                <th scope="col">Matches</th>
                <th scope="col">Date range</th>
              </tr>
            </thead>
            <tbody>
              {evaluationSplits.map((split) => {
                const details = dataset.splits[split]
                return (
                  <tr key={split}>
                    <th scope="row">{split}</th>
                    <td>{formatNumber(details.matches)}</td>
                    <td>
                      {details.date_range[0]} – {details.date_range[1]}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
        <p className="research-version">
          Dataset snapshot: <code>{coverageReport.dataset_version}</code>
        </p>
      </section>

      <section className="research-panel" aria-labelledby="comparison-title">
        <div className="research-panel-heading">
          <div>
            <p className="eyebrow">Chase model evaluation</p>
            <h3 id="comparison-title">Logistic model vs. historical baseline</h3>
          </div>
          <p>
            Test split · {formatNumber(evaluation.wins)} wins ·{' '}
            {formatNumber(evaluation.losses)} losses
          </p>
        </div>
        <p className="research-section-note">
          Lower Brier score and log loss indicate better probabilistic
          predictions. Both methods were scored on the same test observations.
        </p>
        <div className="research-metric-grid">
          {(
            [
              ['brier_score', 'Brier score'],
              ['log_loss', 'Log loss'],
            ] as const
          ).map(([key, label]) => {
            const baselineScore = baseline[key]
            const logisticScore = logistic[key]
            const scale = Math.max(baselineScore, logisticScore)
            return (
              <article className="research-metric-card" key={key}>
                <h4>{label}</h4>
                <div className="research-score-row">
                  <span>Baseline</span>
                  <div className="research-score-track" aria-hidden="true">
                    <span
                      className="research-score-fill baseline"
                      style={{ width: `${(baselineScore / scale) * 100}%` }}
                    />
                  </div>
                  <strong>{baselineScore.toFixed(3)}</strong>
                </div>
                <div className="research-score-row">
                  <span>Logistic</span>
                  <div className="research-score-track" aria-hidden="true">
                    <span
                      className="research-score-fill logistic"
                      style={{ width: `${(logisticScore / scale) * 100}%` }}
                    />
                  </div>
                  <strong>{logisticScore.toFixed(3)}</strong>
                </div>
                <p>
                  {formatNumber(baseline.observations)} observations each
                </p>
              </article>
            )
          })}
        </div>

        <div className="research-calibration-heading">
          <div>
            <h4>Calibration by predicted probability</h4>
            <p>
              Points nearer the diagonal better match predicted probabilities
              to observed win rates.
            </p>
          </div>
        </div>
        <CalibrationPlot />
        <div className="research-table-wrap">
          <table className="research-table">
            <thead>
              <tr>
                <th scope="col">Model</th>
                <th scope="col">Predicted bin</th>
                <th scope="col">Observations</th>
                <th scope="col">Mean predicted</th>
                <th scope="col">Observed wins</th>
              </tr>
            </thead>
            <tbody>
              {calibrationModels.flatMap((model) =>
                modelComparison.comparison.calibration[model].map((bin) => (
                  <tr key={`${model}-${bin.probability_bin}`}>
                    <th scope="row">
                      {model === 'baseline' ? 'Baseline' : 'Logistic'}
                    </th>
                    <td>{bin.probability_bin}</td>
                    <td>{formatNumber(bin.observations)}</td>
                    <td>{formatPercent(bin.mean_predicted_probability)}</td>
                    <td>{formatPercent(bin.observed_win_rate)}</td>
                  </tr>
                )),
              )}
            </tbody>
          </table>
        </div>
      </section>

      <section className="research-panel" aria-labelledby="state-coverage-title">
        <div className="research-panel-heading">
          <div>
            <p className="eyebrow">The 60/36/5 question</p>
            <h3 id="state-coverage-title">How much comparable evidence?</h3>
          </div>
          <p>
            Training baseline: {formatPercent(baselineSupport.win_rate)} from{' '}
            {formatNumber(baselineSupport.wins)} wins and{' '}
            {formatNumber(baselineSupport.losses)} losses across{' '}
            {formatNumber(baselineSupport.matches)} nearby chases.
          </p>
        </div>
        <div className="research-exact-callout">
          <strong>
            Exact 60/36/5: {exactGroup.wins} wins, {exactGroup.losses} loss
          </strong>
          <span>
            Only {exactGroup.distinct_matches} exact match exists; it is in the
            test split, with no exact training or validation support.
          </span>
          <span>
            Nearby narrow-group test support: {narrowGroup.split_support.test.distinct_matches}{' '}
            matches, {narrowGroup.split_support.test.wins} wins, and{' '}
            {narrowGroup.split_support.test.losses} losses.
          </span>
        </div>
        <div className="research-table-wrap">
          <table className="research-table research-state-table">
            <thead>
              <tr>
                <th scope="col">State group</th>
                <th scope="col">Tolerance</th>
                <th scope="col">Observations</th>
                <th scope="col">Distinct matches</th>
                <th scope="col">All outcomes</th>
                <th scope="col">Train · validation · test matches</th>
              </tr>
            </thead>
            <tbody>
              {coverageReport.state_groups.map((group) => (
                <tr key={group.name}>
                  <th scope="row">{group.name}</th>
                  <td>
                    ±{group.tolerance.runs_needed} runs, ±
                    {group.tolerance.balls_left} balls, ±
                    {group.tolerance.wickets_in_hand} wickets
                  </td>
                  <td>{formatNumber(group.observations)}</td>
                  <td>{formatNumber(group.distinct_matches)}</td>
                  <td>{outcomeCount(group.wins, group.losses)}</td>
                  <td>
                    {evaluationSplits
                      .map((split) =>
                        formatNumber(
                          group.split_support[split].distinct_matches,
                        ),
                      )
                      .join(' · ')}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="research-state-outcomes">
          {coverageReport.state_groups.map((group) => (
            <article key={`${group.name}-outcomes`}>
              <h4>{group.name} group outcomes by split</h4>
              <p>
                {evaluationSplits
                  .map((split) => {
                    const support = group.split_support[split]
                    return `${split}: ${outcomeCount(
                      support.wins,
                      support.losses,
                    )}`
                  })
                  .join(' · ')}
              </p>
            </article>
          ))}
        </div>
        <p className="research-caveat">
          A match can contribute multiple state observations. Match counts and
          outcome totals are shown separately so correlated deliveries are not
          mistaken for independent matches.
        </p>
      </section>
    </section>
  )
}

export default ResearchLab