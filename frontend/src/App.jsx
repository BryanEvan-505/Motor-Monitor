import { lazy } from 'react'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { VybrixProvider } from './context/VybrixContext'
import AppLayout from './components/layout/AppLayout'
import Overview from './pages/Overview'

const Upload = lazy(() => import('./pages/Upload'))
const SignalAnalysis = lazy(() => import('./pages/SignalAnalysis'))
const Ramanujan = lazy(() => import('./pages/Ramanujan'))
const Anomalies = lazy(() => import('./pages/Anomalies'))
const Reports = lazy(() => import('./pages/Reports'))
const Settings = lazy(() => import('./pages/Settings'))

function App() {
  return (
    <VybrixProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<AppLayout />}>
            <Route path="/" element={<Overview />} />
            <Route path="/upload" element={<Upload />} />
            <Route path="/signal-analysis" element={<SignalAnalysis />} />
            <Route path="/ramanujan" element={<Ramanujan />} />
            <Route path="/anomalies" element={<Anomalies />} />
            <Route path="/reports" element={<Reports />} />
            <Route path="/settings" element={<Settings />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </VybrixProvider>
  )
}

export default App
