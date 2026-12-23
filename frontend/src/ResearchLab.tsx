import comparison from '../../models/chase_model_comparison.json'
import coverage from '../../models/chase_state_coverage.json'
import './ResearchLab.css'

const calibration = comparison.comparison.calibration
const stageMetrics = comparison.comparison.stages
const exactCoverage = coverage.state_groups.find((group) => group.name === 'exact')
const narrowCoverage = coverage.state_groups.find((group) => group.name === 'narrow')
const broadCoverage = coverage.state_groups.find((group) => group.name === 'broad')

function percentage(value: number) {
  return `${(value * 100).toFixed(1)}%`
}

function dateRange(range: string[] | null) {
  return range ? `${range[0]} to ${range[1]}` : 'Not available'
}

function CalibrationChart() {
  const width = 560
  const height = 330
  const left = 58
  const right = 18
  const top = 18
  const bottom = 48
  const plotWidth = width - left - right
  const plotHeight = height - top - bottom
  const x = (value: number) => left + value * plotWidth
  const y = (value: number) => top + (1 - value) * plotHeight
  const logisticPoints = calibration.logistic
    .map(
      (bin) =>
        `${x(bin.mean_predicted_probability)},${y(bin.observed_win_rate)}`,
    )
    .join(' ')

  return (
    <figure className="research-calibration">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label="Test-set calibration: predicted win probability compared with observed win rate"
      >
        <title>Predicted probability versus observed win rate</title>
        {[0, 0.25, 0.5, 0.75, 1].map((value) => (
          <g key={value}>
            <line
              x1={left}
              x2={width - right}
              y1={y(value)}
              y2={y(value)}
              className="research-grid"
            />
            <line
              x1={x(value)}
              x2={x(value)}
              y1={top}
              y2={height - bottom}
              className="research-grid"
            />
            <text x={left - 10} y={y(value) + 4} className="research-axis">
              {Math.round(value * 100)}%
            </text>
            <text
              x={x(value)}
              y={height - bottom + 19}
              textAnchor="middle"
              className="research-axis"
            >
              {Math.round(value * 100)}%
            </text>
          </g>
        ))}
        <line
          x1={x(0)}
          y1={y(0)}
          x2={x(1)}
          y2={y(1)}
          className="research-perfect-line"
        />
        <polyline points={logisticPoints} className="research-calibration-line" />
        {calibration.logistic.map((bin) => (
          <circle
            key={bin.probability_bin}
            cx={x(bin.mean_predicted_probability)}
            cy={y(bin.observed_win_rate)}
            r="4"
            className="research-calibration-point"
          >
            <title>
              {`${bin.probability_bin}: predicted ${percentage(
                bin.mean_predicted_probability,
              )}, observed ${percentage(bin.observed_win_rate)} (${bin.observations.toLocaleString()} observations)`}
            </title>
          </circle>
        ))}
        {calibration.baseline.map((bin) => (
          <circle
            key={bin.probability_bin}
            cx={x(bin.mean_predicted_probability)}
            cy={y(bin.observed_win_rate)}
            r="6"
            className="research-baseline-point"
          >
            <title>
              {`Baseline ${bin.probability_bin}: predicted ${percentage(
                bin.mean_predicted_probability,
              )}, observed ${percentage(bin.observed_win_rate)}`}
            </title>
          </circle>
        ))}
        <text
          x={left + plotWidth / 2}
          y={height - 7}
          textAnchor="middle"
          className="research-axis-label"
        >
          Mean predicted win probability
        </text>
        <text
          transform={`translate(14 ${top + plotHeight / 2}) rotate(-90)`}
          textAnchor="middle"
          className="research-axis-label"
        >
          Observed win rate
        </text>
      </svg>
      <figcaption className="research-chart-legend">
        <span><i className="legend-perfect" />Perfect calibration</span>
        <span><i className="legend-logistic" />Logistic model</span>
        <span><i className="legend-baseline" />Historical baseline</span>
      </figcaption>
    </figure>
  )
}

