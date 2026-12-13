import Papa from 'papaparse'

export const MAX_CSV_BYTES = 20 * 1024 * 1024
export const MIN_SIGNAL_SAMPLES = 16

export function formatNumber(value, decimals = 4) {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    return '—'
  }
  if (Math.abs(value) >= 1000) {
    return value.toLocaleString(undefined, { maximumFractionDigits: 2 })
  }
  return value.toFixed(decimals)
}

export function formatTimestamp(isoString) {
  if (!isoString) return '—'
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return isoString
  return date.toLocaleString()
}

export function formatFileSize(bytes) {
  if (typeof bytes !== 'number' || !Number.isFinite(bytes)) return '—'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

export function formatFeatureName(featureKey) {
  const labels = {
    rms: 'RMS',
    standard_deviation: 'Standard Deviation',
    mean: 'Mean',
    peak_amplitude: 'Peak Amplitude',
    peak_to_peak: 'Peak-to-Peak Amplitude',
    crest_factor: 'Crest Factor',
    dominant_peak_amplitude: 'Dominant Peak Amplitude',
    spectral_centroid: 'Spectral Centroid',
    rpt_periodic_energy_ratio: 'RPT Periodic Energy Ratio',
    rpt_dimension_normalized_entropy: 'RPT Dimension-Normalized Entropy',
    rpt_dominant_energy_ratio: 'RPT Dominant Energy Ratio',
    rpt_dominant_frequency_hz: 'RPT Dominant Frequency (Hz)'
  }
  return (
    labels[featureKey] ||
    String(featureKey)
      .replace(/_/g, ' ')
      .replace(/\b\w/g, (c) => c.toUpperCase())
  )
}

export function formatGroupName(groupKey) {
  const labels = {
    time_domain: 'Time-Domain',
    frequency_domain: 'FFT Frequency',
    ramanujan: 'Ramanujan RPT'
  }
  return labels[groupKey] || formatFeatureName(groupKey)
}

export function formatPercent(ratio, decimals = 1) {
  if (typeof ratio !== 'number' || !Number.isFinite(ratio)) {
    return '—'
  }
  return `${(ratio * 100).toFixed(decimals)}%`
}

export function extractWaveformPoints(dataset, signalColumn, frequency, maxPoints = 5000) {
  if (!dataset || !signalColumn || !Number.isFinite(frequency) || frequency <= 0) {
    return []
  }

  const points = []
  const rows = dataset.rows || []

  for (let i = 0; i < rows.length && points.length < maxPoints; i += 1) {
    const amplitude = rows[i]?.[signalColumn]
    if (typeof amplitude === 'number' && Number.isFinite(amplitude)) {
      points.push({
        time: i / frequency,
        amplitude
      })
    }
  }
  return points
}

export function parseCsvFile(selectedFile) {
  return new Promise((resolve, reject) => {
    if (!selectedFile) {
      reject(new Error('No file selected.'))
      return
    }

    if (!selectedFile.name.toLowerCase().endsWith('.csv')) {
      reject(new Error(`"${selectedFile.name}" is not a CSV file.`))
      return
    }

    if (selectedFile.size > MAX_CSV_BYTES) {
      reject(new Error(`"${selectedFile.name}" exceeds the 20 MB size limit.`))
      return
    }

    if (selectedFile.size === 0) {
      reject(new Error(`"${selectedFile.name}" is empty.`))
      return
    }

    Papa.parse(selectedFile, {
      header: true,
      skipEmptyLines: 'greedy',
      dynamicTyping: true,
      complete: (results) => {
        const fields = results.meta.fields || []
        const rows = results.data || []

        if (fields.length === 0 || rows.length === 0) {
          reject(new Error(`"${selectedFile.name}" must contain headers and data rows.`))
          return
        }

        // Single-column CSVs have no delimiter character, so PapaParse emits
        // UndetectableDelimiter while still parsing the single column cleanly.
        const formattingErrors = (results.errors || []).filter(
          (err) => !(err.code === 'UndetectableDelimiter' && fields.length === 1)
        )

        if (formattingErrors.length > 0) {
          reject(new Error(`"${selectedFile.name}" contains CSV formatting errors.`))
          return
        }

        const numericFields = fields.filter((field) => {
          let finiteCount = 0
          for (let i = 0; i < rows.length; i += 1) {
            const val = rows[i]?.[field]
            if (typeof val === 'number' && Number.isFinite(val)) {
              finiteCount += 1
            }
          }
          return finiteCount > 0
        })

        if (numericFields.length === 0) {
          reject(
            new Error(`"${selectedFile.name}" contains no valid numeric measurement columns.`)
          )
          return
        }

        resolve({
          file: selectedFile,
          fields,
          rows,
          totalRows: rows.length,
          numericFields
        })
      },
      error: () => {
        reject(new Error(`Unable to read "${selectedFile.name}".`))
      }
    })
  })
}

export function countValidSamples(dataset, column) {
  if (!dataset || !column) return 0
  let count = 0
  for (let i = 0; i < dataset.rows.length; i += 1) {
    const val = dataset.rows[i]?.[column]
    if (typeof val === 'number' && Number.isFinite(val)) {
      count += 1
    }
  }
  return count
}
