import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiGet, apiPostJson } from '../api.js';
import LineChart from '../components/LineChart.jsx';

export default function ForecastPage({ notify }) {
  const [data, setData] = useState({
    locations: [],
    selected: '',
    linear: [],
    forest: [],
    linear_peak: null,
    linear_advisory: null,
    forest_peak: null,
    forest_advisory: null,
  });
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);

  const loadForecast = useCallback(async (location = '') => {
    setLoading(true);
    try {
      const query = location ? `?location=${encodeURIComponent(location)}` : '';
      const result = await apiGet(`/api/forecast${query}`);
      setData(result);
    } catch (err) {
      notify('danger', err.message);
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    loadForecast();
  }, [loadForecast]);

  async function handleGenerate(event) {
    event.preventDefault();
    if (!data.selected) return;
    setGenerating(true);
    try {
      const result = await apiPostJson('/api/forecast', { location: data.selected });
      setData(result);
      (result.messages || []).forEach((msg) => notify(msg.category || 'info', msg.text));
    } catch (err) {
      notify('warning', err.message);
    } finally {
      setGenerating(false);
    }
  }

  const hasForecast = data.linear.length > 0 || data.forest.length > 0;
  const chartLabels = useMemo(() => {
    const base = data.linear.length > 0 ? data.linear : data.forest;
    return base.map((r) => new Date(r.prediction_for).toLocaleString());
  }, [data.linear, data.forest]);

  const chartDatasets = useMemo(
    () => [
      {
        label: 'Linear Regression',
        data: data.linear.map((r) => r.predicted_pm25),
        borderColor: '#16845b',
        tension: 0.2,
      },
      {
        label: 'Random Forest',
        data: data.forest.map((r) => r.predicted_pm25),
        borderColor: '#2878a4',
        tension: 0.2,
      },
    ],
    [data.linear, data.forest]
  );

  return (
    <>
      <div className="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-4">
        <div>
          <p className="eyebrow mb-1">MODEL ESTIMATES</p>
          <h1 className="h2 mb-0">Next 24 hours</h1>
        </div>
        <Link className="btn btn-outline-success" to="/data-view">
          View source data
        </Link>
      </div>

      <div className="alert alert-warning">
        Forecast estimates are not observations or official warnings. The supplied Random Forest
        uses its saved trained model. Linear Regression is trained from local history when at least
        50 hourly readings have matching weather values. Advisories are general guidance, not
        regulatory categories or medical advice.
      </div>

      {data.locations.length > 0 && (
        <form className="card mb-4" onSubmit={handleGenerate}>
          <div className="card-body d-flex flex-wrap gap-2 align-items-end">
            <div>
              <label className="form-label" htmlFor="forecast-location">Location</label>
              <select
                className="form-select"
                id="forecast-location"
                value={data.selected}
                onChange={(e) => loadForecast(e.target.value)}
              >
                {data.locations.map((name) => (
                  <option key={name} value={name}>{name}</option>
                ))}
              </select>
            </div>
            <button className="btn btn-success" type="submit" disabled={generating}>
              {generating ? 'Generating...' : 'Forecast next 24 hours'}
            </button>
          </div>
        </form>
      )}

      {loading ? (
        <p className="text-secondary">Loading forecast...</p>
      ) : hasForecast ? (
        <>
          <section className="card mb-4">
            <div className="card-body">
              <h2 className="h5">PM2.5 forecast · {data.selected}</h2>
              <LineChart
                labels={chartLabels}
                datasets={chartDatasets}
                ariaLabel="24 hour PM2.5 model estimates"
              />
              <div className="small text-secondary mt-2">
                The Random Forest comes from the supplied saved model. Linear Regression is trained
                from stored history. The chart compares estimates and does not claim either model
                has been validated as more accurate.
              </div>
            </div>
          </section>

          <div className="row g-3">
            {[
              {
                label: 'Linear Regression',
                rows: data.linear,
                peak: data.linear_peak,
                advice: data.linear_advisory,
              },
              {
                label: 'Random Forest',
                rows: data.forest,
                peak: data.forest_peak,
                advice: data.forest_advisory,
              },
            ].map(({ label, rows, peak, advice }) => (
              <div className="col-lg-6" key={label}>
                <section className="card h-100">
                  <div className="card-body">
                    <h2 className="h5">{label}</h2>
                    {rows.length > 0 ? (
                      <>
                        <p><strong>Peak estimate:</strong> {Number(peak).toFixed(1)} μg/m³</p>
                        <p className="mb-0">{advice}</p>
                        <p className="small text-secondary mt-2 mb-0">
                          Generated {rows[0].generated_at ? `${String(rows[0].generated_at).replace('T', ' ').slice(0, 16)} UTC` : ''}
                        </p>
                      </>
                    ) : (
                      <p className="text-secondary mb-0">No output for this model yet.</p>
                    )}
                  </div>
                </section>
              </div>
            ))}
          </div>
        </>
      ) : (
        <section className="card">
          <div className="card-body">
            <h2 className="h5">No forecast has been generated</h2>
            <p className="text-secondary mb-0">
              Collect timestamped air data and weather history, then choose a location to train both
              models. The app will explain if there is not enough history.
            </p>
          </div>
        </section>
      )}
    </>
  );
}
