export default function About() {
  return (
    <section className="page-section page-about">
      <div className="container">
        <header className="screen-intro">
          <h1>About this classification tool.</h1>
          <p className="lead">Housing records in. Price-relevance classes out.</p>
        </header>
        <div className="info-copy info-copy--measure">
          <p>
            The interface supports one-property entry and CSV file uploads. It returns a class ID and name,
            plus probabilities when available.
          </p>
          <div className="status-line">
            <p>
              Predictions come from the deployed SVM (RBF) model served by the project’s Flask API. When the
              server cannot be reached, the form reports an error instead of showing a simulated answer.
            </p>
          </div>
        </div>
      </div>
    </section>
  )
}
