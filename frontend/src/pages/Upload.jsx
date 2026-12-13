import { useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  UploadCloud,
  FileSpreadsheet,
  X,
  CheckCircle2,
  Activity,
  AlertCircle,
  Database,
  ArrowRight
} from 'lucide-react'
import Card from '../components/common/Card'
import Button from '../components/common/Button'
import PageHeader from '../components/common/PageHeader'
import StatusBadge from '../components/common/StatusBadge'
import BaselineStatusCard from '../components/common/BaselineStatusCard'
import VibrationChart from '../components/charts/VibrationChart'
import { useVybrix } from '../hooks/useVybrix'
import { analyzeRecording, createBaseline } from '../services/api'
import {
  MIN_SIGNAL_SAMPLES,
  countValidSamples,
  extractWaveformPoints,
  formatFeatureName,
  formatFileSize,
  formatNumber,
  parseCsvFile
} from '../utils/formatters'

function Upload() {
  const [searchParams, setSearchParams] = useSearchParams()
  const {
    baselineState,
    refreshBaseline,
    recordBaselineCreated,
    recordAnalysisResult
  } = useVybrix()

  const requestedMode = searchParams.get('mode')
  const mode =
    requestedMode === 'baseline' || requestedMode === 'analyze'
      ? requestedMode
      : baselineState.exists
        ? 'analyze'
        : 'baseline'

  const setMode = (nextMode) => {
    setSearchParams({ mode: nextMode })
    setError('')
    setSuccessMessage('')
  }

  const [parsedFiles, setParsedFiles] = useState([])
  const [previewIndex, setPreviewIndex] = useState(0)
  const [signalColumn, setSignalColumn] = useState('')
  const [samplingFrequency, setSamplingFrequency] = useState(null)
  const [isDragging, setIsDragging] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [successMessage, setSuccessMessage] = useState('')
  const [latestCreatedBaseline, setLatestCreatedBaseline] = useState(null)
  const [latestAnalyzeOutcome, setLatestAnalyzeOutcome] = useState(null)

  const fileInputRef = useRef(null)

  const resolvedSamplingFrequency =
    samplingFrequency !== null
      ? samplingFrequency
      : mode === 'analyze' && baselineState.exists && baselineState.baseline
        ? String(baselineState.baseline.sampling_frequency)
        : ''

  const resetFiles = () => {
    setParsedFiles([])
    setPreviewIndex(0)
    setSignalColumn('')
    setError('')
    setSuccessMessage('')
    setLatestCreatedBaseline(null)
    setLatestAnalyzeOutcome(null)
    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }

  const handleSelectedFiles = async (fileList) => {
    const incoming = Array.from(fileList || [])
    if (incoming.length === 0) return

    setError('')
    setSuccessMessage('')
    setLatestCreatedBaseline(null)
    setLatestAnalyzeOutcome(null)

    const filesToProcess = mode === 'analyze' ? [incoming[0]] : incoming

    try {
      const results = await Promise.all(filesToProcess.map(parseCsvFile))

      setParsedFiles((prev) => {
        const nextList =
          mode === 'analyze'
            ? results
            : [
                ...prev,
                ...results.filter(
                  (item) =>
                    !prev.some(
                      (existing) =>
                        existing.file.name === item.file.name &&
                        existing.file.size === item.file.size
                    )
                )
              ]

        const firstDataset = nextList[0]
        if (firstDataset) {
          const preferredCol =
            mode === 'analyze' &&
            baselineState.baseline?.signal_column &&
            firstDataset.numericFields.includes(baselineState.baseline.signal_column)
              ? baselineState.baseline.signal_column
              : firstDataset.numericFields[0]

          setSignalColumn((current) =>
            current && firstDataset.numericFields.includes(current)
              ? current
              : preferredCol
          )
        }
        return nextList
      })

      setPreviewIndex(0)
    } catch (parseErr) {
      setError(parseErr.message || 'Unable to parse selected CSV file.')
    } finally {
      if (fileInputRef.current) {
        fileInputRef.current.value = ''
      }
    }
  }

  const removeFileAt = (indexToRemove) => {
    setParsedFiles((prev) => {
      const next = prev.filter((_, idx) => idx !== indexToRemove)
      if (next.length === 0) {
        setSignalColumn('')
      }
      setPreviewIndex((currentIdx) =>
        Math.max(0, Math.min(currentIdx, next.length - 1))
      )
      return next
    })
    setError('')
    setSuccessMessage('')
  }

  const activeDataset = parsedFiles[previewIndex] || parsedFiles[0] || null

  const availableNumericColumns = useMemo(() => {
    if (parsedFiles.length === 0) return []
    const first = parsedFiles[0].numericFields
    if (parsedFiles.length === 1) return first
    // Prefer columns present in all uploaded CSVs; fall back to union so user sees everything
    const common = first.filter((col) =>
      parsedFiles.every((ds) => ds.numericFields.includes(col))
    )
    return common.length > 0 ? common : first
  }, [parsedFiles])

  const frequency = Number(resolvedSamplingFrequency)
  const isFrequencyValid = Number.isFinite(frequency) && frequency > 0

  const validationWarnings = useMemo(() => {
    const warnings = []
    if (parsedFiles.length === 0 || !signalColumn) return warnings

    parsedFiles.forEach((ds) => {
      if (!ds.fields.includes(signalColumn)) {
        warnings.push(
          `"${ds.file.name}" does not contain column "${signalColumn}".`
        )
      } else {
        const count = countValidSamples(ds, signalColumn)
        if (count < MIN_SIGNAL_SAMPLES) {
          warnings.push(
            `"${ds.file.name}" has only ${count} valid numeric samples in "${signalColumn}" (minimum ${MIN_SIGNAL_SAMPLES} required).`
          )
        }
      }
    })

    if (mode === 'analyze' && baselineState.exists && baselineState.baseline) {
      if (signalColumn !== baselineState.baseline.signal_column) {
        warnings.push(
          `Signal column "${signalColumn}" differs from baseline column "${baselineState.baseline.signal_column}".`
        )
      }
      if (
        isFrequencyValid &&
        Math.abs(frequency - baselineState.baseline.sampling_frequency) > 1e-6
      ) {
        warnings.push(
          `Sampling frequency (${frequency} Hz) differs from baseline (${baselineState.baseline.sampling_frequency} Hz).`
        )
      }
    }

    return warnings
  }, [
    parsedFiles,
    signalColumn,
    mode,
    baselineState.exists,
    baselineState.baseline,
    isFrequencyValid,
    frequency
  ])

  const waveformPoints = useMemo(
    () =>
      isFrequencyValid
        ? extractWaveformPoints(activeDataset, signalColumn, frequency)
        : [],
    [activeDataset, signalColumn, frequency, isFrequencyValid]
  )

  const canSubmit =
    parsedFiles.length > 0 &&
    Boolean(signalColumn) &&
    isFrequencyValid &&
    !submitting &&
    (mode === 'baseline' || baselineState.exists)

  const handleSubmit = async () => {
    setError('')
    setSuccessMessage('')
    setLatestCreatedBaseline(null)
    setLatestAnalyzeOutcome(null)

    if (parsedFiles.length === 0) {
      setError('Please upload at least one CSV file first.')
      return
    }

    if (!signalColumn) {
      setError('Please select a numeric vibration signal column.')
      return
    }

    if (!isFrequencyValid) {
      setError('Sampling frequency must be a positive number in Hz.')
      return
    }

    setSubmitting(true)
    try {
      if (mode === 'baseline') {
        const response = await createBaseline({
          files: parsedFiles.map((item) => item.file),
          signalColumn,
          samplingFrequency: frequency
        })

        recordBaselineCreated(response.baseline)
        setLatestCreatedBaseline(response.baseline)
        setSuccessMessage(
          response.message || 'Healthy baseline created successfully.'
        )
      } else {
        const target = parsedFiles[0]
        const response = await analyzeRecording({
          file: target.file,
          signalColumn,
          samplingFrequency: frequency
        })

        const fullWaveform = extractWaveformPoints(
          target,
          signalColumn,
          frequency,
          5000
        )
        recordAnalysisResult(response, fullWaveform)
        setLatestAnalyzeOutcome(response)
        setSuccessMessage(response.message || 'Analysis completed.')
      }
    } catch (apiError) {
      setError(
        apiError.code
          ? `${apiError.code}: ${apiError.message}`
          : apiError.message || 'Request failed.'
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="upload-page">
      <PageHeader
        title="Dataset Upload & Screening"
        description="Step 1: Establish a healthy reference baseline from known healthy recordings. Step 2: Analyze a new recording against the baseline."
      />

      <div className="mode-tabs" role="tablist" aria-label="Upload workflow mode">
        <button
          type="button"
          role="tab"
          aria-selected={mode === 'baseline'}
          className={`mode-tab ${mode === 'baseline' ? 'active' : ''}`}
          onClick={() => setMode('baseline')}
        >
          <Database size={16} />
          <span>1. Create Healthy Baseline</span>
        </button>

        <button
          type="button"
          role="tab"
          aria-selected={mode === 'analyze'}
          className={`mode-tab ${mode === 'analyze' ? 'active' : ''}`}
          onClick={() => setMode('analyze')}
        >
          <Activity size={16} />
          <span>2. Analyze New Recording</span>
        </button>
      </div>

      {mode === 'analyze' && (
        <div className="upload-baseline-banner">
          <BaselineStatusCard
            baselineState={baselineState}
            onRefresh={refreshBaseline}
            showActionLinks={false}
          />
          {!baselineState.loading && !baselineState.exists && !baselineState.error && (
            <div className="inline-alert warning">
              <AlertCircle size={16} />
              <span>
                No healthy baseline exists yet. Create a baseline before running
                an analysis.
              </span>
              <Button variant="secondary" onClick={() => setMode('baseline')}>
                Switch to Baseline Creation
              </Button>
            </div>
          )}
        </div>
      )}

      <Card
        title={
          mode === 'baseline'
            ? 'Upload Healthy Vibration CSV Recordings'
            : 'Upload Test Vibration CSV Recording'
        }
        subtitle={
          mode === 'baseline'
            ? 'Upload one or more healthy CSV files. Multiple recordings are recommended for reliable MAD statistics.'
            : 'Select a single CSV recording to analyze and compare against the active healthy baseline.'
        }
        className="upload-card"
      >
        <div
          className={`upload-dropzone ${isDragging ? 'dragging' : ''}`}
          onDragOver={(event) => {
            event.preventDefault()
            setIsDragging(true)
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={(event) => {
            event.preventDefault()
            setIsDragging(false)
            handleSelectedFiles(event.dataTransfer.files)
          }}
          onClick={() => fileInputRef.current?.click()}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".csv,text/csv"
            multiple={mode === 'baseline'}
            hidden
            onChange={(event) => handleSelectedFiles(event.target.files)}
          />

          <div className="upload-icon">
            <UploadCloud size={34} />
          </div>

          <h3>
            {mode === 'baseline'
              ? 'Drag and drop healthy CSV files here'
              : 'Drag and drop your test CSV file here'}
          </h3>
          <p>
            {mode === 'baseline'
              ? 'or click to select one or multiple CSV recordings'
              : 'or click to browse for a CSV recording'}
          </p>

          <span className="upload-format">
            CSV files only · Maximum 20 MB per file · Minimum {MIN_SIGNAL_SAMPLES} valid samples
          </span>
        </div>

        {error && (
          <div className="inline-alert error">
            <AlertCircle size={16} />
            <span>{error}</span>
          </div>
        )}

        {validationWarnings.length > 0 && (
          <div className="inline-alert warning">
            <AlertCircle size={16} />
            <div>
              {validationWarnings.map((warn) => (
                <div key={warn}>{warn}</div>
              ))}
            </div>
          </div>
        )}

        {parsedFiles.length > 0 && (
          <div className="selected-files-list">
            {parsedFiles.map((item, idx) => (
              <div
                key={`${item.file.name}-${item.file.size}`}
                className={`selected-file ${idx === previewIndex ? 'selected-preview' : ''}`}
                onClick={() => setPreviewIndex(idx)}
              >
                <FileSpreadsheet size={24} />

                <div className="selected-file-info">
                  <strong>{item.file.name}</strong>
                  <span>
                    {formatFileSize(item.file.size)} · {item.totalRows} rows ·{' '}
                    {item.numericFields.length} numeric column(s)
                  </span>
                </div>

                {parsedFiles.length > 1 && (
                  <span className="preview-chip">
                    {idx === previewIndex ? 'Previewing' : 'Click to preview'}
                  </span>
                )}

                <CheckCircle2 size={18} className="file-success" />

                <button
                  type="button"
                  className="remove-file"
                  onClick={(event) => {
                    event.stopPropagation()
                    removeFileAt(idx)
                  }}
                  aria-label={`Remove ${item.file.name}`}
                >
                  <X size={18} />
                </button>
              </div>
            ))}
          </div>
        )}

        <div className="upload-actions">
          <Button
            variant="secondary"
            onClick={resetFiles}
            disabled={parsedFiles.length === 0 || submitting}
          >
            Clear
          </Button>

          <Button
            onClick={handleSubmit}
            loading={submitting}
            disabled={!canSubmit}
          >
            {mode === 'baseline'
              ? `Create Healthy Baseline (${parsedFiles.length})`
              : 'Analyze Recording'}
          </Button>
        </div>
      </Card>

      {parsedFiles.length > 0 && (
        <Card
          title="Signal Configuration"
          subtitle="Select the vibration column and specify the sampling frequency in Hz."
          className="configuration-card"
        >
          <div className="configuration-grid">
            <div className="configuration-field">
              <label htmlFor="signal-column">Vibration Signal Column</label>

              <select
                id="signal-column"
                value={signalColumn}
                onChange={(event) => setSignalColumn(event.target.value)}
              >
                {availableNumericColumns.map((field) => (
                  <option key={field} value={field}>
                    {field}
                  </option>
                ))}
              </select>

              <span>
                Must match across baseline and test recordings.
              </span>
            </div>

            <div className="configuration-field">
              <label htmlFor="sampling-frequency">Sampling Frequency (Hz)</label>

              <input
                id="sampling-frequency"
                type="number"
                min="0"
                step="any"
                placeholder="e.g. 12000"
                value={resolvedSamplingFrequency}
                onChange={(event) => setSamplingFrequency(event.target.value)}
              />

              <span>
                Positive acquisition rate in samples per second (Hz).
              </span>
            </div>
          </div>
        </Card>
      )}

      {successMessage && latestCreatedBaseline && (
        <Card
          title="Baseline Created"
          subtitle={successMessage}
          className="result-highlight-card"
        >
          <div className="baseline-status-header">
            <div className="baseline-status-title">
              <CheckCircle2 size={18} />
              <span>{latestCreatedBaseline.baseline_id}</span>
            </div>
            <StatusBadge
              status={
                latestCreatedBaseline.reference_quality === 'insufficient'
                  ? 'insufficient'
                  : 'healthy'
              }
              label={
                latestCreatedBaseline.reference_quality === 'insufficient'
                  ? 'Insufficient Reference'
                  : 'Baseline Ready'
              }
            />
          </div>

          {latestCreatedBaseline.reference_quality === 'insufficient' && (
            <div className="inline-alert warning">
              <AlertCircle size={16} />
              <span>
                Single short recording (&lt; 128 samples) cannot estimate healthy
                variability; analyses against this baseline will be INCONCLUSIVE.
              </span>
            </div>
          )}

          <div className="baseline-meta-grid">
            <div className="baseline-meta-item">
              <span>Recordings Used</span>
              <strong>{latestCreatedBaseline.recordings_used}</strong>
            </div>
            <div className="baseline-meta-item">
              <span>Segments Evaluated</span>
              <strong>{latestCreatedBaseline.segments_used ?? latestCreatedBaseline.recordings_used}</strong>
            </div>
            <div className="baseline-meta-item">
              <span>Signal Column</span>
              <strong>{latestCreatedBaseline.signal_column}</strong>
            </div>
            <div className="baseline-meta-item">
              <span>Sampling Frequency</span>
              <strong>{latestCreatedBaseline.sampling_frequency} Hz</strong>
            </div>
            {latestCreatedBaseline.schema_version && (
              <div className="baseline-meta-item">
                <span>Schema / Ramanujan</span>
                <strong>
                  v{latestCreatedBaseline.schema_version} ·{' '}
                  {latestCreatedBaseline.capabilities?.ramanujan
                    ? 'RPT Enabled'
                    : 'Conventional Only'}
                </strong>
              </div>
            )}
          </div>

          {latestCreatedBaseline.capabilities?.ramanujan_note && (
            <p className="demo-note">{latestCreatedBaseline.capabilities.ramanujan_note}</p>
          )}

          {latestCreatedBaseline.features && (
            <div className="preview-table-wrapper">
              <table className="preview-table">
                <thead>
                  <tr>
                    <th>Feature</th>
                    <th>Baseline Median</th>
                    <th>MAD</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(latestCreatedBaseline.features).map(
                    ([featureKey, stats]) => (
                      <tr key={featureKey}>
                        <td>{formatFeatureName(featureKey)}</td>
                        <td>{formatNumber(stats.median, 4)}</td>
                        <td>{formatNumber(stats.mad, 4)}</td>
                      </tr>
                    )
                  )}
                </tbody>
              </table>
            </div>
          )}

          <div className="baseline-status-actions">
            <Button
              variant="primary"
              onClick={() => {
                resetFiles()
                setMode('analyze')
              }}
            >
              Proceed to New Recording Analysis
              <ArrowRight size={15} />
            </Button>
          </div>
        </Card>
      )}

      {successMessage && latestAnalyzeOutcome && (
        <Card
          title="Analysis Complete"
          subtitle={successMessage}
          className="result-highlight-card"
        >
          <div className="baseline-status-header">
            <div className="baseline-status-title">
              <span>{latestAnalyzeOutcome.file_info?.filename}</span>
            </div>
            <StatusBadge status={latestAnalyzeOutcome.anomaly?.status} />
          </div>

          <div className="baseline-meta-grid">
            <div className="baseline-meta-item">
              <span>Deviation Score</span>
              <strong>
                {formatNumber(latestAnalyzeOutcome.anomaly?.score, 3)}
              </strong>
            </div>
            <div className="baseline-meta-item">
              <span>Threshold</span>
              <strong>{latestAnalyzeOutcome.anomaly?.threshold ?? 3.5}</strong>
            </div>
            <div className="baseline-meta-item">
              <span>RMS</span>
              <strong>
                {formatNumber(latestAnalyzeOutcome.signal_metrics?.rms, 4)}
              </strong>
            </div>
            <div className="baseline-meta-item">
              <span>Total Samples</span>
              <strong>{latestAnalyzeOutcome.file_info?.total_samples}</strong>
            </div>
            {latestAnalyzeOutcome.ramanujan_analysis && (
              <div className="baseline-meta-item">
                <span>Ramanujan Periodicity</span>
                <strong>
                  {latestAnalyzeOutcome.ramanujan_analysis.dominant_period_samples != null
                    ? `q=${latestAnalyzeOutcome.ramanujan_analysis.dominant_period_samples} (${formatNumber(latestAnalyzeOutcome.ramanujan_analysis.dominant_period_frequency_hz, 1)} Hz)`
                    : String(latestAnalyzeOutcome.ramanujan_analysis.periodicity_status || 'unavailable').toUpperCase()}
                </strong>
              </div>
            )}
          </div>

          {latestAnalyzeOutcome.anomaly?.note && (
            <p className="demo-note">{latestAnalyzeOutcome.anomaly.note}</p>
          )}

          <div className="baseline-status-actions">
            <Link to="/signal-analysis">
              <Button variant="secondary">View Signal &amp; Spectrum</Button>
            </Link>
            <Link to="/ramanujan">
              <Button variant="secondary">View Ramanujan RPT</Button>
            </Link>
            <Link to="/anomalies">
              <Button variant="primary">View Anomaly Screening</Button>
            </Link>
          </div>
        </Card>
      )}

      {activeDataset && waveformPoints.length > 0 && (
        <Card
          title="Local Waveform Preview"
          subtitle={`${activeDataset.file.name} · ${signalColumn} · ${frequency} Hz`}
          className="waveform-card"
        >
          <div className="waveform-heading">
            <Activity size={20} />
            <span>
              Showing {waveformPoints.length} client-parsed points (pre-upload preview)
            </span>
          </div>

          <VibrationChart
            data={[
              {
                x: waveformPoints.map((p) => p.time),
                y: waveformPoints.map((p) => p.amplitude),
                type: 'scatter',
                mode: 'lines',
                line: { color: '#9CB080', width: 1.5 },
                name: signalColumn
              }
            ]}
            layout={{
              showlegend: false,
              xaxis: { title: 'Time (seconds)' },
              yaxis: { title: 'Amplitude' }
            }}
            height={340}
          />
        </Card>
      )}

      {activeDataset && (
        <Card
          title="Dataset Preview"
          subtitle={`${activeDataset.file.name} — first ${Math.min(5, activeDataset.totalRows)} of ${activeDataset.totalRows} rows`}
          className="preview-card"
        >
          <div className="dataset-summary">
            <div>
              <span>Rows</span>
              <strong>{activeDataset.totalRows}</strong>
            </div>
            <div>
              <span>Columns</span>
              <strong>{activeDataset.fields.length}</strong>
            </div>
            <div>
              <span>Valid Samples ({signalColumn || '—'})</span>
              <strong>
                {signalColumn
                  ? countValidSamples(activeDataset, signalColumn)
                  : '—'}
              </strong>
            </div>
          </div>

          <div className="preview-table-wrapper">
            <table className="preview-table">
              <thead>
                <tr>
                  {activeDataset.fields.map((field) => (
                    <th key={field}>{field}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {activeDataset.rows.slice(0, 5).map((row, index) => (
                  <tr key={index}>
                    {activeDataset.fields.map((field) => (
                      <td key={field}>{row[field] ?? '—'}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <div className="upload-guidelines">
        <h3>Dataset Guidelines</h3>
        <ul>
          <li>Upload vibration recordings in CSV format (max 20 MB per file).</li>
          <li>Each file must contain a numeric signal column with at least {MIN_SIGNAL_SAMPLES} finite samples.</li>
          <li>Baseline and test recordings must use compatible signal column names, sampling frequencies (Hz), and measurement units.</li>
          <li>Multiple healthy CSV files are recommended for baseline creation; single recordings of at least 128 samples are split into non-overlapping windows.</li>
        </ul>
      </div>
    </div>
  )
}

export default Upload
