import { Link } from 'react-router-dom'
import { Download, Printer, Info, Upload } from 'lucide-react'
import Card from '../components/common/Card'
import Button from '../components/common/Button'
import PageHeader from '../components/common/PageHeader'
import StatusBadge from '../components/common/StatusBadge'
import { useVybrix } from '../hooks/useVybrix'
import {
  formatFeatureName,
  formatGroupName,
  formatNumber,
  formatPercent,
  formatTimestamp
} from '../utils/formatters'

function Reports() {
  const { baselineState, latestAnalysis, analysisHistory } = useVybrix()

  const handleDownloadJson = () => {
    if (!latestAnalysis) return

    const reportPayload = {
      generated_at: new Date().toISOString(),
      disclaimer:
        'Experimental vibration anomaly-screening report. Deviation scores are not bearing failure probabilities or certified diagnosis.',
      baseline: baselineState.baseline,
      analysis: latestAnalysis.result,
      session_runs_count: analysisHistory.length
    }

    const blob = new Blob([JSON.stringify(reportPayload, null, 2)], {
      type: 'application/json'
    })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    const baseFilename =
      latestAnalysis.result.file_info?.filename?.replace(/\.csv$/i, '') ||
      'vybrix_analysis'
    link.href = url
    link.download = `${baseFilename}_vybrix_report.json`
    link.click()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  return (
    <div className="reports-page">
      <PageHeader
        title="Screening Reports"
        description="Exportable summary of your active baseline and session screening results."
        action={
          latestAnalysis && (
            <div className="header-status-group">
              <Button variant="secondary" onClick={() => window.print()}>
                <Printer size={15} />
                Print Report
              </Button>
              <Button variant="primary" onClick={handleDownloadJson}>
                <Download size={15} />
                Export JSON
              </Button>
            </div>
          )
        }
      />

      <div className="disclaimer-banner">
        <Info size={18} />
        <p>
          <strong>Client-Side Session Export:</strong> The VYBRIX v1 backend
          does not store historical analysis reports in a database. Reports
          exported here summarize the active baseline and current browser
          session results.
        </p>
      </div>

      {!latestAnalysis ? (
        <Card
          title="No Report Data Yet"
          subtitle="Analyze a recording before generating a screening report."
        >
          <div className="empty-state-block">
            <p>
              Run at least one analysis on the Dataset Upload page to compile a
              downloadable JSON or printable screening report.
            </p>
            <Link to="/upload?mode=analyze">
              <Button variant="primary">
                <Upload size={16} />
                Go to Dataset Upload
              </Button>
            </Link>
          </div>
        </Card>
      ) : (
        <div className="reports-stack">
          <Card
            title="1. Reference Baseline Summary"
            subtitle="Active baseline retrieved from backend"
          >
            {baselineState.exists && baselineState.baseline ? (
              <div className="baseline-meta-grid">
                <div className="baseline-meta-item">
                  <span>Baseline ID</span>
                  <strong>{baselineState.baseline.baseline_id}</strong>
                </div>
                <div className="baseline-meta-item">
                  <span>Recordings Used</span>
                  <strong>{baselineState.baseline.recordings_used}</strong>
                </div>
                <div className="baseline-meta-item">
                  <span>Signal Column</span>
                  <strong>{baselineState.baseline.signal_column}</strong>
                </div>
                <div className="baseline-meta-item">
                  <span>Sampling Frequency</span>
                  <strong>
                    {baselineState.baseline.sampling_frequency} Hz
                  </strong>
                </div>
                <div className="baseline-meta-item">
                  <span>Created At</span>
                  <strong>
                    {formatTimestamp(baselineState.baseline.created_at)}
                  </strong>
                </div>
              </div>
            ) : (
              <p className="demo-note">No baseline metadata available.</p>
            )}
          </Card>

          <Card
            title="2. Recording Anomaly Screening Summary"
            subtitle={`Analyzed at ${formatTimestamp(latestAnalysis.analyzedAt)}`}
          >
            <div className="baseline-status-header">
              <div className="baseline-status-title">
                <span>{latestAnalysis.result.file_info?.filename}</span>
              </div>
              <StatusBadge status={latestAnalysis.result.anomaly?.status} />
            </div>

            <div className="baseline-meta-grid">
              <div className="baseline-meta-item">
                <span>Deviation Score</span>
                <strong>
                  {formatNumber(latestAnalysis.result.anomaly?.score, 4)}
                </strong>
              </div>
              <div className="baseline-meta-item">
                <span>Score Type</span>
                <strong>
                  {latestAnalysis.result.anomaly?.score_type ||
                    'maximum_robust_z_score'}
                </strong>
              </div>
              <div className="baseline-meta-item">
                <span>Threshold</span>
                <strong>
                  {latestAnalysis.result.anomaly?.threshold ?? 3.5}
                </strong>
              </div>
              <div className="baseline-meta-item">
                <span>Total Samples</span>
                <strong>
                  {latestAnalysis.result.file_info?.total_samples}
                </strong>
              </div>
              {latestAnalysis.result.anomaly?.time_domain_score != null && (
                <div className="baseline-meta-item">
                  <span>Time-Domain Score</span>
                  <strong>
                    {formatNumber(latestAnalysis.result.anomaly.time_domain_score, 3)}
                  </strong>
                </div>
              )}
              {latestAnalysis.result.anomaly?.frequency_domain_score != null && (
                <div className="baseline-meta-item">
                  <span>FFT Frequency Score</span>
                  <strong>
                    {formatNumber(latestAnalysis.result.anomaly.frequency_domain_score, 3)}
                  </strong>
                </div>
              )}
              <div className="baseline-meta-item">
                <span>Ramanujan RPT Score</span>
                <strong>
                  {latestAnalysis.result.anomaly?.ramanujan_score != null
                    ? formatNumber(latestAnalysis.result.anomaly.ramanujan_score, 3)
                    : 'N/A (Unavailable)'}
                </strong>
              </div>
              {latestAnalysis.result.anomaly?.contributing_groups?.length > 0 && (
                <div className="baseline-meta-item">
                  <span>Contributing Groups</span>
                  <strong>
                    {latestAnalysis.result.anomaly.contributing_groups
                      .map((g) => formatGroupName(g))
                      .join(', ')}
                  </strong>
                </div>
              )}
            </div>

            {latestAnalysis.result.anomaly?.note && (
              <p className="demo-note">{latestAnalysis.result.anomaly.note}</p>
            )}
          </Card>

          <Card
            title="3. Extracted Metrics & Top Contributors"
            subtitle="Values reported verbatim by POST /analyze"
          >
            <div className="preview-table-wrapper">
              <table className="preview-table">
                <thead>
                  <tr>
                    <th>Metric / Feature</th>
                    <th>Observed Value</th>
                    <th>Baseline Median</th>
                    <th>Robust Z-Score</th>
                  </tr>
                </thead>
                <tbody>
                  {(() => {
                    const contributors =
                      latestAnalysis.result.anomaly?.top_contributing_features || []
                    const contributorMap = new Map(
                      contributors.map((item) => [item.feature, item])
                    )
                    const combinedEntries = [
                      ...Object.entries(latestAnalysis.result.signal_metrics || {}),
                      ...Object.entries(latestAnalysis.result.frequency_features || {})
                    ]
                    const seenKeys = new Set(combinedEntries.map(([key]) => key))
                    contributors.forEach((item) => {
                      if (!seenKeys.has(item.feature)) {
                        seenKeys.add(item.feature)
                        combinedEntries.push([item.feature, item.observed_value])
                      }
                    })

                    return combinedEntries.map(([key, val]) => {
                      const contrib = contributorMap.get(key)
                      return (
                        <tr key={key}>
                          <td>{formatFeatureName(key)}</td>
                          <td>{formatNumber(val, 5)}</td>
                          <td>
                            {contrib
                              ? formatNumber(contrib.baseline_median, 5)
                              : '—'}
                          </td>
                          <td>
                            {contrib
                              ? formatNumber(contrib.robust_z_score, 3)
                              : '—'}
                          </td>
                        </tr>
                      )
                    })
                  })()}
                </tbody>
              </table>
            </div>
          </Card>

          {latestAnalysis.result.ramanujan_analysis && (
            <Card
              title="4. Ramanujan Periodicity Summary"
              subtitle="Finite-duration and composite-window RPT metrics from POST /analyze"
            >
              <div className="baseline-meta-grid">
                <div className="baseline-meta-item">
                  <span>Periodicity Status</span>
                  <strong>
                    {String(
                      latestAnalysis.result.ramanujan_analysis.periodicity_status || 'unavailable'
                    ).toUpperCase()}
                  </strong>
                </div>
                <div className="baseline-meta-item">
                  <span>Analysis Source</span>
                  <strong>
                    {latestAnalysis.result.ramanujan_analysis.analysis_source || '—'}
                  </strong>
                </div>
                <div className="baseline-meta-item">
                  <span>Dominant Period</span>
                  <strong>
                    {latestAnalysis.result.ramanujan_analysis.dominant_period_samples != null
                      ? `${latestAnalysis.result.ramanujan_analysis.dominant_period_samples} samples (${formatNumber(latestAnalysis.result.ramanujan_analysis.dominant_period_frequency_hz, 2)} Hz)`
                      : 'None / Inconclusive'}
                  </strong>
                </div>
                <div className="baseline-meta-item">
                  <span>Repeating Energy Ratio</span>
                  <strong>
                    {formatPercent(
                      latestAnalysis.result.ramanujan_analysis.periodic_energy_ratio,
                      2
                    )}
                  </strong>
                </div>
                <div className="baseline-meta-item">
                  <span>Dim-Normalized Entropy</span>
                  <strong>
                    {formatNumber(
                      latestAnalysis.result.ramanujan_analysis.dimension_normalized_entropy,
                      4
                    )}
                  </strong>
                </div>
                <div className="baseline-meta-item">
                  <span>Peak-to-Mean Strength</span>
                  <strong>
                    {formatNumber(
                      latestAnalysis.result.ramanujan_analysis.peak_to_mean_strength,
                      2
                    )}x
                  </strong>
                </div>
              </div>
              {latestAnalysis.result.ramanujan_analysis.evidence_note && (
                <p className="demo-note">
                  {latestAnalysis.result.ramanujan_analysis.evidence_note}
                </p>
              )}
            </Card>
          )}
        </div>
      )}
    </div>
  )
}

export default Reports
