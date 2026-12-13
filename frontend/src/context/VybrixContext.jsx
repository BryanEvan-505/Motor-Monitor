import {
  useCallback,
  useEffect,
  useState
} from 'react'
import { VybrixContext } from '../hooks/useVybrix'
import {
  getApiBaseUrl,
  getBaseline,
  getHealth
} from '../services/api'

export function VybrixProvider({ children }) {
  const [apiBaseUrl, setApiBaseUrlState] = useState(() => getApiBaseUrl())

  const [healthState, setHealthState] = useState({
    status: 'checking', // 'checking' | 'online' | 'offline'
    info: null,
    error: null
  })

  const [baselineState, setBaselineState] = useState({
    loading: true,
    exists: false,
    baseline: null,
    // Holds extra fields returned by POST /baseline/create (features, reference_quality, segments_used)
    createdDetails: null,
    error: null
  })

  const [analysisHistory, setAnalysisHistory] = useState([])
  const [selectedAnalysisId, setSelectedAnalysisId] = useState(null)

  const refreshHealth = useCallback(async () => {
    setHealthState((prev) => ({ ...prev, status: 'checking', error: null }))
    try {
      const data = await getHealth()
      setHealthState({
        status: 'online',
        info: data,
        error: null
      })
      return data
    } catch (error) {
      setHealthState({
        status: 'offline',
        info: null,
        error
      })
      return null
    }
  }, [])

  const refreshBaseline = useCallback(async () => {
    setBaselineState((prev) => ({ ...prev, loading: true, error: null }))
    try {
      const data = await getBaseline()
      setBaselineState((prev) => {
        const sameId =
          data.baseline_exists &&
          prev.createdDetails &&
          prev.createdDetails.baseline_id === data.baseline?.baseline_id

        return {
          loading: false,
          exists: Boolean(data.baseline_exists),
          baseline: data.baseline || null,
          createdDetails: sameId ? prev.createdDetails : null,
          error: null
        }
      })
      return data
    } catch (error) {
      setBaselineState((prev) => ({
        ...prev,
        loading: false,
        error
      }))
      return null
    }
  }, [])

  const recordBaselineCreated = useCallback((createdBaseline) => {
    setBaselineState({
      loading: false,
      exists: true,
      baseline: {
        baseline_id: createdBaseline.baseline_id,
        schema_version: createdBaseline.schema_version,
        recordings_used: createdBaseline.recordings_used,
        segments_used: createdBaseline.segments_used,
        reference_quality: createdBaseline.reference_quality,
        signal_column: createdBaseline.signal_column,
        sampling_frequency: createdBaseline.sampling_frequency,
        capabilities: createdBaseline.capabilities || null,
        created_at: createdBaseline.created_at
      },
      createdDetails: createdBaseline,
      error: null
    })
  }, [])

  const recordAnalysisResult = useCallback((analysisResponse, waveformPoints) => {
    const entry = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      analyzedAt: new Date().toISOString(),
      result: analysisResponse,
      waveformPoints: waveformPoints || []
    }

    setAnalysisHistory((prev) => [entry, ...prev])
    setSelectedAnalysisId(entry.id)
    return entry
  }, [])

  const refreshAll = useCallback(async () => {
    setApiBaseUrlState(getApiBaseUrl())
    await Promise.all([refreshHealth(), refreshBaseline()])
  }, [refreshHealth, refreshBaseline])

  useEffect(() => {
    refreshAll()
  }, [refreshAll])

  const latestAnalysis =
    analysisHistory.find((entry) => entry.id === selectedAnalysisId) ||
    analysisHistory[0] ||
    null

  const value = {
    apiBaseUrl,
    healthState,
    baselineState,
    analysisHistory,
    latestAnalysis,
    selectedAnalysisId,
    setSelectedAnalysisId,
    refreshHealth,
    refreshBaseline,
    refreshAll,
    recordBaselineCreated,
    recordAnalysisResult
  }

  return (
    <VybrixContext.Provider value={value}>
      {children}
    </VybrixContext.Provider>
  )
}
