
import { NavLink } from 'react-router-dom'
import {
  LayoutDashboard,
  Upload,
  Activity,
  Waves,
  AlertTriangle,
  FileText,
  Settings
} from 'lucide-react'

const navigation = [
  {
    name: 'Overview',
    path: '/',
    icon: LayoutDashboard
  },
  {
    name: 'Dataset Upload',
    path: '/upload',
    icon: Upload
  },
  {
    name: 'Signal Analysis',
    path: '/signal-analysis',
    icon: Activity
  },
  {
    name: 'Ramanujan Analysis',
    path: '/ramanujan',
    icon: Waves
  },
  {
    name: 'Anomaly Monitoring',
    path: '/anomalies',
    icon: AlertTriangle
  },
  {
    name: 'Reports',
    path: '/reports',
    icon: FileText
  }
]

function Sidebar() {
  return (
    <aside className="sidebar">

      <div className="sidebar-brand">
        <h2>VYBRIX</h2>
        <span>INTELLIGENT MONITORING</span>
      </div>

      <div className="sidebar-section">
        <p className="sidebar-label">WORKSPACE</p>

        <nav className="sidebar-navigation">
          {navigation.map((item) => {
            const Icon = item.icon

            return (
              <NavLink
                key={item.path}
                to={item.path}
                end={item.path === '/'}
                className={({ isActive }) =>
                  `sidebar-link ${isActive ? 'active' : ''}`
                }
              >
                <Icon size={19} strokeWidth={1.8} />
                <span>{item.name}</span>
              </NavLink>
            )
          })}
        </nav>
      </div>

      <div className="sidebar-bottom">
        <NavLink to="/settings" className="sidebar-link">
          <Settings size={19} />
          <span>Settings</span>
        </NavLink>

        <div className="sidebar-version">
          VYBRIX · MOTOR ANALYTICS
        </div>
      </div>

    </aside>
  )
}

export default Sidebar
