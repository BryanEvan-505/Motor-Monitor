import { Link } from 'react-router-dom'
import { Activity, Info, Layers, Upload, Waves } from 'lucide-react'
import Card from '../components/common/Card'
import Button from '../components/common/Button'
import PageHeader from '../components/common/PageHeader'
import StatusBadge from '../components/common/StatusBadge'
import VibrationChart from '../components/charts/VibrationChart'
import { useVybrix } from '../hooks/useVybrix'
import { formatNumber, formatPercent } from '../utils/formatters'

function formatSourceLabel(source) {
  const labels = {
    composite_window: 'Composite-Window RPT',
    full_length: 'Full-Length Finite RPT',
    unavailable: 'Unavailable'
  }
  return labels[source] || source || 'Unknown'
}

function Ramanujan() {
  const {
    latestAnalysis,
    analysisHistory,
    selectedAnalysisId,
    setSelectedAnalysisId
  } = useVybrix()

  if (!latestAnalysis) {
    return (
      <div className="ramanujan-page">
        <PageHeader
          title="Ramanujan Analysis"
          description="Integer-periodicity decomposition, Ramanujan subspace energy, and composite-window analysis."
        />

        <Card
          title="No Ramanujan Analysis Available"
          subtitle="Upload and analyze a test vibration CSV recording to inspect backend Ramanujan Periodicity Transform results."
        >
          <div className="empty-state-block">
            <p>
              Once a recording is analyzed via <code>POST /analyze</code>, this
              page displays exact subspace energy distributions, composite-window
              period discovery, entropy metrics, and divisor-of-N coverage
              diagnostics from the backend.
            </p>
            <Link to="/upload?mode=analyze">
              <Button variant="primary">
                <Upload size={16} />
                Upload Recording for Analysis
              </Button>
            </Link>
          </div>
        </Card>
      </div>
    )
  }

  const { result } = latestAnalysis
  const fileInfo = result.file_info || {}
  const rpt = result.ramanujan_analysis

  if (!rpt) {
    return (
      <div className="ramanujan-page">
        <PageHeader
          title="Ramanujan Analysis"
          description={`Periodicity results for ${fileInfo.filename || 'recording'}.`}
        />

        <Card
          title="Ramanujan Output Not Present"
          subtitle="The backend response did not include a ramanujan_analysis block."
        >
          <div className="empty-state-block">
            <p>
              Confirm the v2.0 FastAPI backend (with Ramanujan integration) is
              running and re-run analysis on the Dataset Upload page.
            </p>
            <Link to="/upload?mode=analyze">
              <Button variant="primary">Re-Analyze Recording</Button>
            </Link>
          </div>
        </Card>
      </div>
    )
  }

  const periodicityStatus = String(rpt.periodicity_status || 'unavailable').toLowerCase()
  const periodicities = rpt.periodicities || []
  const coverage = rpt.divisor_coverage || {}
  const fullAnalysis = rpt.full_length_analysis || {}
  const windowAnalysis = rpt.window_analysis || {}
  const bestWindow = windowAnalysis.best_window || null
  const windowsEvaluated = windowAnalysis.windows_evaluated || []

  // Build full-length AC subspace bar chart data sorted by integer period q
  const normDist = rpt.normalized_energy_distribution || {}
  const fullLengthN = coverage.signal_length || fileInfo.total_samples
  const sortedFullDivisors = Object.keys(normDist)
    .map((key) => Number(key))
    .filter((q) => Number.isFinite(q) && q >= 2)
    .sort((a, b) => a - b)

  const fullDistLabels = sortedFullDivisors.map((q) =>
    q === fullLengthN ? `q=${q} (Full N)` : `q=${q}`
  )
  const fullDistValues = sortedFullDivisors.map((q) => (normDist[String(q)] ?? 0) * 100)
  const fullDistColors = sortedFullDivisors.map((q) =>
    q === fullLengthN ? '#D8B76A' : '#9CB080'
  )

  // Active repeating subspace power per degree of freedom (E_q / phi(q))
  const activeBarLabels = periodicities.map((item) =>
    item.frequency_hz
      ? `q=${item.period} (${formatNumber(item.frequency_hz, 1)} Hz)`
      : `q=${item.period}`
  )
  const activeBarValues = periodicities.map((item) => item.per_dof_energy ?? 0)
  const activeBarColors = periodicities.map((item) =>
    item.is_significant ? '#9CB080' : '#618764'
  )
  const activeHoverText = periodicities.map(
    (item) =>
      `Period: q=${item.period} (dim φ=${item.subspace_dimension})<br>` +
      `Fundamental Freq: ${item.frequency_hz ? `${formatNumber(item.frequency_hz, 2)} Hz` : '—'}<br>` +
      `Energy Share: ${formatPercent(item.normalized_energy, 2)}<br>` +
      `Noise Enrichment: ${formatNumber(item.enrichment_ratio, 2)}x<br>` +
      `Bonferroni p: ${typeof item.p_value_bonferroni === 'number' ? item.p_value_bonferroni.toExponential(2) : '—'}`
  )

  const kpiItems = [
    {
      label: 'Dominant Period',
      value:
        rpt.dominant_period_samples != null
          ? `${rpt.dominant_period_samples} samples`
          : 'Inconclusive / None',
      sub:
        rpt.dominant_period_frequency_hz != null
          ? `${formatNumber(rpt.dominant_period_frequency_hz, 2)} Hz fundamental`
          : 'No repeating period verified'
    },
    {
      label: 'Repeating Energy Ratio',
      value: formatPercent(rpt.periodic_energy_ratio, 2),
      sub: `Residual S_N: ${formatPercent(rpt.full_length_residual_ratio, 2)}`
    },
    {
      label: 'Dim-Normalized Entropy',
      value: formatNumber(rpt.dimension_normalized_entropy, 4),
      sub: `Raw: ${formatNumber(rpt.raw_energy_entropy, 3)} · Ref: ${formatNumber(rpt.reference_normalized_entropy, 3)}`
    },
    {
      label: 'Peak-to-Mean Strength',
      value: `${formatNumber(rpt.peak_to_mean_strength, 2)}x`,
      sub: formatSourceLabel(rpt.analysis_source)
    }
  ]

  return (
    <div className="ramanujan-page">
      <PageHeader
        title="Ramanujan Periodicity Analysis"
        description={`Integer-periodicity and subspace decomposition for ${fileInfo.filename || 'recording'}.`}
        action={
          <div className="header-status-group">
            <StatusBadge status={periodicityStatus} />
            <Link to="/anomalies">
              <Button variant="secondary">Anomaly Screening</Button>
            </Link>
          </div>
        }
      />

      {analysisHistory.length > 1 && (
        <div className="session-selector-bar">
          <label htmlFor="ramanujan-run-select">Selected Session Run:</label>
          <select
            id="ramanujan-run-select"
            value={selectedAnalysisId || latestAnalysis.id}
            onChange={(event) => setSelectedAnalysisId(event.target.value)}
          >
            {analysisHistory.map((entry) => (
              <option key={entry.id} value={entry.id}>
                {entry.result.file_info?.filename} —{' '}
                {entry.result.ramanujan_analysis?.periodicity_status?.toUpperCase() || 'N/A'} (
                {entry.result.file_info?.total_samples} samples)
              </option>
            ))}
          </select>
        </div>
      )}

      <div className="disclaimer-banner">
        <Info size={18} />
        <p>
          <strong>Periodicity Interpretation Note:</strong> Ramanujan subspaces{' '}
          <code>S_q</code> aggregate coprime harmonics sharing integer period{' '}
          <code>q</code>; reported frequency <code>fs / q</code> reflects the
          subspace fundamental rather than guaranteed single-tone or certified
          physical bearing fault diagnosis.
        </p>
      </div>

      <Card
        title="Periodicity Verdict & Active Engine View"
        subtitle={`Evaluated via ${formatSourceLabel(rpt.analysis_source)} at ${fileInfo.sampling_frequency ?? '—'} Hz`}
      >
        <div className="baseline-status-header">
          <div className="baseline-status-title">
            <Waves size={18} />
            <span>
              {periodicityStatus === 'detected'
                ? `Verified Repeating Period: q = ${rpt.dominant_period_samples} (${formatNumber(rpt.dominant_period_frequency_hz, 2)} Hz)`
                : periodicityStatus === 'inconclusive'
                  ? 'Inconclusive Repeating Periodicity (Broadband Noise or Non-Divisor Energy)'
                  : 'Periodicity Analysis Unavailable'}
            </span>
          </div>
          <StatusBadge status={periodicityStatus} />
        </div>

        {rpt.evidence_note && (
          <div className="backend-note-box">
            <strong>Engine Evidence:</strong> {rpt.evidence_note}
          </div>
        )}
      </Card>

      <div className="signal-metrics-grid">
        {kpiItems.map((item) => (
          <Card key={item.label}>
            <div className="metric-card">
              <div className="metric-top">
                <span>{item.label}</span>
                <Activity size={17} />
              </div>
              <h3 className="metric-value-sm">{item.value}</h3>
              <p>{item.sub}</p>
            </div>
          </Card>
        ))}
      </div>

      <div className="overview-grid">
        <Card
          title="Active Repeating Subspaces (E_q / φ(q))"
          subtitle={`Per-degree-of-freedom power in ${formatSourceLabel(rpt.analysis_source)} (excluding full-length residual)`}
        >
          {periodicities.length > 0 ? (
            <VibrationChart
              data={[
                {
                  x: activeBarLabels,
                  y: activeBarValues,
                  type: 'bar',
                  marker: { color: activeBarColors },
                  text: activeHoverText,
                  hovertemplate: '%{text}<br>E_q/φ(q): %{y:.4f}<extra></extra>',
                  name: 'Per-DOF Power'
                }
              ]}
              layout={{
                showlegend: false,
                xaxis: { title: 'Repeating Divisor Subspace (q)' },
                yaxis: { title: 'Energy per Degree of Freedom (E_q / φ(q))' }
              }}
              height={330}
            />
          ) : (
            <p className="demo-note">
              No repeating divisor subspaces are available for this signal length.
            </p>
          )}
        </Card>

        <Card
          title="Full-Length Divisor Energy Distribution"
          subtitle={`Exact finite-duration RPT across N=${fullLengthN ?? '—'} (amber bar = full-length residual S_N)`}
        >
          {sortedFullDivisors.length > 0 ? (
            <VibrationChart
              data={[
                {
                  x: fullDistLabels,
                  y: fullDistValues,
                  type: 'bar',
                  marker: { color: fullDistColors },
                  hovertemplate: '%{x}<br>Share of AC Energy: %{y:.2f}%<extra></extra>',
                  name: 'AC Energy Share (%)'
                }
              ]}
              layout={{
                showlegend: false,
                xaxis: { title: 'Exact Divisors of N (q | N)' },
                yaxis: { title: 'Share of AC Energy (%)' }
              }}
              height={330}
            />
          ) : (
            <p className="demo-note">Zero AC subspace energy in full-length decomposition.</p>
          )}
        </Card>
      </div>

      <Card
        title="Top Repeating Ramanujan Subspaces"
        subtitle="Ranked by per-degree-of-freedom energy and tested against Gaussian white-noise F-distribution"
      >
        {periodicities.length > 0 ? (
          <div className="preview-table-wrapper">
            <table className="preview-table">
              <thead>
                <tr>
                  <th>Period (q)</th>
                  <th>Dim φ(q)</th>
                  <th>Fundamental Freq</th>
                  <th>Energy Share</th>
                  <th>E_q / φ(q)</th>
                  <th>Enrichment</th>
                  <th>Bonferroni p</th>
                  <th>Significance</th>
                </tr>
              </thead>
              <tbody>
                {periodicities.map((item) => (
                  <tr key={item.period}>
                    <td>{item.period} samples</td>
                    <td>{item.subspace_dimension}</td>
                    <td>
                      {item.frequency_hz != null
                        ? `${formatNumber(item.frequency_hz, 2)} Hz`
                        : '—'}
                    </td>
                    <td>{formatPercent(item.normalized_energy, 2)}</td>
                    <td>{formatNumber(item.per_dof_energy, 4)}</td>
                    <td>{formatNumber(item.enrichment_ratio, 2)}x</td>
                    <td>
                      {typeof item.p_value_bonferroni === 'number'
                        ? item.p_value_bonferroni < 1e-4
                          ? item.p_value_bonferroni.toExponential(2)
                          : formatNumber(item.p_value_bonferroni, 4)
                        : '—'}
                    </td>
                    <td>
                      <StatusBadge
                        status={item.is_significant ? 'detected' : 'inconclusive'}
                        label={item.is_significant ? 'Significant' : 'Below Floor'}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="demo-note">No repeating periodicities available.</p>
        )}
      </Card>

      <div className="overview-grid">
        <Card
          title="Composite-Window RPT Diagnostics"
          subtitle={`Mode: ${windowAnalysis.selection_mode || 'blind_discovery'} · Evaluated lengths: ${(windowAnalysis.evaluated_window_lengths || []).join(', ') || 'None'}`}
        >
          {bestWindow ? (
            <>
              <div className="baseline-meta-grid">
                <div className="baseline-meta-item">
                  <span>Best Window Length (W)</span>
                  <strong>{bestWindow.window_length} samples</strong>
                </div>
                <div className="baseline-meta-item">
                  <span>Hop Length (H)</span>
                  <strong>{bestWindow.hop_length} samples</strong>
                </div>
                <div className="baseline-meta-item">
                  <span>Windows / Effective Indep.</span>
                  <strong>
                    {bestWindow.window_count} ({formatNumber(bestWindow.effective_independent_windows, 2)} eff.)
                  </strong>
                </div>
                <div className="baseline-meta-item">
                  <span>Sample Coverage</span>
                  <strong>
                    {bestWindow.analyzed_samples}/{bestWindow.total_samples} (excl. {bestWindow.excluded_samples})
                  </strong>
                </div>
              </div>

              {windowsEvaluated.length > 0 && (
                <div className="preview-table-wrapper">
                  <table className="preview-table">
                    <thead>
                      <tr>
                        <th>Window (W)</th>
                        <th>Windows (K)</th>
                        <th>Status</th>
                        <th>Dom q</th>
                        <th>Rep. Energy</th>
                        <th>Strength</th>
                      </tr>
                    </thead>
                    <tbody>
                      {windowsEvaluated.map((win) => (
                        <tr key={win.window_length}>
                          <td>{win.window_length}</td>
                          <td>{win.window_count}</td>
                          <td>
                            <StatusBadge status={win.periodicity_status} />
                          </td>
                          <td>{win.dominant_period_samples ?? '—'}</td>
                          <td>{formatPercent(win.periodic_energy_ratio, 1)}</td>
                          <td>{formatNumber(win.peak_to_mean_strength, 2)}x</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {windowAnalysis.coverage_note && (
                <p className="demo-note">{windowAnalysis.coverage_note}</p>
              )}
            </>
          ) : (
            <p className="demo-note">
              {windowAnalysis.coverage_note || 'Composite-window analysis was not available for this signal length.'}
            </p>
          )}
        </Card>

        <Card
          title="Divisor-of-N Coverage & Full-Length Baseline"
          subtitle="Mathematical constraint audit on the raw recording length"
        >
          <div className="baseline-meta-grid">
            <div className="baseline-meta-item">
              <span>Full-Length Status</span>
              <strong>{String(fullAnalysis.periodicity_status || '—').toUpperCase()}</strong>
            </div>
            <div className="baseline-meta-item">
              <span>Length Classification</span>
              <strong>
                {coverage.is_prime_length
                  ? 'Prime Length'
                  : coverage.is_prime_power_length
                    ? 'Prime-Power Length'
                    : 'Composite Length'}
              </strong>
            </div>
            <div className="baseline-meta-item">
              <span>AC / Repeating Energy</span>
              <strong>
                {formatNumber(rpt.ac_energy, 2)} / {formatNumber(rpt.repeating_energy, 2)}
              </strong>
            </div>
            <div className="baseline-meta-item">
              <span>Full-Length Residual (S_N)</span>
              <strong>{formatNumber(rpt.full_length_residual_energy, 2)}</strong>
            </div>
          </div>

          {Array.isArray(coverage.divisors) && coverage.divisors.length > 0 && (
            <div className="divisor-pill-list">
              {coverage.divisors.map((q) => {
                const isResidual = q === fullLengthN
                const isDominant = q === rpt.dominant_period_samples
                const pillClass = isResidual
                  ? 'divisor-pill residual'
                  : isDominant
                    ? 'divisor-pill highlight'
                    : 'divisor-pill'
                return (
                  <span key={q} className={pillClass}>
                    q={q}
                  </span>
                )
              })}
            </div>
          )}

          {coverage.limitation_note && (
            <div className="backend-note-box">
              <Layers size={14} style={{ marginRight: 6, verticalAlign: 'text-bottom' }} />
              <strong>Divisor Limitation:</strong> {coverage.limitation_note}
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}

export default Ramanujan
