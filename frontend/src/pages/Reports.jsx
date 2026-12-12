import { Link } from 'react-router-dom'
import { Download, Printer, Info, Upload } from 'lucide-react'
import Card from '../components/common/Card'
import Button from '../components/common/Button'
import PageHeader from '../components/common/PageHeader'
import StatusBadge from '../components/common/StatusBadge'
import { useVybrix } from '../hooks/useVybrix'
import {
  formatFeatureName,
  formatNumber,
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
    URL.revokeObjectURL(url)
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
                  {Object.entries(
                    latestAnalysis.result.signal_metrics || {}
                  ).map(([key, val]) => {
                    const contrib =
                      latestAnalysis.result.anomaly?.top_contributing_features?.find(
                        (item) => item.feature === key
                      )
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
                  })}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
    </div>
  )
}

export default Reports
