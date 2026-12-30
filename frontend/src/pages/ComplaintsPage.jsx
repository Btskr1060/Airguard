import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { apiGet, apiPostForm, apiPostJson } from '../api.js';
import StationMap from '../components/StationMap.jsx';

const STATUSES = ['Pending', 'In Progress', 'Resolved'];

function statusBadgeClass(status) {
  if (status === 'Resolved') return 'text-bg-success';
  if (status === 'In Progress') return 'text-bg-warning';
  return 'text-bg-secondary';
}

function AdminUpdateForm({ complaint, onUpdated, notify }) {
  const [status, setStatus] = useState(complaint.status);
  const [actionTaken, setActionTaken] = useState(complaint.action_taken || '');
  const [saving, setSaving] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setSaving(true);
    try {
      const res = await apiPostJson(`/api/complaints/${complaint.complaint_id}/update`, {
        status,
        action_taken: actionTaken,
      });
      notify('success', res.message);
      onUpdated();
    } catch (err) {
      notify('danger', err.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <select
        className="form-select form-select-sm mb-2"
        value={status}
        onChange={(e) => setStatus(e.target.value)}
      >
        {STATUSES.map((s) => (
          <option key={s} value={s}>{s}</option>
        ))}
      </select>
      <textarea
        className="form-control form-control-sm mb-2"
        rows={2}
        maxLength={5000}
        placeholder="Remarks or action taken"
        value={actionTaken}
        onChange={(e) => setActionTaken(e.target.value)}
      />
      <button className="btn btn-sm btn-outline-success" type="submit" disabled={saving}>
        {saving ? 'Saving...' : 'Save update'}
      </button>
    </form>
  );
}

export default function ComplaintsPage({ notify }) {
  const [data, setData] = useState({
    complaints: [],
    map_points: [],
    is_admin: false,
    complaint_types: [],
  });
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const loadComplaints = useCallback(async () => {
    setLoading(true);
    try {
      const result = await apiGet('/api/complaints');
      setData(result);
    } catch (err) {
      notify('danger', err.message);
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    loadComplaints();
  }, [loadComplaints]);

  async function handleSubmit(event) {
    event.preventDefault();
    const form = event.target;
    const formData = new FormData(form);
    setSubmitting(true);
    try {
      const res = await apiPostForm('/api/complaints', formData);
      notify('success', res.message);
      form.reset();
      await loadComplaints();
    } catch (err) {
      notify('danger', err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <>
      <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-4">
        <div>
          <p className="eyebrow mb-1">CITIZEN REPORTING</p>
          <h1 className="h2 mb-0">{data.is_admin ? 'Complaint review' : 'My complaints'}</h1>
        </div>
        <Link className="btn btn-outline-success" to="/dashboard">
          Back to dashboard
        </Link>
      </div>

      <div className="row g-4">
        {!data.is_admin && (
          <div className="col-lg-5">
            <section className="card">
              <div className="card-body">
                <h2 className="h5">Submit a pollution complaint</h2>
                <p className="small text-secondary">
                  Reports are stored in AirGuard for review. They are not automatically sent to
                  government authorities.
                </p>
                <form onSubmit={handleSubmit}>
                  <div className="mb-3">
                    <label className="form-label" htmlFor="complaint_type">Issue type</label>
                    <select className="form-select" id="complaint_type" name="complaint_type" required defaultValue="">
                      <option value="">Select a type</option>
                      {data.complaint_types.map((item) => (
                        <option key={item} value={item}>{item}</option>
                      ))}
                    </select>
                  </div>
                  <div className="mb-3">
                    <label className="form-label" htmlFor="description">Description</label>
                    <textarea className="form-control" id="description" name="description" maxLength={5000} rows={4} required />
                  </div>
                  <div className="mb-3">
                    <label className="form-label" htmlFor="location">Location</label>
                    <input className="form-control" id="location" name="location" maxLength={150} placeholder="Address, neighborhood, or landmark" required />
                  </div>
                  <details className="mb-3">
                    <summary className="small">Add map coordinates (optional)</summary>
                    <div className="row mt-2">
                      <div className="col">
                        <label className="form-label" htmlFor="latitude">Latitude</label>
                        <input className="form-control" id="latitude" name="latitude" type="number" min="-90" max="90" step="any" />
                      </div>
                      <div className="col">
                        <label className="form-label" htmlFor="longitude">Longitude</label>
                        <input className="form-control" id="longitude" name="longitude" type="number" min="-180" max="180" step="any" />
                      </div>
                    </div>
                    <p className="form-text">Coordinates help place the report on the complaint map.</p>
                  </details>
                  <div className="mb-3">
                    <label className="form-label" htmlFor="photo">Photo (optional)</label>
                    <input className="form-control" id="photo" name="photo" type="file" accept="image/jpeg,image/png,image/webp" />
                    <div className="form-text">JPG, PNG, or WebP; maximum 5 MB.</div>
                  </div>
                  <button className="btn btn-success" type="submit" disabled={submitting}>
                    {submitting ? 'Submitting...' : 'Submit complaint'}
                  </button>
                </form>
              </div>
            </section>
          </div>
        )}

        <div className={data.is_admin ? 'col-12' : 'col-lg-7'}>
          {data.map_points.length > 0 && (
            <section className="card mb-4">
              <div className="card-body">
                <h2 className="h5">Reported locations</h2>
                <StationMap points={data.map_points} mode="complaints" ariaLabel="Map of complaint locations" />
              </div>
            </section>
          )}

          <section className="card">
            <div className="card-body">
              <h2 className="h5">{data.is_admin ? 'Recent reports' : 'Your report history'}</h2>
              {loading ? (
                <p className="text-secondary mb-0">Loading complaints...</p>
              ) : data.complaints.length > 0 ? (
                <div className="table-responsive">
                  <table className="table align-middle">
                    <thead>
                      <tr>
                        <th>Type / location</th>
                        <th>Submitted</th>
                        <th>Status</th>
                        {data.is_admin && (
                          <>
                            <th>Citizen</th>
                            <th>Review</th>
                          </>
                        )}
                      </tr>
                    </thead>
                    <tbody>
                      {data.complaints.map((c) => (
                        <tr key={c.complaint_id}>
                          <td>
                            <strong>{c.complaint_type}</strong>
                            <br />
                            <span className="text-secondary">{c.location}</span>
                            <details className="mt-1">
                              <summary className="small">Description</summary>
                              <p className="small mb-1">{c.description}</p>
                            </details>
                            {c.photo_path && (
                              <a className="small" href={`/complaints/photo/${encodeURIComponent(c.photo_path)}`} target="_blank" rel="noreferrer">
                                View attached photo
                              </a>
                            )}
                          </td>
                          <td className="text-nowrap">
                            {c.submitted_at ? String(c.submitted_at).replace('T', ' ').slice(0, 16) : ''}
                          </td>
                          <td>
                            <span className={`badge ${statusBadgeClass(c.status)}`}>{c.status}</span>
                            {c.action_taken && <div className="small mt-1">{c.action_taken}</div>}
                          </td>
                          {data.is_admin && (
                            <>
                              <td>
                                {c.citizen_name}
                                <br />
                                <span className="small text-secondary">{c.citizen_email}</span>
                              </td>
                              <td>
                                <AdminUpdateForm complaint={c} onUpdated={loadComplaints} notify={notify} />
                              </td>
                            </>
                          )}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="text-secondary mb-0">No complaints have been submitted yet.</p>
              )}
            </div>
          </section>
        </div>
      </div>
    </>
  );
}
