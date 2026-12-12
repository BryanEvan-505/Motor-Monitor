
import { Activity, AlertTriangle, Database, CheckCircle2 } from 'lucide-react'
import Card from '../components/common/Card'
import StatusBadge from '../components/common/StatusBadge'

const demoMetrics = [
  {
    title: 'Total Analyses',
    value: '24',
    description: 'Demonstration count',
    icon: Database
  },
  {
    title: 'Healthy Recordings',
    value: '18',
    description: 'Demonstration count',
    icon: CheckCircle2
  },
  {
    title: 'Anomalies Detected',
    value: '6',
    description: 'Demonstration count',
    icon: AlertTriangle
  },
  {
    title: 'Active Monitoring',
    value: '01',
    description: 'Demo motor profile',
    icon: Activity
  }
]

function Overview() {
  return (
    <div className="overview-page">

      <div className="overview-heading">
        <div>
          <h2>Welcome to VYBRIX</h2>
          <p>
            Your intelligent motor condition monitoring workspace.
          </p>
        </div>

        <span className="demo-label">DEMO DATA</span>
      </div>

      <div className="metrics-grid">
        {demoMetrics.map((metric) => {
          const Icon = metric.icon

          return (
            <Card key={metric.title}>
              <div className="metric-card">
                <div className="metric-top">
                  <span>{metric.title}</span>
                  <Icon size={20} />
                </div>

                <h3>{metric.value}</h3>

                <p>{metric.description}</p>
              </div>
            </Card>
          )
        })}
      </div>

      <div className="overview-grid">

        <Card
          title="Motor Condition"
          subtitle="Demonstration motor profile"
        >
          <div className="condition-content">
            <div>
              <span className="condition-name">Motor 001</span>
              <p>Bearing condition assessment</p>
            </div>

            <StatusBadge status="healthy" />
          </div>

          <p className="demo-note">
            Illustrative status only. No real motor data has been analysed.
          </p>
        </Card>

        <Card
          title="Recent Alerts"
          subtitle="Demonstration alert summary"
        >
          <div className="alert-empty">
            <CheckCircle2 size={22} />
            <p>No active demo alerts.</p>
          </div>
        </Card>

      </div>

    </div>
  )
}

export default Overview
