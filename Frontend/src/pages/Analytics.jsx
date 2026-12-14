import analytics from '../data/analytics.json'
import ClassBadge from '../components/ClassBadge.jsx'

const money = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 0,
})
const number = new Intl.NumberFormat('en-US')

function percent(share) {
  return `${(share * 100).toFixed(1)}%`
}

function compactMoney(value) {
  if (value === 0) return '$0'
  if (value >= 1_000_000) return `$${(value / 1_000_000).toFixed(value % 1_000_000 ? 1 : 0)}M`
  return `$${Math.round(value / 1000)}k`
}

export default function Analytics() {
  const { rows, zipcodes, price, price_per_sqft, classes, price_histogram, zipcode_top } = analytics
  const largestBin = Math.max(...price_histogram.map((bin) => bin.count))

  return (
    <section className="page-section page-analytics">
      <div className="container">
        <header className="screen-intro analytics-intro">
          <h1>Class distribution.</h1>
          <p className="lead">
            The four price classes over the {number.format(rows)} cleaned sales, and the data behind
            them.
          </p>
        </header>

        <dl className="analytics-kpis">
          <div className="analytics-kpi">
            <dt>Sales</dt>
            <dd>{number.format(rows)}</dd>
          </div>
          <div className="analytics-kpi">
            <dt>Median price</dt>
            <dd>{money.format(price.median)}</dd>
          </div>
          <div className="analytics-kpi">
            <dt>Median price per sq ft</dt>
            <dd>{money.format(price_per_sqft.median)}</dd>
          </div>
          <div className="analytics-kpi">
            <dt>Zip codes</dt>
            <dd>{number.format(zipcodes)}</dd>
          </div>
        </dl>

        <div className="analytics-grid">
          <section className="proof-sheet analytics-card" aria-labelledby="class-distribution-title">
            <div className="proof-sheet__head">
              <h2 id="class-distribution-title">Class distribution</h2>
              <span className="proof-sheet__readout">{classes.length} classes</span>
            </div>
            <ul className="analytics-class-list">
              {classes.map((item) => (
                <li key={item.id}>
                  <div className="analytics-class-head">
                    <ClassBadge classId={item.id} />
                    <span className="analytics-value">
                      {number.format(item.count)} · {percent(item.share)}
                    </span>
                  </div>
                  <div className="analytics-bar-track" aria-hidden="true">
                    <span className="analytics-bar" style={{ width: `${item.share * 100}%` }} />
                  </div>
                  <p className="analytics-meta">
                    Median {money.format(item.median_price)} · {money.format(item.median_price_per_sqft)} per sq ft
                  </p>
                </li>
              ))}
            </ul>
            <p className="analytics-note">
              Classes are defined by the asking price per square foot compared with the median of
              comparable homes (same zip code and size band), with thresholds at 0.85, 1.15 and 1.4.
            </p>
          </section>

          <section className="proof-sheet analytics-card" aria-labelledby="price-distribution-title">
            <div className="proof-sheet__head">
              <h2 id="price-distribution-title">Asking prices</h2>
              <span className="proof-sheet__readout">USD</span>
            </div>
            <ul className="analytics-histogram">
              {price_histogram.map((bin) => (
                <li key={bin.from}>
                  <span className="analytics-histogram__label">
                    {compactMoney(bin.from)}–{compactMoney(bin.to)}
                  </span>
                  <span className="analytics-bar-track" aria-hidden="true">
                    <span
                      className="analytics-bar"
                      style={{ width: `${(bin.count / largestBin) * 100}%` }}
                    />
                  </span>
                  <span className="analytics-value">{number.format(bin.count)}</span>
                </li>
              ))}
            </ul>
            <p className="analytics-note">
              Median {money.format(price.median)} · mean {money.format(price.mean)} · range{' '}
              {money.format(price.min)} to {money.format(price.max)}.
            </p>
          </section>

          <section className="proof-sheet analytics-card" aria-labelledby="zipcode-title">
            <div className="proof-sheet__head">
              <h2 id="zipcode-title">Busiest zip codes</h2>
              <span className="proof-sheet__readout">Top {zipcode_top.length}</span>
            </div>
            <table className="analytics-table">
              <thead>
                <tr>
                  <th scope="col">Zip code</th>
                  <th scope="col">Sales</th>
                  <th scope="col">Median price</th>
                  <th scope="col">Median $/sq ft</th>
                </tr>
              </thead>
              <tbody>
                {zipcode_top.map((row) => (
                  <tr key={row.zipcode}>
                    <th scope="row">{row.zipcode}</th>
                    <td>{number.format(row.count)}</td>
                    <td>{money.format(row.median_price)}</td>
                    <td>{money.format(row.median_price_per_sqft)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>

          <section className="proof-sheet analytics-card" aria-labelledby="analytics-method-title">
            <div className="proof-sheet__head">
              <h2 id="analytics-method-title">About these figures</h2>
              <span className="proof-sheet__readout">{analytics.source.clean.split('/').pop()}</span>
            </div>
            <div className="analytics-copy">
              <p>
                Counts come from the cleaned dataset and the target built in M2. The dashboard is
                static: it is generated by <code>scripts/build_analytics.py</code>, so the page needs
                neither the model nor a running server.
              </p>
              <p>
                The class is derived from the price, the living area and the zip code, which are also
                model inputs. A high accuracy therefore measures how well a model recovers this rule,
                not the true value of a property.
              </p>
              <p>
                Renovated homes ({percent(analytics.renovated_share)}) and waterfront properties (
                {percent(analytics.waterfront_share)}) are rare, but the class rule ignores quality:
                85% of waterfront homes are labelled “Too over priced”.
              </p>
            </div>
          </section>
        </div>
      </div>
    </section>
  )
}
