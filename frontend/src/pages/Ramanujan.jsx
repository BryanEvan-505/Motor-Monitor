import { Link } from 'react-router-dom'
import { Waves, Info } from 'lucide-react'
import Card from '../components/common/Card'
import Button from '../components/common/Button'
import PageHeader from '../components/common/PageHeader'
import StatusBadge from '../components/common/StatusBadge'

function Ramanujan() {
  return (
    <div className="ramanujan-page">
      <PageHeader
        title="Ramanujan Analysis"
        description="Integer-periodicity and Ramanujan subspace feature exploration."
      />

      <div className="disclaimer-banner">
        <Info size={18} />
        <p>
          <strong>Planned / Backend Not Connected:</strong> Ramanujan
          periodicity transforms are not currently exposed by the VYBRIX v1
          FastAPI endpoints defined in <code>docs/API_CONTRACT.md</code>.
        </p>
      </div>

      <div className="overview-grid">
        <Card
          title="Current Spectral Capabilities"
          subtitle="Active frequency-domain pipeline on the FastAPI backend"
        >
          <div className="placeholder-card-content">
            <StatusBadge status="healthy" label="FFT Pipeline Active" />
            <p>
              VYBRIX currently performs Hann-windowed Fast Fourier Transform
              (FFT) analysis, peak detection, dominant peak amplitude, and
              spectral centroid extraction via <code>POST /analyze</code>.
            </p>
            <Link to="/signal-analysis">
              <Button variant="primary">Open FFT Signal Analysis</Button>
            </Link>
          </div>
        </Card>

        <Card
          title="Ramanujan Periodicity Module"
          subtitle="Experimental roadmap placeholder"
        >
          <div className="placeholder-card-content">
            <StatusBadge status="inconclusive" label="Not Yet Implemented" />
            <p>
              To avoid fabricating results in the browser, this page does not
              simulate Ramanujan dictionary scores. Once a backend{' '}
              <code>/ramanujan</code> endpoint is added to the API contract,
              periodicity spectrum plots can be connected here.
            </p>
            <div className="placeholder-feature-tag">
              <Waves size={16} />
              <span>Awaiting backend endpoint specification</span>
            </div>
          </div>
        </Card>
      </div>
    </div>
  )
}

export default Ramanujan
