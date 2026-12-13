import { Link } from 'react-router-dom'
import { Activity, Waves, Upload } from 'lucide-react'
import Card from '../components/common/Card'
import Button from '../components/common/Button'
import PageHeader from '../components/common/PageHeader'
import StatusBadge from '../components/common/StatusBadge'
import VibrationChart from '../components/charts/VibrationChart'
import { useVybrix } from '../hooks/useVybrix'
import { formatNumber } from '../utils/formatters'

function findFeatureMetric(result, featureKey) {
  const fromFreq = result?.frequency_features?.[featureKey]
  if (typeof fromFreq === 'number') return fromFreq

  const fromSignal = result?.signal_metrics?.[featureKey]
  if (typeof fromSignal === 'number') return fromSignal

  const fromContributors = result?.anomaly?.top_contributing_features?.find(
    (item) => item.feature === featureKey
  )
  if (typeof fromContributors?.observed_value === 'number') {
    return fromContributors.observed_value
  }

  if (
    featureKey === 'dominant_peak_amplitude' &&
    typeof result?.dominant_frequencies?.[0]?.amplitude === 'number'
  ) {
    return result.dominant_frequencies[0].amplitude
  }

  return null
}

function SignalAnalysis() {
  const {
    latestAnalysis,
    analysisHistory,
    selectedAnalysisId,
    setSelectedAnalysisId
  } = useVybrix()

  if (!latestAnalysis) {
    return (
      <div className="signal-analysis-page">
        <PageHeader
          title="Signal Analysis"
          description="Inspect time-domain waveforms, FFT frequency spectra, and extracted vibration metrics."
        />

        <Card
          title="No Signal Analysis Available"
          subtitle="Run an analysis on a test CSV recording to inspect its signal metrics and spectrum."
        >
          <div className="empty-state-block">
            <p>
              Upload a vibration CSV file on the Dataset Upload page (after
              establishing a healthy baseline) to view backend-computed metrics
              and FFT spectrum plots here.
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

  const { result, waveformPoints } = latestAnalysis
  const fileInfo = result.file_info || {}
  const metrics = result.signal_metrics || {}
  const spectrum = result.frequency_spectrum || { frequencies: [], amplitudes: [] }
  const dominantFrequencies = result.dominant_frequencies || []
  const anomalyStatus = result.anomaly?.status || 'inconclusive'

  const dominantPeakAmplitude = findFeatureMetric(result, 'dominant_peak_amplitude')
  const spectralCentroid = findFeatureMetric(result, 'spectral_centroid')

  const metricItems = [
    { label: 'RMS', value: formatNumber(metrics.rms, 5), source: 'signal_metrics' },
    {
      label: 'Standard Deviation',
      value: formatNumber(metrics.standard_deviation, 5),
      source: 'signal_metrics'
    },
    { label: 'Mean', value: formatNumber(metrics.mean, 5), source: 'signal_metrics' },
    {
      label: 'Peak Amplitude',
      value: formatNumber(metrics.peak_amplitude, 5),
      source: 'signal_metrics'
    },
    {
      label: 'Peak-to-Peak',
      value: formatNumber(metrics.peak_to_peak, 5),
      source: 'signal_metrics'
    },
    {
      label: 'Crest Factor',
      value: formatNumber(metrics.crest_factor, 4),
      source: 'signal_metrics'
    },
    {
      label: 'Dominant Peak Amplitude',
      value:
        dominantPeakAmplitude !== null
          ? formatNumber(dominantPeakAmplitude, 5)
          : 'Not reported',
      source:
        dominantPeakAmplitude !== null
          ? 'API frequency output'
          : 'Not in signal_metrics'
    },
    {
      label: 'Spectral Centroid',
      value:
        spectralCentroid !== null
          ? `${formatNumber(spectralCentroid, 2)} Hz`
          : 'Not in top contributors',
      source:
        spectralCentroid !== null
          ? 'top_contributing_features'
          : 'Reported when top contributor'
    }
  ]

  const spectrumTraces = [
    {
      x: spectrum.frequencies || [],
      y: spectrum.amplitudes || [],
      type: 'scatter',
      mode: 'lines',
      line: { color: '#9CB080', width: 1.6 },
      name: 'FFT Amplitude'
    }
  ]

  if (dominantFrequencies.length > 0) {
    spectrumTraces.push({
      x: dominantFrequencies.map((item) => item.frequency),
      y: dominantFrequencies.map((item) => item.amplitude),
      type: 'scatter',
      mode: 'markers',
      marker: { color: '#D8B76A', size: 8, symbol: 'circle' },
      name: 'Dominant Peaks'
    })
  }

  return (
    <div className="signal-analysis-page">
      <PageHeader
        title="Signal Analysis"
        description={`Backend signal metrics and frequency spectrum for ${fileInfo.filename || 'recording'}.`}
        action={
          <div className="header-status-group">
            <StatusBadge status={anomalyStatus} />
            <Link to="/ramanujan">
              <Button variant="secondary">Ramanujan View</Button>
            </Link>
            <Link to="/upload?mode=analyze">
              <Button variant="secondary">Analyze Another</Button>
            </Link>
          </div>
        }
      />

      {analysisHistory.length > 1 && (
        <div className="session-selector-bar">
          <label htmlFor="analysis-run-select">Selected Session Run:</label>
          <select
            id="analysis-run-select"
            value={selectedAnalysisId || latestAnalysis.id}
            onChange={(event) => setSelectedAnalysisId(event.target.value)}
          >
            {analysisHistory.map((entry) => (
              <option key={entry.id} value={entry.id}>
                {entry.result.file_info?.filename} —{' '}
                {entry.result.anomaly?.status?.toUpperCase()} (score{' '}
                {formatNumber(entry.result.anomaly?.score, 2)})
              </option>
            ))}
          </select>
        </div>
      )}

      <Card
        title="Recording Metadata"
        subtitle="Verified acquisition parameters processed by POST /analyze"
      >
        <div className="baseline-meta-grid">
          <div className="baseline-meta-item">
            <span>Filename</span>
            <strong>{fileInfo.filename || '—'}</strong>
          </div>
          <div className="baseline-meta-item">
            <span>Signal Column</span>
            <strong>{fileInfo.signal_column || '—'}</strong>
          </div>
          <div className="baseline-meta-item">
            <span>Sampling Frequency</span>
            <strong>{fileInfo.sampling_frequency ?? '—'} Hz</strong>
          </div>
          <div className="baseline-meta-item">
            <span>Total Valid Samples</span>
            <strong>{fileInfo.total_samples ?? '—'}</strong>
          </div>
        </div>
      </Card>

      <div className="signal-metrics-grid">
        {metricItems.map((item) => (
          <Card key={item.label}>
            <div className="metric-card">
              <div className="metric-top">
                <span>{item.label}</span>
                <Activity size={17} />
              </div>
              <h3 className="metric-value-sm">{item.value}</h3>
              <p>{item.source}</p>
            </div>
          </Card>
        ))}
      </div>

      <Card
        title="Frequency Spectrum (FFT)"
        subtitle="Hann-windowed single-sided amplitude spectrum returned by the backend"
        className="chart-card"
      >
        {spectrum.frequencies?.length > 0 ? (
          <VibrationChart
            data={spectrumTraces}
            layout={{
              xaxis: { title: 'Frequency (Hz)' },
              yaxis: { title: 'Amplitude' }
            }}
            height={360}
          />
        ) : (
          <p className="demo-note">No frequency spectrum data returned.</p>
        )}
      </Card>

      <div className="overview-grid">
        <Card
          title="Original Vibration Waveform"
          subtitle={
            waveformPoints?.length > 0
              ? `Uploaded signal (${waveformPoints.length} plotted points)`
              : 'Waveform points unavailable for this entry'
          }
        >
          {waveformPoints?.length > 0 ? (
            <VibrationChart
              data={[
                {
                  x: waveformPoints.map((p) => p.time),
                  y: waveformPoints.map((p) => p.amplitude),
                  type: 'scatter',
                  mode: 'lines',
                  line: { color: '#618764', width: 1.4 },
                  name: fileInfo.signal_column || 'Signal'
                }
              ]}
              layout={{
                showlegend: false,
                xaxis: { title: 'Time (seconds)' },
                yaxis: { title: 'Amplitude' }
              }}
              height={320}
            />
          ) : (
            <p className="demo-note">
              Re-upload the CSV on Dataset Upload to view its client-parsed
              time-domain waveform.
            </p>
          )}
        </Card>

        <Card
          title="Dominant Frequencies"
          subtitle="Top spectral peaks identified by the backend"
        >
          {dominantFrequencies.length > 0 ? (
            <div className="preview-table-wrapper">
              <table className="preview-table">
                <thead>
                  <tr>
                    <th>Rank</th>
                    <th>Frequency (Hz)</th>
                    <th>Amplitude</th>
                  </tr>
                </thead>
                <tbody>
                  {dominantFrequencies.map((peak, idx) => (
                    <tr key={`${peak.frequency}-${idx}`}>
                      <td>#{idx + 1}</td>
                      <td>{formatNumber(peak.frequency, 2)} Hz</td>
                      <td>{formatNumber(peak.amplitude, 5)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="empty-state-block">
              <Waves size={20} />
              <p>No dominant frequency peaks were reported for this signal.</p>
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}

export default SignalAnalysis
