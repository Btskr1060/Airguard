import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { apiGet, apiPostForm, apiPostJson } from '../api.js';
import LineChart from '../components/LineChart.jsx';
import StationMap from '../components/StationMap.jsx';

export default function DataPage({ notify }) {
  const [data, setData] = useState({
    locations: [],
    selected: '',
    history: [],
    chart_rows: [],
    points: [],
    is_admin: false,
  });
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const fileInputRef = useRef(null);

  const loadData = useCallback(async (location = '') => {
    setLoading(true);
    try {
      const query = location ? `?location=${encodeURIComponent(location)}` : '';
      const result = await apiGet(`/api/data${query}`);
      setData(result);
    } catch (err) {
      notify('danger', err.message);
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function handleRefresh() {
    setBusy(true);
    try {
      const res = await apiPostJson('/api/data/refresh', {});
      notify('success', res.message);
      await loadData(data.selected);
    } catch (err) {
      notify('warning', err.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleCsvImport(event) {
    event.preventDefault();
    const file = fileInputRef.current?.files?.[0];
    if (!file) {
      notify('danger', 'Choose a CPCB CSV export.');
      return;
    }
    const formData = new FormData();
    formData.append('file', file);
    setBusy(true);
    try {
      const res = await apiPostForm('/api/data/import-cpcb-csv', formData);
      notify('success', res.message);
      event.target.reset();
      await loadData(data.selected);
    } catch (err) {
      notify('danger', err.message);
    } finally {
      setBusy(false);
    }
  }

  const chartLabels = useMemo(
    () => data.chart_rows.map((r) => new Date(r.recorded_at).toLocaleString()),
    [data.chart_rows]
  );
  const chartDatasets = useMemo(
    () => [
      {
        label: 'PM2.5 (μg/m³)',
        data: data.chart_rows.map((r) => r.pm25),
        borderColor: '#16845b',
        backgroundColor: 'rgba(22,132,91,.12)',
        fill: true,
        tension: 0.2,
        pointRadius: 1,
      },
    ],
    [data.chart_rows]
  );

  return (
    <>
      <div className="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-4">
        <div>
          <p className="eyebrow mb-1">OBSERVATIONS</p>
          <h1 className="h2 mb-0">Air quality monitoring</h1>
        </div>
        {data.is_admin && (
          <button
            type="button"
            className="btn btn-success"
            disabled={busy}
            onClick={handleRefresh}
          >
            {busy ? 'Refreshing...' : 'Refresh OpenAQ + weather'}
          </button>
        )}
      </div>

      <div className="alert alert-info">
        Each value below includes its source and timestamp. OpenAQ readings are provider
        observations. Open-Meteo supplies historical weather features when available; it does not
        turn an air reading into a real-time measurement.
      </div>

      {data.is_admin && (
        <section className="card mb-3">
          <div className="card-body">
            <h2 className="h6">Import a CPCB CSV export</h2>
            <p className="small text-secondary">
              Use the header format in <code>database/cpcb_import_template.csv</code>. The import
              retains timestamps and labels rows “CPCB CSV”.
            </p>
            <form onSubmit={handleCsvImport} className="d-flex gap-2">
              <input
                ref={fileInputRef}
                className="form-control"
                type="file"
                name="file"
                accept=".csv,text/csv"
                required
              />
              <button className="btn btn-outline-success text-nowrap" type="submit" disabled={busy}>
                Import CSV
              </button>
            </form>
          </div>
        </section>
      )}

      {data.locations.length > 0 && (
        <form
          className="row g-2 align-items-end mb-3"
          onSubmit={(e) => {
            e.preventDefault();
            loadData(data.selected);
          }}
        >
          <div className="col-md-5">
            <label className="form-label" htmlFor="data-location">Location</label>
            <select
              className="form-select"
              id="data-location"
              value={data.selected}
              onChange={(e) => loadData(e.target.value)}
            >
              {data.locations.map((name) => (
                <option key={name} value={name}>{name}</option>
              ))}
            </select>
          </div>
          <div className="col-auto">
            <button className="btn btn-outline-success" type="submit">Show location</button>
          </div>
        </form>
      )}

      {data.points.length > 0 && (
        <section className="card mb-4">
          <div className="card-body">
            <h2 className="h5">Monitoring locations</h2>
            <StationMap points={data.points} mode="stations" ariaLabel="Map of monitoring station readings" />
          </div>
        </section>
      )}

      {loading ? (
        <p className="text-secondary">Loading observations...</p>
      ) : data.history.length > 0 ? (
        <>
          <section className="card mb-4">
            <div className="card-body">
              <h2 className="h5">PM2.5 history · {data.selected}</h2>
              <LineChart labels={chartLabels} datasets={chartDatasets} ariaLabel="PM2.5 history chart" />
            </div>
          </section>

          <section className="card">
            <div className="card-body">
              <h2 className="h5">Recorded values</h2>
              <div className="table-responsive">
                <table className="table table-sm align-middle">
                  <thead>
                    <tr>
                      <th>Time (UTC)</th>
                      <th>PM2.5</th>
                      <th>PM10</th>
                      <th>Temperature</th>
                      <th>Humidity</th>
                      <th>Wind</th>
                      <th>Source</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.history.map((row) => (
                      <tr key={`${row.location}-${row.source}-${row.recorded_at}`}>
                        <td className="text-nowrap">{String(row.recorded_at).replace('T', ' ').slice(0, 16)}</td>
                        <td>{Number(row.pm25).toFixed(1)} μg/m³</td>
                        <td>{row.pm10 !== null && row.pm10 !== undefined ? `${Number(row.pm10).toFixed(1)} μg/m³` : 'Unavailable'}</td>
                        <td>{row.temperature !== null && row.temperature !== undefined ? `${Number(row.temperature).toFixed(1)} °C` : 'Unavailable'}</td>
                        <td>{row.humidity !== null && row.humidity !== undefined ? `${Number(row.humidity).toFixed(0)}%` : 'Unavailable'}</td>
                        <td>{row.wind_speed !== null && row.wind_speed !== undefined ? `${Number(row.wind_speed).toFixed(1)} km/h` : 'Unavailable'}</td>
                        <td>{row.source}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </section>
        </>
      ) : (
        <section className="card">
          <div className="card-body">
            <h2 className="h5">No recorded values yet</h2>
            <p className="text-secondary mb-0">
              An administrator can configure an OpenAQ API key and location IDs in <code>.env</code>,
              then refresh the data. The dashboard will not invent readings.
            </p>
          </div>
        </section>
      )}
    </>
  );
}
