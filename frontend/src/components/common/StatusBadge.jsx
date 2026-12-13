import {
  CheckCircle2,
  AlertTriangle,
  XCircle,
  HelpCircle,
  Loader2
} from 'lucide-react'

const statusConfig = {
  healthy: {
    label: 'Healthy',
    icon: CheckCircle2
  },
  normal: {
    label: 'NORMAL',
    icon: CheckCircle2
  },
  detected: {
    label: 'DETECTED',
    icon: CheckCircle2
  },
  warning: {
    label: 'Warning',
    icon: AlertTriangle
  },
  inconclusive: {
    label: 'INCONCLUSIVE',
    icon: HelpCircle
  },
  unavailable: {
    label: 'UNAVAILABLE',
    icon: HelpCircle
  },
  insufficient: {
    label: 'Insufficient Data',
    icon: AlertTriangle
  },
  critical: {
    label: 'Critical',
    icon: XCircle
  },
  anomalous: {
    label: 'ANOMALOUS',
    icon: XCircle
  },
  offline: {
    label: 'Offline',
    icon: XCircle
  },
  checking: {
    label: 'Checking',
    icon: Loader2
  }
}

function StatusBadge({ status = 'healthy', label }) {
  const normalized = String(status || 'healthy').toLowerCase()
  const config = statusConfig[normalized] || statusConfig.healthy
  const Icon = config.icon

  return (
    <span className={`status-badge ${normalized}`}>
      <Icon size={14} className={normalized === 'checking' ? 'spin' : undefined} />
      {label || config.label}
    </span>
  )
}

export default StatusBadge
