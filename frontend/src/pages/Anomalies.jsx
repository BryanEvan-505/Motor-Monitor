import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  Info,
  Upload
} from 'lucide-react'
import Card from '../components/common/Card'
import Button from '../components/common/Button'
import PageHeader from '../components/common/PageHeader'
import StatusBadge from '../components/common/StatusBadge'
import VibrationChart from '../components/charts/VibrationChart'
import { useVybrix } from '../hooks/useVybrix'
import {
  formatFeatureName,
  formatGroupName,
  formatNumber,
  formatTimestamp
} from '../utils/formatters'

const statusExplanations = {
  normal: {
    title: 'Within Healthy Reference Limits (NORMAL)',
    detail:
      'All compared vibration features remained at or below the experimental robust z-score threshold. Continue periodic screening; this does not guarantee zero bearing wear.',
    Icon: CheckCircle2
  },
  anomalous: {
    title: 'Abnormal Deviation Detected (ANOMALOUS)',
    detail:
      'One or more extracted features exceeded the experimental threshold relative to your healthy baseline. Inspect the contributing features and verify acquisition conditions.',
    Icon: AlertTriangle
  },
  inconclusive: {
    title: 'Comparison Inconclusive (NOT Normal / Healthy)',
    detail:
      'The backend could not establish a reliable comparison—typically due to insufficient healthy reference data or zero statistical spread in the baseline. Do not treat an inconclusive result as healthy.',
    Icon: HelpCircle
  }
}

