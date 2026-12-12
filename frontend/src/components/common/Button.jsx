
import { Loader2 } from 'lucide-react'

function Button({
  children,
  variant = 'primary',
  disabled = false,
  loading = false,
  onClick,
  type = 'button'
}) {
  return (
    <button
      type={type}
      className={`ui-button ${variant}`}
      disabled={disabled || loading}
      onClick={onClick}
    >
      {loading && <Loader2 size={16} className="spin" />}
      {children}
    </button>
  )
}

export default Button
