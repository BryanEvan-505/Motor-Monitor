import { useState } from 'react'
import { CheckCircle2, AlertCircle, RotateCcw, Server } from 'lucide-react'
import Card from '../components/common/Card'
import Button from '../components/common/Button'
import PageHeader from '../components/common/PageHeader'
import StatusBadge from '../components/common/StatusBadge'
import { useVybrix } from '../hooks/useVybrix'
import {
  getDefaultApiBaseUrl,
  getRootInfo,
  resetApiBaseUrl,
  setApiBaseUrl
} from '../services/api'

function Settings() {
  const { apiBaseUrl, healthState, baselineState, refreshAll } = useVybrix()
  const [urlInput, setUrlInput] = useState(apiBaseUrl)
  const [testing, setTesting] = useState(false)
  const [testFeedback, setTestFeedback] = useState(null)

  const handleSaveAndTest = async (event) => {
    event.preventDefault()
    setTestFeedback(null)
    setTesting(true)

    const saved = setApiBaseUrl(urlInput)
    setUrlInput(saved)

    try {
      await refreshAll()
      const rootInfo = await getRootInfo()
      setTestFeedback({
        type: 'success',
        message: `Connected to ${saved}: ${rootInfo.message || 'API online'}.`
      })
    } catch (err) {
      setTestFeedback({
        type: 'error',
        message: err.message || `Could not reach backend at ${saved}.`
      })
    } finally {
      setTesting(false)
    }
  }

  const handleReset = async () => {
    const defaultUrl = resetApiBaseUrl()
    setUrlInput(defaultUrl)
    setTestFeedback(null)
    await refreshAll()
  }

  return (
    <div className="settings-page">
      <PageHeader
        title="Settings"
        description="Configure backend API connectivity and inspect VYBRIX v1 MVP constraints."
      />

      <div className="overview-grid">
        <Card
          title="Backend Connection"
          subtitle="FastAPI server URL used by all Axios requests"
        >
          <form className="settings-form" onSubmit={handleSaveAndTest}>
            <div className="configuration-field">
              <label htmlFor="api-base-url">Backend Base URL</label>
              <input
                id="api-base-url"
                type="url"
                placeholder="http://localhost:8000"
                value={urlInput}
                onChange={(event) => setUrlInput(event.target.value)}
                required
              />
              <span>
                Default development URL: {getDefaultApiBaseUrl()}
              </span>
            </div>

            <div className="settings-actions">
              <Button type="button" variant="secondary" onClick={handleReset}>
                <RotateCcw size={15} />
                Reset Default
              </Button>
              <Button type="submit" variant="primary" loading={testing}>
                <Server size={15} />
                Save &amp; Test Connection
              </Button>
            </div>
          </form>

          {testFeedback && (
            <div
              className={`inline-alert ${
                testFeedback.type === 'success' ? 'success' : 'error'
              }`}
            >
              {testFeedback.type === 'success' ? (
                <CheckCircle2 size={16} />
              ) : (
                <AlertCircle size={16} />
              )}
              <span>{testFeedback.message}</span>
            </div>
          )}
        </Card>

        <Card
          title="API &amp; Baseline Diagnostics"
          subtitle="Current connection state and MVP limitations"
        >
          <div className="baseline-status-header">
            <div className="baseline-status-title">
              <span>FastAPI Health</span>
            </div>
            <StatusBadge
              status={healthState.status === 'online' ? 'healthy' : healthState.status}
              label={
                healthState.status === 'online'
                  ? 'Healthy'
                  : healthState.status === 'checking'
                    ? 'Checking'
                    : 'Offline'
              }
            />
          </div>

          <div className="baseline-meta-grid">
            <div className="baseline-meta-item">
              <span>Active Endpoint URL</span>
              <strong>{apiBaseUrl}</strong>
            </div>
            <div className="baseline-meta-item">
              <span>API Version</span>
              <strong>{healthState.info?.version || '—'}</strong>
            </div>
            <div className="baseline-meta-item">
              <span>Baseline Status</span>
              <strong>
                {baselineState.error
                  ? 'Error'
                  : baselineState.exists
                    ? 'Active'
                    : 'None'}
              </strong>
            </div>
            <div className="baseline-meta-item">
              <span>Max CSV Upload</span>
              <strong>20 MB / file</strong>
            </div>
          </div>

          <div className="upload-guidelines settings-limits">
            <h3>VYBRIX v1 MVP Limitations</h3>
            <ul>
              <li>One active healthy baseline persisted locally on the backend.</li>
              <li>Minimum 16 valid numeric samples per CSV recording.</li>
              <li>Experimental robust z-score threshold: 3.5 (not clinically/industrially certified).</li>
              <li>Baseline and test recordings must share compatible sampling frequencies and measurement units.</li>
            </ul>
          </div>
        </Card>
      </div>
    </div>
  )
}

export default Settings
