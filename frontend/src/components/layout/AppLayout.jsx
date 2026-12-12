import { Suspense } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { Activity, WifiOff, Loader2 } from 'lucide-react'
import Sidebar from './Sidebar'
import { useVybrix } from '../../hooks/useVybrix'

const pageTitles = {
  '/': 'Overview',
  '/upload': 'Dataset Upload',
  '/signal-analysis': 'Signal Analysis',
  '/ramanujan': 'Ramanujan Analysis',
  '/anomalies': 'Anomaly Monitoring',
  '/reports': 'Reports',
  '/settings': 'Settings'
}

function AppLayout() {
  const location = useLocation()
  const pageTitle = pageTitles[location.pathname] || 'VYBRIX'
  const { healthState } = useVybrix()

  const statusText =
    healthState.status === 'online'
      ? 'Backend Online'
      : healthState.status === 'checking'
        ? 'Checking Backend...'
        : 'Backend Offline'

  const StatusIcon =
    healthState.status === 'online'
      ? Activity
      : healthState.status === 'checking'
        ? Loader2
        : WifiOff

  return (
    <div className="app-layout">
      <Sidebar />

      <div className="main-area">
        <header className="topbar">
          <div>
            <h1>{pageTitle}</h1>
            <p>Experimental Bearing Vibration Anomaly Screening</p>
          </div>

          <div className={`system-status ${healthState.status}`}>
            <StatusIcon
              size={17}
              className={healthState.status === 'checking' ? 'spin' : undefined}
            />
            <span>{statusText}</span>
          </div>
        </header>

        <main className="page-content">
          <Suspense fallback={<div className="route-loading">Loading workspace view...</div>}>
            <Outlet />
          </Suspense>
        </main>
      </div>
    </div>
  )
}

export default AppLayout
