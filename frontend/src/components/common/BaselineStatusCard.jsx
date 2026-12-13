import { RefreshCw, AlertCircle, Database } from 'lucide-react'
import { Link } from 'react-router-dom'
import Card from './Card'
import StatusBadge from './StatusBadge'
import Button from './Button'
import { formatTimestamp } from '../../utils/formatters'

function formatReferenceQuality(quality) {
  if (!quality) return null
  const labels = {
    multi_recording: 'Multi-recording reference',
    single_recording_windowed: 'Single recording (windowed)',
    insufficient: 'Insufficient reference data'
  }
  return labels[quality] || quality
}

function BaselineStatusCard({
  baselineState,
  onRefresh,
  showActionLinks = true
}) {
  const { loading, exists, baseline, createdDetails, error } = baselineState
  const referenceQuality = baseline?.reference_quality ?? createdDetails?.reference_quality
  const segmentsUsed = baseline?.segments_used ?? createdDetails?.segments_used
  const schemaVersion = baseline?.schema_version ?? createdDetails?.schema_version
  const capabilities = baseline?.capabilities ?? createdDetails?.capabilities

  let badgeStatus = 'warning'
  let badgeLabel = 'No Baseline'
  let usabilityNote = 'Create a healthy baseline before analysing new recordings.'

  if (loading) {
    badgeStatus = 'checking'
    badgeLabel = 'Checking...'
    usabilityNote = 'Retrieving baseline status from the backend.'
  } else if (error) {
    badgeStatus = 'offline'
    badgeLabel = 'Unavailable'
    usabilityNote = error.message
  } else if (exists && baseline) {
    if (referenceQuality === 'insufficient') {
      badgeStatus = 'insufficient'
      badgeLabel = 'Insufficient Reference'
      usabilityNote =
        'Baseline exists, but reference data is too short for reliable comparison. Analyses will return INCONCLUSIVE.'
    } else if (baseline.recordings_used === 1 && !referenceQuality) {
      badgeStatus = 'warning'
      badgeLabel = 'Single Recording'
      usabilityNote =
        'Baseline uses 1 recording. Upload multiple healthy recordings or >= 128 samples for stronger reference statistics.'
    } else {
      badgeStatus = 'healthy'
      badgeLabel = 'Usable Baseline'
      usabilityNote =
        'Healthy baseline is active. New recordings must match its signal column and sampling frequency.'
    }
  }

  return (
    <Card
      title="Healthy Baseline Status"
      subtitle="Live reference state retrieved from GET /baseline"
    >
      <div className="baseline-status-header">
        <div className="baseline-status-title">
          <Database size={18} />
          <span>
            {exists && baseline ? baseline.baseline_id : 'No Active Baseline'}
          </span>
        </div>

        <StatusBadge status={badgeStatus} label={badgeLabel} />
      </div>

      {error ? (
        <div className="inline-alert error">
          <AlertCircle size={16} />
          <span>{error.message}</span>
        </div>
      ) : (
        <p className="baseline-usability-note">{usabilityNote}</p>
      )}

      {exists && baseline && (
        <div className="baseline-meta-grid">
          <div className="baseline-meta-item">
            <span>Recordings Used</span>
            <strong>{baseline.recordings_used}</strong>
          </div>

          <div className="baseline-meta-item">
            <span>Signal Column</span>
            <strong>{baseline.signal_column}</strong>
          </div>

          <div className="baseline-meta-item">
            <span>Sampling Frequency</span>
            <strong>{baseline.sampling_frequency} Hz</strong>
          </div>

          <div className="baseline-meta-item">
            <span>Created At</span>
            <strong>{formatTimestamp(baseline.created_at)}</strong>
          </div>

          {typeof segmentsUsed === 'number' && (
            <div className="baseline-meta-item">
              <span>Segments Evaluated</span>
              <strong>{segmentsUsed}</strong>
            </div>
          )}

          {referenceQuality && (
            <div className="baseline-meta-item">
              <span>Reference Quality</span>
              <strong>{formatReferenceQuality(referenceQuality)}</strong>
            </div>
          )}

          {schemaVersion && (
            <div className="baseline-meta-item">
              <span>Baseline Schema</span>
              <strong>v{schemaVersion}</strong>
            </div>
          )}

          {capabilities && (
            <div className="baseline-meta-item">
              <span>Ramanujan Baseline</span>
              <strong>
                {capabilities.ramanujan
                  ? `Active (${capabilities.ramanujan_segments_used ?? segmentsUsed ?? 0} seg)`
                  : capabilities.ramanujan_status === 'legacy_missing'
                    ? 'Legacy v1.0 (N/A)'
                    : 'Unavailable'}
              </strong>
            </div>
          )}
        </div>
      )}

      <div className="baseline-status-actions">
        {onRefresh && (
          <Button variant="secondary" onClick={onRefresh} loading={loading}>
            <RefreshCw size={15} />
            Refresh Status
          </Button>
        )}

        {showActionLinks && (
          <Link to={exists ? '/upload?mode=analyze' : '/upload?mode=baseline'}>
            <Button variant="primary">
              {exists ? 'Analyze Recording' : 'Create Healthy Baseline'}
            </Button>
          </Link>
        )}
      </div>
    </Card>
  )
}

export default BaselineStatusCard
