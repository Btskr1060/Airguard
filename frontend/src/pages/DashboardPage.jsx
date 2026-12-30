import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiGet } from '../api.js';

function formatTimestamp(iso) {
  if (!iso) return 'Unknown';
  const date = new Date(iso.endsWith('Z') ? iso : `${iso}Z`);
  return Number.isNaN(date.getTime()) ? iso : `${iso.replace('T', ' ').slice(0, 16)} UTC`;
}

export default function DashboardPage({ user, notify }) {
  const [latest, setLatest] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    apiGet('/api/dashboard')
      .then((data) => {
        if (active) setLatest(data.latest || []);
      })
      .catch((err) => {
        if (active) notify('danger', err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [notify]);

  return (
    <>
      <div className="d-flex flex-wrap justify-content-between align-items-center mb-4">
        <div>
          <p className="eyebrow mb-1">AIR QUALITY, MADE CLEAR</p>
          <h1 className="h2 mb-1">Hello, {user.full_name}</h1>
          <p className="text-secondary mb-0">Readings include source and observation time.</p>
        </div>
        <span className="badge text-bg-light border">
          Role: {user.role ? user.role.charAt(0).toUpperCase() + user.role.slice(1) : 'Citizen'}
        </span>
      </div>

      <div className="row g-3 mb-4">
        <div className="col-md-6">
          <section className="card h-100">
            <div className="card-body">
              <h2 className="h5">Air quality observations</h2>
              <p className="text-secondary">
                The most recent stored values by location. A source labeled as a forecast or sample
                is not a real-time station measurement.
              </p>
              <Link to="/data-view" className="btn btn-success btn-sm">
                Browse observations and charts
              </Link>
            </div>
          </section>
        </div>
        <div className="col-md-6">
          <section className="card h-100">
            <div className="card-body">
              <h2 className="h5">Forecast</h2>
              <p className="text-secondary">
                Generate 24-hour PM2.5 estimates from stored history and Open-Meteo weather data
                when enough records are available.
              </p>
              <Link to="/forecast-view" className="btn btn-outline-success btn-sm">
                View forecast tools
              </Link>
            </div>
          </section>
        </div>
      </div>

      <section className="card">
        <div className="card-body">
          <h2 className="h5">Latest available readings</h2>
          {loading ? (
            <p className="text-secondary mb-0">Loading latest readings...</p>
          ) : latest.length > 0 ? (
            <div className="table-responsive">
              <table className="table align-middle">
                <thead>
                  <tr>
                    <th>Location</th>
                    <th>PM2.5</th>
                    <th>PM10</th>
                    <th>Source</th>
                    <th>Recorded</th>
                  </tr>
                </thead>
                <tbody>
                  {latest.map((row) => (
                    <tr key={`${row.location}-${row.source}-${row.recorded_at}`}>
                      <td>{row.location}</td>
                      <td>{Number(row.pm25).toFixed(1)} μg/m³</td>
                      <td>{row.pm10 !== null && row.pm10 !== undefined ? `${Number(row.pm10).toFixed(1)} μg/m³` : 'Unavailable'}</td>
                      <td>{row.source}</td>
                      <td>{formatTimestamp(row.recorded_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="empty-state">
              <h3 className="h6">No readings have been collected yet</h3>
              <p className="text-secondary mb-0">
                Connect an authorized source in settings or enter historical data before creating a
                forecast. No sample values are shown as live.
              </p>
            </div>
          )}
        </div>
      </section>
    </>
  );
}
