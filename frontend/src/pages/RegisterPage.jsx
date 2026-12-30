import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { apiPostJson } from '../api.js';

export default function RegisterPage({ notify }) {
  const navigate = useNavigate();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setSubmitting(true);
    try {
      const data = await apiPostJson('/api/auth/register', {
        full_name: fullName,
        email,
        password,
      });
      notify('success', data.message || 'Account created. You can sign in now.');
      navigate('/login');
    } catch (err) {
      notify('danger', err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="auth-card card shadow-sm mx-auto">
      <div className="card-body p-4 p-md-5">
        <h1 className="h3">Create a citizen account</h1>
        <p className="text-secondary">
          Register to monitor air quality observations, forecasts, and submit complaints.
        </p>
        <form onSubmit={handleSubmit}>
          <div className="mb-3">
            <label className="form-label" htmlFor="reg-name">Full name</label>
            <input
              className="form-control"
              id="reg-name"
              type="text"
              maxLength={100}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              required
            />
          </div>
          <div className="mb-3">
            <label className="form-label" htmlFor="reg-email">Email</label>
            <input
              className="form-control"
              id="reg-email"
              type="email"
              maxLength={100}
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>
          <div className="mb-3">
            <label className="form-label" htmlFor="reg-password">Password</label>
            <input
              className="form-control"
              id="reg-password"
              type="password"
              minLength={10}
              maxLength={128}
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
            <div className="form-text">Use 10 to 128 characters.</div>
          </div>
          <button className="btn btn-success w-100" type="submit" disabled={submitting}>
            {submitting ? 'Creating account...' : 'Create account'}
          </button>
        </form>
        <p className="mt-3 mb-0">
          Already registered? <Link to="/login">Sign in</Link>
        </p>
      </div>
    </section>
  );
}
