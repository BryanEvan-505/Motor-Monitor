
import { Outlet, useLocation } from 'react-router-dom'
import { Activity } from 'lucide-react'
import Sidebar from './Sidebar'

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

  return (
    <div className="app-layout">
      <Sidebar />

      <div className="main-area">
        <header className="topbar">
          <div>
            <h1>{pageTitle}</h1>
            <p>Motor Condition Monitoring System</p>
          </div>

          <div className="system-status">
            <Activity size={17} />
            <span>System Online</span>
          </div>
        </header>

        <main className="page-content">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

export default AppLayout
