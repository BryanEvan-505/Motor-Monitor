
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import AppLayout from './components/layout/AppLayout'
import './App.css'

function PagePlaceholder({ title, description }) {
  return (
    <div className="placeholder-page">
      <h2>{title}</h2>
      <p>{description}</p>
    </div>
  )
}

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<AppLayout />}>

          <Route
            index
            element={
              <PagePlaceholder
                title="Welcome to VYBRIX"
                description="Your motor condition monitoring workspace."
              />
            }
          />

          <Route
            path="upload"
            element={
              <PagePlaceholder
                title="Dataset Upload"
                description="Upload and configure your vibration datasets."
              />
            }
          />

          <Route
            path="signal-analysis"
            element={
              <PagePlaceholder
                title="Signal Analysis"
                description="Explore vibration signals and their characteristics."
              />
            }
          />

          <Route
            path="ramanujan"
            element={
              <PagePlaceholder
                title="Ramanujan Analysis"
                description="Explore periodic signal structures using Ramanujan mathematics."
              />
            }
          />

          <Route
            path="anomalies"
            element={
              <PagePlaceholder
                title="Anomaly Monitoring"
                description="Review detected anomalies and signal deviations."
              />
            }
          />

          <Route
            path="reports"
            element={
              <PagePlaceholder
                title="Reports"
                description="View and export your analysis reports."
              />
            }
          />

          <Route
            path="settings"
            element={
              <PagePlaceholder
                title="Settings"
                description="Configure your VYBRIX application."
              />
            }
          />

        </Route>
      </Routes>
    </BrowserRouter>
  )
}

export default App