function ResearchLab() {
  return (
    <section className="research-lab" aria-labelledby="research-lab-title">
      <header className="research-lab-heading">
        <div>
          <p className="eyebrow">Research lab</p>
          <h2 id="research-lab-title">Evidence behind the estimates.</h2>
        </div>
        <p>
          Results use saved evaluation reports for this Cricsheet snapshot.
          They are reproducible from the project data and model scripts.
        </p>
      </header>

      <div className="research-panel">
        <div className="research-section-heading">
          <div>
            <p className="eyebrow">Dataset coverage</p>
            <h3>One cohort, three chronological splits.</h3>
          </div>
          <code>{coverage.dataset_version}</code>
        </div>
        <div className="research-stat-grid">
          <div className="research-stat">
            <span>Archive records</span>
            <strong>{coverage.dataset.archive_records.toLocaleString()}</strong>
          </div>
          <div className="research-stat">
            <span>Eligible chases</span>
            <strong>{coverage.dataset.eligible_matches.toLocaleString()}</strong>
          </div>
          <div className="research-stat">
            <span>Excluded records</span>
            <strong>{coverage.dataset.excluded_records.toLocaleString()}</strong>
          </div>
          <div className="research-stat">
            <span>Test evaluation</span>
            <strong>{comparison.evaluation.distinct_matches.toLocaleString()} matches</strong>
          </div>
        </div>
        <div className="research-table-wrap">
          <table className="research-table">
            <caption>Whole-match chronological dataset splits</caption>
            <thead>
              <tr>
                <th scope="col">Split</th>
                <th scope="col">Dates</th>
                <th scope="col">Matches</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(coverage.dataset.splits).map(([name, split]) => (
                <tr key={name}>
                  <th scope="row">{name}</th>
                  <td>{dateRange(split.date_range)}</td>
                  <td>{split.matches.toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="research-panel">
        <div className="research-section-heading">
          <div>
            <p className="eyebrow">Chase model evaluation</p>
            <h3>Logistic regression versus nearby-state baseline.</h3>
          </div>
          <div className="research-model-meta">
            <code>{comparison.model_version}</code>
            <span className="research-note">
              {comparison.evaluation.observation_count.toLocaleString()} test
              observations · {comparison.evaluation.wins} wins ·{' '}
              {comparison.evaluation.losses} losses
            </span>
          </div>
        </div>
        <p className="research-explainer">
          Lower Brier score and log loss indicate better probability predictions.
          The logistic model improves both aggregate test metrics; calibration
          still shows probabilities below observed win rates in most bins.
        </p>
        <div className="research-table-wrap">
          <table className="research-table">
            <caption>Held-out test metrics</caption>
            <thead>
              <tr>
                <th scope="col">Model</th>
                <th scope="col">Brier score</th>
                <th scope="col">Log loss</th>
                <th scope="col">Observations</th>
              </tr>
            </thead>
            <tbody>
              {(['baseline', 'logistic'] as const).map((modelName) => {
                const metrics = comparison.comparison.overall[modelName]
                return (
                  <tr key={modelName}>
                    <th scope="row">
                      {modelName === 'baseline'
                        ? `Nearby baseline (${percentage(comparison.baseline.win_probability)})`
                        : 'Logistic regression'}
                    </th>
                    <td>{metrics.brier_score.toFixed(4)}</td>
                    <td>{metrics.log_loss.toFixed(4)}</td>
                    <td>{metrics.observations.toLocaleString()}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
        <div className="research-stage-grid">
          {Object.entries(stageMetrics).map(([stage, metrics]) => (
            <div className="research-stage" key={stage}>
              <h4>{stage}</h4>
              <span>
                Brier {metrics.baseline.brier_score.toFixed(3)} →{' '}
                {metrics.logistic.brier_score.toFixed(3)}
              </span>
              <span>
                Log loss {metrics.baseline.log_loss.toFixed(3)} →{' '}
                {metrics.logistic.log_loss.toFixed(3)}
              </span>
            </div>
          ))}
        </div>
      </div>

      <div className="research-panel research-calibration-panel">
        <div className="research-section-heading">
          <div>
            <p className="eyebrow">Calibration</p>
            <h3>Predictions are under-confident on the test period.</h3>
          </div>
        </div>
        <p className="research-explainer">
          Points above the diagonal mean the observed win rate exceeded the
          predicted probability. Each bin shows repeated states from matches;
          observations within a match are not independent.
        </p>
        <CalibrationChart />
        <div className="research-table-wrap">
          <table className="research-table research-calibration-table">
            <caption>Logistic model calibration by predicted-probability bin</caption>
            <thead>
              <tr>
                <th scope="col">Predicted bin</th>
                <th scope="col">Mean predicted</th>
                <th scope="col">Observed wins</th>
                <th scope="col">Observations</th>
              </tr>
            </thead>
            <tbody>
              {calibration.logistic.map((bin) => (
                <tr key={bin.probability_bin}>
                  <th scope="row">{bin.probability_bin}</th>
                  <td>{percentage(bin.mean_predicted_probability)}</td>
                  <td>{percentage(bin.observed_win_rate)}</td>
                  <td>{bin.observations.toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="research-panel research-question-panel">
        <div className="research-section-heading">
          <div>
            <p className="eyebrow">The 60/36/5 question</p>
            <h3>Direct support is extremely limited.</h3>
          </div>
          <strong className="exact-support">
            {exactCoverage?.distinct_matches ?? 0} exact match
          </strong>
        </div>
        <p className="research-explainer">
          The sole exact-state match was in the test split and ended in a loss.
          There are no exact-state training or validation matches, so this is
          not enough evidence for an empirical exact-state win rate.
        </p>
        <div className="research-table-wrap">
          <table className="research-table">
            <caption>Comparable chase-state support; matches counted once</caption>
            <thead>
              <tr>
                <th scope="col">Group</th>
                <th scope="col">State tolerance</th>
                <th scope="col">All matches</th>
                <th scope="col">Training matches</th>
                <th scope="col">Training wins-losses</th>
              </tr>
            </thead>
            <tbody>
              {[
                ['Exact', exactCoverage],
                ['Narrow', narrowCoverage],
                ['Broad', broadCoverage],
              ].map(([label, group]) => {
                if (!group || typeof group === 'string') return null
                const support = group.split_support.training
                return (
                  <tr key={label as string}>
                    <th scope="row">{label as string}</th>
                    <td>
                      {group.name === 'exact' ? (
                        '60 needed, 36 balls, 5 wickets'
                      ) : (
                        <>
                          ±{group.tolerance.runs_needed} runs, ±
                          {group.tolerance.balls_left} balls, ±
                          {group.tolerance.wickets_in_hand}{' '}
                          {group.tolerance.wickets_in_hand === 1
                            ? 'wicket'
                            : 'wickets'}
                        </>
                      )}
                    </td>
                    <td>{group.distinct_matches.toLocaleString()}</td>
                    <td>{support.distinct_matches.toLocaleString()}</td>
                    <td>
                      {support.wins}-{support.losses}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
        <p className="research-baseline-note">
          Selected baseline: {comparison.baseline.selected_group} window,
          {' '}{comparison.baseline.training_match_support.matches} training
          matches, {comparison.baseline.training_match_support.wins} wins, and{' '}
          {comparison.baseline.training_match_support.losses} losses (
          {percentage(comparison.baseline.win_probability)}).
        </p>
      </div>
      <p className="research-footnote">
        Archive dates: {dateRange(coverage.dataset.date_range)}. Research snapshot:{' '}
        <code>{coverage.dataset_version}</code>.
      </p>
    </section>
  )
}

export default ResearchLab
