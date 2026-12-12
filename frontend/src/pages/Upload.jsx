
import { useState, useRef } from 'react'
import Papa from 'papaparse'
import Plot from 'react-plotly.js'

import {
  UploadCloud,
  FileSpreadsheet,
  X,
  CheckCircle2,
  Activity
} from 'lucide-react'

import Card from '../components/common/Card'
import Button from '../components/common/Button'
import PageHeader from '../components/common/PageHeader'

function Upload() {
  const [file, setFile] = useState(null)
  const [dataset, setDataset] = useState(null)
  const [error, setError] = useState('')
  const [isDragging, setIsDragging] = useState(false)

  const [signalColumn, setSignalColumn] = useState('')
  const [samplingFrequency, setSamplingFrequency] = useState('')
  const [isConfigured, setIsConfigured] = useState(false)

  const fileInputRef = useRef(null)

  // FILE UPLOAD AND VALIDATION

  const handleFile = (selectedFile) => {
    setError('')
    setFile(null)
    setDataset(null)
    setSignalColumn('')
    setSamplingFrequency('')
    setIsConfigured(false)

    if (!selectedFile) return

    if (!selectedFile.name.toLowerCase().endsWith('.csv')) {
      setError('Please upload a CSV file.')
      return
    }

    if (selectedFile.size > 20 * 1024 * 1024) {
      setError('File size must not exceed 20 MB.')
      return
    }

    if (selectedFile.size === 0) {
      setError('The selected file is empty.')
      return
    }

    Papa.parse(selectedFile, {
      header: true,
      skipEmptyLines: 'greedy',
      dynamicTyping: true,

      complete: (results) => {
        const fields = results.meta.fields || []
        const rows = results.data

        if (fields.length === 0 || rows.length === 0) {
          setError('The CSV must contain headers and data rows.')
          return
        }

        if (results.errors.length > 0) {
          setError('The CSV contains formatting errors.')
          return
        }

        const numericFields = fields.filter((field) =>
          rows.some(
            (row) =>
              typeof row[field] === 'number' &&
              Number.isFinite(row[field])
          )
        )

        if (numericFields.length === 0) {
          setError('No numerical measurement columns were found.')
          return
        }

        setFile(selectedFile)

        setDataset({
          fields,
          rows,
          totalRows: rows.length,
          numericFields
        })

        setSignalColumn(numericFields[0])
      },

      error: () => {
        setError('Unable to read this CSV file.')
      }
    })
  }

  // DRAG AND DROP

  const handleDrop = (event) => {
    event.preventDefault()
    setIsDragging(false)
    handleFile(event.dataTransfer.files[0])
  }

  // REMOVE FILE

  const removeFile = () => {
    setFile(null)
    setDataset(null)
    setError('')
    setSignalColumn('')
    setSamplingFrequency('')
    setIsConfigured(false)

    if (fileInputRef.current) {
      fileInputRef.current.value = ''
    }
  }

  // FILE SIZE

  const formatSize = (bytes) => {
    return (bytes / (1024 * 1024)).toFixed(2) + ' MB'
  }

  // CONFIGURATION

  const handleContinue = () => {
    const frequency = Number(samplingFrequency)

    if (
      !dataset ||
      !signalColumn ||
      !Number.isFinite(frequency) ||
      frequency <= 0
    ) {
      setError('Please provide a valid signal configuration.')
      return
    }

    setError('')
    setIsConfigured(true)
  }

  // PREPARE WAVEFORM DATA

  const frequency = Number(samplingFrequency)

  const signalPoints = dataset && Number.isFinite(frequency) && frequency > 0
    ? dataset.rows
        .map((row, index) => ({
          time: index / frequency,
          amplitude: row[signalColumn]
        }))
        .filter((point) =>
          typeof point.amplitude === 'number' &&
          Number.isFinite(point.amplitude)
        )
        .slice(0, 5000)
    : []

  return (
    <div className="upload-page">

      <PageHeader
        title="Dataset Upload"
        description="Upload vibration datasets to begin motor condition analysis."
      />

      {/* UPLOAD */}

      <Card
        title="Upload Vibration Dataset"
        subtitle="Select a CSV file containing vibration measurements."
        className="upload-card"
      >

        <div
          className={`upload-dropzone ${isDragging ? 'dragging' : ''}`}
          onDragOver={(event) => {
            event.preventDefault()
            setIsDragging(true)
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
        >

          <input
            ref={fileInputRef}
            type="file"
            accept=".csv,text/csv"
            hidden
            onChange={(event) => handleFile(event.target.files[0])}
          />

          <div className="upload-icon">
            <UploadCloud size={34} />
          </div>

          <h3>Drag and drop your dataset here</h3>
          <p>or click to browse files</p>

          <span className="upload-format">
            CSV files only · Maximum size: 20 MB
          </span>

        </div>

        {error && (
          <div className="upload-error">
            {error}
          </div>
        )}

        {file && dataset && (
          <div className="selected-file">

            <FileSpreadsheet size={26} />

            <div className="selected-file-info">
              <strong>{file.name}</strong>
              <span>
                {formatSize(file.size)} · {dataset.totalRows} rows
              </span>
            </div>

            <CheckCircle2 size={20} className="file-success" />

            <button
              type="button"
              className="remove-file"
              onClick={(event) => {
                event.stopPropagation()
                removeFile()
              }}
              aria-label="Remove selected file"
            >
              <X size={18} />
            </button>

          </div>
        )}

        <div className="upload-actions">

          <Button
            variant="secondary"
            onClick={removeFile}
            disabled={!file}
          >
            Clear
          </Button>

          <Button
            onClick={handleContinue}
            disabled={
              !dataset ||
              !signalColumn ||
              !samplingFrequency ||
              !Number.isFinite(frequency) ||
              frequency <= 0
            }
          >
            Continue
          </Button>

        </div>

      </Card>

      {/* SIGNAL CONFIGURATION */}

      {dataset && (
        <Card
          title="Signal Configuration"
          subtitle="Specify which vibration measurements should be analysed."
          className="configuration-card"
        >

          <div className="configuration-grid">

            <div className="configuration-field">
              <label htmlFor="signal-column">
                Vibration Signal Column
              </label>

              <select
                id="signal-column"
                value={signalColumn}
                onChange={(event) => {
                  setSignalColumn(event.target.value)
                  setIsConfigured(false)
                }}
              >
                {dataset.numericFields.map((field) => (
                  <option key={field} value={field}>
                    {field}
                  </option>
                ))}
              </select>

              <span>
                Select the column containing vibration measurements.
              </span>
            </div>

            <div className="configuration-field">
              <label htmlFor="sampling-frequency">
                Sampling Frequency (Hz)
              </label>

              <input
                id="sampling-frequency"
                type="number"
                min="0"
                step="any"
                placeholder="e.g. 12000"
                value={samplingFrequency}
                onChange={(event) => {
                  setSamplingFrequency(event.target.value)
                  setIsConfigured(false)
                }}
              />

              <span>
                Enter the number of samples recorded per second.
              </span>
            </div>

          </div>

          {isConfigured && (
            <p className="configuration-success">
              <CheckCircle2 size={17} />
              Dataset configuration is valid.
            </p>
          )}

        </Card>
      )}

      {/* SIGNAL WAVEFORM */}

      {isConfigured && signalPoints.length > 0 && (
        <Card
          title="Vibration Signal"
          subtitle={`Waveform for ${signalColumn} · ${frequency} Hz`}
          className="waveform-card"
        >

          <div className="waveform-heading">
            <Activity size={20} />
            <span>
              Showing {signalPoints.length} data points
            </span>
          </div>

          <div className="waveform-chart">
            <Plot
              data={[
                {
                  x: signalPoints.map((point) => point.time),
                  y: signalPoints.map((point) => point.amplitude),
                  type: 'scatter',
                  mode: 'lines',
                  line: {
                    color: '#9CB080',
                    width: 1.5
                  },
                  name: signalColumn
                }
              ]}
              layout={{
                autosize: true,
                height: 380,
                margin: {
                  l: 65,
                  r: 25,
                  t: 20,
                  b: 55
                },
                paper_bgcolor: 'transparent',
                plot_bgcolor: 'transparent',
                font: {
                  color: '#C5CEC7'
                },
                xaxis: {
                  title: 'Time (seconds)',
                  gridcolor: '#2B5748',
                  zerolinecolor: '#2B5748'
                },
                yaxis: {
                  title: 'Amplitude',
                  gridcolor: '#2B5748',
                  zerolinecolor: '#2B5748'
                },
                showlegend: false
              }}
              config={{
                responsive: true,
                displaylogo: false
              }}
              useResizeHandler
              style={{
                width: '100%',
                height: '380px'
              }}
            />
          </div>

        </Card>
      )}

      {/* DATASET PREVIEW */}

      {dataset && (
        <Card
          title="Dataset Preview"
          subtitle={`Showing the first ${Math.min(5, dataset.totalRows)} of ${dataset.totalRows} records.`}
          className="preview-card"
        >

          <div className="dataset-summary">

            <div>
              <span>Rows</span>
              <strong>{dataset.totalRows}</strong>
            </div>

            <div>
              <span>Columns</span>
              <strong>{dataset.fields.length}</strong>
            </div>

          </div>

          <div className="preview-table-wrapper">

            <table className="preview-table">
              <thead>
                <tr>
                  {dataset.fields.map((field) => (
                    <th key={field}>{field}</th>
                  ))}
                </tr>
              </thead>

              <tbody>
                {dataset.rows.slice(0, 5).map((row, index) => (
                  <tr key={index}>
                    {dataset.fields.map((field) => (
                      <td key={field}>
                        {row[field] ?? '—'}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>

          </div>

        </Card>
      )}

      {/* GUIDELINES */}

      <div className="upload-guidelines">
        <h3>Dataset Guidelines</h3>

        <ul>
          <li>Upload vibration measurement data in CSV format.</li>
          <li>Ensure the dataset contains valid numerical measurements.</li>
          <li>Include a sampling frequency or other acquisition details when available.</li>
          <li>Maximum supported file size is 20 MB.</li>
        </ul>
      </div>

    </div>
  )
}

export default Upload