function Anomalies() {
  const {
    latestAnalysis,
    analysisHistory,
    selectedAnalysisId,
    setSelectedAnalysisId
  } = useVybrix()

  if (!latestAnalysis) {
    return (
      <div className="anomalies-page">
        <PageHeader
          title="Anomaly Monitoring"
          description="Review statistical deviations between test recordings and the healthy baseline."
        />

        <Card
          title="No Screening Results Yet"
          subtitle="Upload and analyze a vibration recording to inspect anomaly scores."
        >
          <div className="empty-state-block">
            <p>
              Once a recording is analyzed via POST /analyze, this page displays
              its status (NORMAL, ANOMALOUS, or INCONCLUSIVE), robust z-score,
              and top contributing features.
            </p>
            <Link to="/upload?mode=analyze">
              <Button variant="primary">
                <Upload size={16} />
                Analyze a Recording
              </Button>
            </Link>
          </div>
        </Card>
      </div>
    )
  }

  const { result } = latestAnalysis
  const anomaly = result.anomaly || {}
  const status = String(anomaly.status || 'inconclusive').toLowerCase()
  const statusInfo = statusExplanations[status] || statusExplanations.inconclusive
  const StatusIcon = statusInfo.Icon
  const contributors = anomaly.top_contributing_features || []
  const threshold = anomaly.threshold ?? 3.5
  const groupAssessments = anomaly.group_assessments || {}
  const contributingGroups = anomaly.contributing_groups || []
  const groupKeys = ['time_domain', 'frequency_domain', 'ramanujan']

  return (
    <div className="anomalies-page">
      <PageHeader
        title="Anomaly Monitoring"
        description={`Screening evaluation for ${result.file_info?.filename || 'recording'}.`}
        action={
          <Link to="/upload?mode=analyze">
            <Button variant="primary">Analyze Another Recording</Button>
          </Link>
        }
      />

      <div className="disclaimer-banner">
        <Info size={18} />
        <p>
          <strong>Score Interpretation:</strong> The anomaly score is a{' '}
          <code>{anomaly.score_type || 'maximum_robust_z_score'}</code>{' '}
          measuring standard-deviation-equivalent distance from the healthy
          baseline median. It is <strong>not</strong> a percentage probability
          of bearing failure.
        </p>
      </div>

      <Card className={`verdict-card verdict-${status}`}>
        <div className="verdict-header">
          <div className="verdict-title">
            <StatusIcon size={24} />
            <div>
              <h3>{statusInfo.title}</h3>
              <p>{statusInfo.detail}</p>
            </div>
          </div>

          <StatusBadge status={status} />
        </div>

        <div className="baseline-meta-grid">
          <div className="baseline-meta-item">
            <span>Combined Deviation Score</span>
            <strong>{formatNumber(anomaly.combined_score ?? anomaly.score, 4)}</strong>
          </div>
          <div className="baseline-meta-item">
            <span>Experimental Threshold</span>
            <strong>{threshold}</strong>
          </div>
          <div className="baseline-meta-item">
            <span>Baseline Schema</span>
            <strong>
              v{anomaly.baseline_schema_version || '1.0'}
              {anomaly.baseline_capabilities
                ? anomaly.baseline_capabilities.ramanujan
                  ? ' (RPT Enabled)'
                  : ' (Conventional Only)'
                : ''}
            </strong>
          </div>
          <div className="baseline-meta-item">
            <span>Contributing Groups</span>
            <strong>
              {contributingGroups.length > 0
                ? contributingGroups.map((g) => formatGroupName(g)).join(', ')
                : status === 'normal'
                  ? 'None (Within Limits)'
                  : '—'}
            </strong>
          </div>
        </div>

        {(anomaly.assessment_summary || anomaly.note) && (
          <div className="backend-note-box">
            {anomaly.assessment_summary && (
              <div>
                <strong>Assessment:</strong> {anomaly.assessment_summary}
              </div>
            )}
            {anomaly.note && (
              <div style={{ marginTop: anomaly.assessment_summary ? 4 : 0 }}>
                <strong>Backend Note:</strong> {anomaly.note}
              </div>
            )}
          </div>
        )}
      </Card>

      {Object.keys(groupAssessments).length > 0 && (
        <div className="group-assessments-grid">
          {groupKeys.map((groupKey) => {
            const grp = groupAssessments[groupKey] || {}
            const isAvailable = Boolean(grp.available)
            const grpStatus = isAvailable ? grp.status || 'normal' : 'unavailable'
            return (
              <Card key={groupKey}>
                <div className="group-score-card">
                  <div className="group-score-header">
                    <h4>{formatGroupName(groupKey)}</h4>
                    <StatusBadge status={grpStatus} />
                  </div>

                  <div className="group-score-value">
                    <span>Group Normalized Z-Score</span>
                    <strong>
                      {isAvailable ? formatNumber(grp.score, 3) : 'N/A'}
                    </strong>
                  </div>

                  {isAvailable ? (
                    <div className="group-substats">
                      <span>Max Raw Z: {formatNumber(grp.raw_max_z_score, 2)}</span>
                      <span>RMS Z: {formatNumber(grp.rms_z_score, 2)}</span>
                      <span>Features: {grp.feature_count ?? 0}</span>
                    </div>
                  ) : (
                    <div className="group-substats">
                      <span>Excluded from combined score</span>
                    </div>
                  )}

                  {grp.reason && (
                    <p className="demo-note" style={{ margin: 0 }}>
                      {grp.reason}
                    </p>
                  )}
                </div>
              </Card>
            )
          })}
        </div>
      )}

      <div className="overview-grid">
        <Card
          title="Contributing Feature Deviation"
          subtitle={`Robust z-scores compared against threshold (${threshold})`}
        >
          {contributors.length > 0 ? (
            <VibrationChart
              data={[
                {
                  x: contributors.map((item) => formatFeatureName(item.feature)),
                  y: contributors.map((item) => item.robust_z_score),
                  type: 'bar',
                  marker: {
                    color: contributors.map((item) =>
                      item.robust_z_score > threshold ? '#E58A8A' : '#9CB080'
                    )
                  },
                  name: 'Robust Z-Score'
                }
              ]}
              layout={{
                showlegend: false,
                xaxis: { title: 'Feature' },
                yaxis: { title: 'Robust Z-Score (dimensionless)' },
                shapes: [
                  {
                    type: 'line',
                    xref: 'paper',
                    x0: 0,
                    x1: 1,
                    y0: threshold,
                    y1: threshold,
                    line: {
                      color: '#D8B76A',
                      width: 2,
                      dash: 'dash'
                    }
                  }
                ],
                annotations: [
                  {
                    xref: 'paper',
                    x: 1,
                    y: threshold,
                    xanchor: 'right',
                    yanchor: 'bottom',
                    text: `Threshold (${threshold})`,
                    showarrow: false,
                    font: { color: '#D8B76A', size: 11 }
                  }
                ]
              }}
              height={320}
            />
          ) : (
            <p className="demo-note">No contributing features returned.</p>
          )}
        </Card>

        <Card
          title="Top Contributing Features"
          subtitle="Observed test values versus healthy baseline medians"
        >
          {contributors.length > 0 ? (
            <div className="preview-table-wrapper">
              <table className="preview-table">
                <thead>
                  <tr>
                    <th>Feature</th>
                    <th>Domain</th>
                    <th>Observed</th>
                    <th>Baseline Median</th>
                    <th>Robust Z-Score</th>
                    <th>Check</th>
                  </tr>
                </thead>
                <tbody>
                  {contributors.map((item) => {
                    const exceeded = item.robust_z_score > threshold
                    return (
                      <tr key={item.feature}>
                        <td>{formatFeatureName(item.feature)}</td>
                        <td>
                          <span className="group-chip">
                            {item.group
                              ? formatGroupName(item.group)
                              : item.feature?.startsWith('rpt_')
                                ? 'Ramanujan RPT'
                                : 'Conventional'}
                          </span>
                        </td>
                        <td>{formatNumber(item.observed_value, 4)}</td>
                        <td>{formatNumber(item.baseline_median, 4)}</td>
                        <td>{formatNumber(item.robust_z_score, 3)}</td>
                        <td>
                          <StatusBadge
                            status={
                              status === 'inconclusive'
                                ? 'inconclusive'
                                : exceeded
                                  ? 'anomalous'
                                  : 'normal'
                            }
                            label={
                              status === 'inconclusive'
                                ? 'Inconclusive'
                                : exceeded
                                  ? 'Above Threshold'
                                  : 'Within Limit'
                            }
                          />
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="demo-note">No feature breakdown available.</p>
          )}
        </Card>
      </div>

      {analysisHistory.length > 0 && (
        <Card
          title="Session Screening Log"
          subtitle="Recordings analyzed during this browser session (click a row to inspect)"
        >
          <div className="preview-table-wrapper">
            <table className="preview-table clickable-rows">
              <thead>
                <tr>
                  <th>Time</th>
                  <th>Filename</th>
                  <th>Status</th>
                  <th>Deviation Score</th>
                  <th>RMS</th>
                </tr>
              </thead>
              <tbody>
                {analysisHistory.map((entry) => {
                  const isSelected =
                    (selectedAnalysisId || latestAnalysis.id) === entry.id
                  return (
                    <tr
                      key={entry.id}
                      className={isSelected ? 'active-row' : undefined}
                      onClick={() => setSelectedAnalysisId(entry.id)}
                    >
                      <td>{formatTimestamp(entry.analyzedAt)}</td>
                      <td>{entry.result.file_info?.filename}</td>
                      <td>
                        <StatusBadge status={entry.result.anomaly?.status} />
                      </td>
                      <td>{formatNumber(entry.result.anomaly?.score, 3)}</td>
                      <td>
                        {formatNumber(entry.result.signal_metrics?.rms, 4)}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  )
}

export default Anomalies
