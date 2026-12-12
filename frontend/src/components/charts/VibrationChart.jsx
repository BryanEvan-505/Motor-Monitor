import { Suspense, lazy } from 'react'

const Plot = lazy(() => import('./PlotlyChartInner'))

function VibrationChart({
  data,
  layout = {},
  height = 360
}) {
  const mergedLayout = {
    autosize: true,
    height,
    margin: {
      l: 65,
      r: 25,
      t: 24,
      b: 55
    },
    paper_bgcolor: 'transparent',
    plot_bgcolor: 'transparent',
    font: {
      color: '#C5CEC7',
      family: 'Inter, "Segoe UI", Arial, sans-serif',
      size: 12
    },
    hoverlabel: {
      bgcolor: '#273338',
      bordercolor: '#618764',
      font: { color: '#FFFFFF', size: 12 }
    },
    legend: {
      orientation: 'h',
      yanchor: 'bottom',
      y: 1.02,
      xanchor: 'right',
      x: 1,
      font: { color: '#C5CEC7', size: 11 }
    },
    ...layout,
    xaxis: {
      gridcolor: '#2B5748',
      zerolinecolor: '#2B5748',
      linecolor: '#2B5748',
      ...layout.xaxis
    },
    yaxis: {
      gridcolor: '#2B5748',
      zerolinecolor: '#2B5748',
      linecolor: '#2B5748',
      ...layout.yaxis
    }
  }

  return (
    <div className="chart-container" style={{ minHeight: `${height}px` }}>
      <Suspense
        fallback={
          <div className="chart-loading" style={{ height: `${height}px` }}>
            Loading chart visualization...
          </div>
        }
      >
        <Plot
          data={data}
          layout={mergedLayout}
          config={{
            responsive: true,
            displaylogo: false,
            modeBarButtonsToRemove: ['lasso2d', 'select2d']
          }}
          useResizeHandler
          style={{
            width: '100%',
            height: `${height}px`
          }}
        />
      </Suspense>
    </div>
  )
}

export default VibrationChart
