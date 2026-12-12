import axios from 'axios'

const DEFAULT_API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

const STORAGE_KEY = 'vybrix_api_base_url'

export function normalizeBaseUrl(url) {
  if (!url || typeof url !== 'string') {
    return DEFAULT_API_BASE_URL
  }
  const trimmed = url.trim().replace(/\/+$/, '')
  return trimmed || DEFAULT_API_BASE_URL
}

export function getApiBaseUrl() {
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY)
    return normalizeBaseUrl(saved || DEFAULT_API_BASE_URL)
  } catch {
    return normalizeBaseUrl(DEFAULT_API_BASE_URL)
  }
}

export function setApiBaseUrl(url) {
  const normalized = normalizeBaseUrl(url)
  try {
    window.localStorage.setItem(STORAGE_KEY, normalized)
  } catch {
    // Ignore storage quota / privacy mode errors
  }
  return normalized
}

export function resetApiBaseUrl() {
  try {
    window.localStorage.removeItem(STORAGE_KEY)
  } catch {
    // Ignore storage errors
  }
  return normalizeBaseUrl(DEFAULT_API_BASE_URL)
}

export function getDefaultApiBaseUrl() {
  return normalizeBaseUrl(DEFAULT_API_BASE_URL)
}

const apiClient = axios.create({
  timeout: 60000
})

export function normalizeApiError(error) {
  if (!error) {
    return {
      code: 'UNKNOWN_ERROR',
      status: null,
      message: 'An unexpected error occurred.'
    }
  }

  if (!error.response) {
    const baseUrl = getApiBaseUrl()
    return {
      code: 'NETWORK_ERROR',
      status: null,
      message:
        `Unable to connect to the VYBRIX backend at ${baseUrl}. ` +
        'Confirm the FastAPI server is running and CORS allows this origin.'
    }
  }

  const { status, data } = error.response

  if (data && data.success === false && data.error) {
    return {
      code: data.error.code || 'API_ERROR',
      status,
      message: data.error.message || 'The backend rejected the request.'
    }
  }

  if (data && typeof data.detail === 'string') {
    return {
      code: status === 404 ? 'ENDPOINT_NOT_FOUND' : 'API_ERROR',
      status,
      message:
        status === 404
          ? `${data.detail} (Ensure the backend branch with /baseline and /analyze endpoints is running.)`
          : data.detail
    }
  }

  if (Array.isArray(data?.detail) && data.detail.length > 0) {
    return {
      code: 'INVALID_INPUT',
      status,
      message: data.detail[0]?.msg || 'Invalid request input.'
    }
  }

  return {
    code: 'INTERNAL_ERROR',
    status,
    message: `Backend returned HTTP ${status}.`
  }
}

async function request(config) {
  try {
    const response = await apiClient.request({
      baseURL: getApiBaseUrl(),
      ...config
    })
    return response.data
  } catch (error) {
    throw normalizeApiError(error)
  }
}

export function getRootInfo() {
  return request({
    method: 'GET',
    url: '/'
  })
}

export function getHealth() {
  return request({
    method: 'GET',
    url: '/health'
  })
}

export function getBaseline() {
  return request({
    method: 'GET',
    url: '/baseline'
  })
}

export function createBaseline({ files, signalColumn, samplingFrequency }) {
  const formData = new FormData()
  files.forEach((file) => {
    formData.append('files', file)
  })
  formData.append('signal_column', signalColumn)
  formData.append('sampling_frequency', String(samplingFrequency))

  return request({
    method: 'POST',
    url: '/baseline/create',
    data: formData
  })
}

export function analyzeRecording({ file, signalColumn, samplingFrequency }) {
  const formData = new FormData()
  formData.append('file', file)
  formData.append('signal_column', signalColumn)
  formData.append('sampling_frequency', String(samplingFrequency))

  return request({
    method: 'POST',
    url: '/analyze',
    data: formData
  })
}
