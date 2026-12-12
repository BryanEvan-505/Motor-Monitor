//import './App.css'

import { BrowserRouter, Routes, Route } from 'react-router-dom'
import AppLayout from './components/layout/AppLayout'
import PageHeader from './components/common/PageHeader'
import Card from './components/common/Card'
import StatusBadge from './components/common/StatusBadge'
import Button from './components/common/Button'
import Overview from './pages/Overview'
import Upload from './pages/Upload'


function PagePlaceholder({ title, description }) {
  return (
    <div className="placeholder-page">
      <PageHeader
        title={title}
        description={description}
      />

      <div className="placeholder-grid">
        <Card
          title="Motor 001"
          subtitle="Bearing condition overview"
        >
          <div className="placeholder-card-content">
            <StatusBadge status="healthy" />
            <p>
              Vibration analysis is within the healthy baseline.
            </p>
            <Button
              onClick={() => alert('Opening motor analysis...')}
            >
              View Analysis
            </Button>
          </div>
        </Card>

        <Card
          title="System Status"
          subtitle="Frontend environment"
        >
          <div className="placeholder-card-content">
            <StatusBadge
              status="healthy"
              label="System Online"
            />
            <p>
              VYBRIX frontend components are running successfully.
            </p>
          </div>
        </Card>
      </div>
    </div>
  )
}



function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>

          <Route path="/" element={<Overview />} />

          <Route
            path="/upload"
            element={<Upload />}
          />

          <Route
            path="/signal-analysis"
            element={
              <PagePlaceholder
                title="Signal Analysis"
                description="Explore vibration signals and their characteristics."
              />
            }
          />

          <Route
            path="/ramanujan"
            element={
              <PagePlaceholder
                title="Ramanujan Analysis"
                description="Explore periodicity and Ramanujan energy features."
              />
            }
          />

          <Route
            path="/anomalies"
            element={
              <PagePlaceholder
                title="Anomaly Monitoring"
                description="Review detected deviations from healthy behaviour."
              />
            }
          />

          <Route
            path="/reports"
            element={
              <PagePlaceholder
                title="Reports"
                description="Review and export analysis reports."
              />
            }
          />

          <Route
            path="/settings"
            element={
              <PagePlaceholder
                title="Settings"
                description="Application preferences and configuration."
              />
            }
          />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}

export default App
