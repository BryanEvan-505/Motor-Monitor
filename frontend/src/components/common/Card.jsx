
function Card({ title, subtitle, children, className = '' }) {
  return (
    <section className={`ui-card ${className}`}>
      {title && (
        <div className="ui-card-header">
          <div>
            <h3>{title}</h3>
            {subtitle && <p>{subtitle}</p>}
          </div>
        </div>
      )}

      <div className="ui-card-body">
        {children}
      </div>
    </section>
  )
}

export default Card
