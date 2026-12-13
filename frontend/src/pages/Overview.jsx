import { Link } from 'react-router-dom'
import {
  Activity,
  AlertTriangle,
  Database,
  FileSearch,
  Upload,
  Info
} from 'lucide-react'
import Card from '../components/common/Card'
import Button from '../components/common/Button'
import StatusBadge from '../components/common/StatusBadge'
import BaselineStatusCard from '../components/common/BaselineStatusCard'
import { useVybrix } from '../hooks/useVybrix'
import { formatNumber } from '../utils/formatters'

function Overview() {
  const {
    healthState,
    baselineState,
    latestAnalysis,
    analysisHistory,
    refreshBaseline
  } = useVybrix()

  const latestResult = latestAnalysis?.result
  const latestAnomaly = latestResult?.anomaly

  const backendStatusLabel =
    healthState.status === 'online'
      ? 'Online'
      : healthState.status === 'checking'
        ? 'Checking'
        : 'Offline'

  const baselineCardValue = baselineState.loading
    ? '...'
    : baselineState.exists && baselineState.baseline
      ? 'Active'
      : 'Missing'

  const baselineCardDesc = baselineState.error
    ? 'Could not reach GET /baseline'
    : baselineState.exists && baselineState.baseline
      ? `${baselineState.baseline.recordings_used} recording(s) · ${baselineState.baseline.sampling_frequency} Hz`
      : 'Upload healthy recordings first'

  const screeningValue = latestAnomaly
    ? latestAnomaly.status.toUpperCase()
    : 'No Run'

  const screeningDesc = latestAnomaly
    ? `Deviation score: ${formatNumber(latestAnomaly.score, 2)} (threshold ${latestAnomaly.threshold})`
    : 'No recording analyzed in this session'

  return (
    <div className="overview-page">
      <div className="overview-heading">
        <div>
          <h2>Welcome to VYBRIX</h2>
          <p>
            Compare electric motor bearing vibration CSV recordings against a
            healthy reference baseline.
          </p>
        </div>

        <div className="overview-actions">
          <Link to="/upload?mode=baseline">
            <Button variant="secondary">
              <Database size={16} />
              Create Baseline
            </Button>
          </Link>

          <Link to="/upload?mode=analyze">
            <Button variant="primary">
              <Upload size={16} />
              New Analysis
            </Button>
          </Link>
        </div>
      </div>

      <div className="disclaimer-banner">
        <Info size={18} />
        <p>
          <strong>Experimental Screening Tool:</strong> VYBRIX computes
          statistical deviation scores (maximum robust z-score) relative to your
          uploaded healthy baseline. It does not calculate failure probability or
          provide certified industrial bearing fault diagnosis.
        </p>
      </div>

      <div className="metrics-grid">
        <Card>
          <div className="metric-card">
            <div className="metric-top">
              <span>Backend API</span>
              <Activity size={20} />
            </div>
            <h3>{backendStatusLabel}</h3>
            <p>
              {healthState.info
                ? `${healthState.info.application} v${healthState.info.version}`
                : 'FastAPI connection status'}
            </p>
          </div>
        </Card>

        <Card>
          <div className="metric-card">
            <div className="metric-top">
              <span>Healthy Baseline</span>
              <Database size={20} />
            </div>
            <h3>{baselineCardValue}</h3>
            <p>{baselineCardDesc}</p>
          </div>
        </Card>

        <Card>
          <div className="metric-card">
            <div className="metric-top">
              <span>Latest Screening</span>
              <AlertTriangle size={20} />
            </div>
            <h3>{screeningValue}</h3>
            <p>{screeningDesc}</p>
          </div>
        </Card>

        <Card>
          <div className="metric-card">
            <div className="metric-top">
              <span>Session Analyses</span>
              <FileSearch size={20} />
            </div>
            <h3>{analysisHistory.length}</h3>
            <p>Recordings analyzed in current browser session</p>
          </div>
        </Card>
      </div>

      <div className="overview-grid">
        <BaselineStatusCard
          baselineState={baselineState}
          onRefresh={refreshBaseline}
        />

        <Card
          title="Latest Analysis Summary"
          subtitle="Most recent result from POST /analyze in this session"
        >
          {latestResult ? (
            <div className="latest-summary-body">
              <div className="condition-content">
                <div>
                  <span className="condition-name">
                    {latestResult.file_info?.filename || 'Uploaded Recording'}
                  </span>
                  <p>
                    {latestResult.file_info?.signal_column} ·{' '}
                    {latestResult.file_info?.sampling_frequency} Hz ·{' '}
                    {latestResult.file_info?.total_samples} samples
                  </p>
                </div>

                <StatusBadge status={latestAnomaly?.status || 'inconclusive'} />
              </div>

              <div className="baseline-meta-grid">
                <div className="baseline-meta-item">
                  <span>Deviation Score</span>
                  <strong>{formatNumber(latestAnomaly?.score, 3)}</strong>
                </div>
                <div className="baseline-meta-item">
                  <span>Threshold</span>
                  <strong>{latestAnomaly?.threshold ?? 3.5}</strong>
                </div>
                <div className="baseline-meta-item">
                  <span>RMS</span>
                  <strong>
                    {formatNumber(latestResult.signal_metrics?.rms, 4)}
                  </strong>
                </div>
                <div className="baseline-meta-item">
                  <span>Ramanujan Periodicity</span>
                  <strong>
                    {latestResult.ramanujan_analysis
                      ? latestResult.ramanujan_analysis.dominant_period_samples != null
                        ? `q=${latestResult.ramanujan_analysis.dominant_period_samples} (${formatNumber(latestResult.ramanujan_analysis.dominant_period_frequency_hz, 1)} Hz)`
                        : String(latestResult.ramanujan_analysis.periodicity_status || 'unavailable').toUpperCase()
                      : 'Not reported'}
                  </strong>
                </div>
              </div>

              {latestAnomaly?.note && (
                <p className="demo-note">{latestAnomaly.note}</p>
              )}

              <div className="baseline-status-actions">
                <Link to="/signal-analysis">
                  <Button variant="secondary">Signal Analysis</Button>
                </Link>
                <Link to="/ramanujan">
                  <Button variant="secondary">Ramanujan RPT</Button>
                </Link>
                <Link to="/anomalies">
                  <Button variant="primary">Anomaly Details</Button>
                </Link>
              </div>
            </div>
          ) : (
            <div className="empty-state-block">
              <p>
                No vibration recording has been analyzed in this session yet.
              </p>
              <Link to={baselineState.exists ? '/upload?mode=analyze' : '/upload?mode=baseline'}>
                <Button variant="primary">
                  {baselineState.exists
                    ? 'Upload Recording for Analysis'
                    : 'Start by Creating a Baseline'}
                </Button>
              </Link>
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}

export default Overview
