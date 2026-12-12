
import { CheckCircle2, AlertTriangle, XCircle } from 'lucide-react'

const statusConfig = {
  healthy: {
    label: 'Healthy',
    icon: CheckCircle2
  },
  warning: {
    label: 'Warning',
    icon: AlertTriangle
  },
  critical: {
    label: 'Critical',
    icon: XCircle
  }
}

function StatusBadge({ status = 'healthy', label }) {
  const config = statusConfig[status] || statusConfig.healthy
  const Icon = config.icon

  return (
    <span className={`status-badge ${status}`}>
      <Icon size={14} />
      {label || config.label}
    </span>
  )
}

export default StatusBadge
