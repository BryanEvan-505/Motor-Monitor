import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { VybrixProvider } from './context/VybrixContext'
import AppLayout from './components/layout/AppLayout'
import Overview from './pages/Overview'
import Upload from './pages/Upload'
import SignalAnalysis from './pages/SignalAnalysis'
import Ramanujan from './pages/Ramanujan'
import Anomalies from './pages/Anomalies'
import Reports from './pages/Reports'
import Settings from './pages/Settings'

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
