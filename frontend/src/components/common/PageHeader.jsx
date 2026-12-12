
function PageHeader({ title, description, action }) {
  return (
    <div className="page-heading">
      <div className="page-heading-text">
        <h2>{title}</h2>
        {description && <p>{description}</p>}
      </div>

      {action && (
        <div className="page-heading-action">
          {action}
        </div>
      )}
    </div>
  )
}

export default PageHeader
