import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { apiPostJson, clearCsrfCache } from '../api.js';

export default function LoginPage({ onLogin, notify }) {
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setSubmitting(true);
    try {
      const data = await apiPostJson('/api/auth/login', { email, password });
      clearCsrfCache();
      onLogin(data.user);
      navigate('/dashboard');
    } catch (err) {
      notify('danger', err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="auth-card card shadow-sm mx-auto">
      <div className="card-body p-4 p-md-5">
        <h1 className="h3">Welcome to AirGuard</h1>
        <p className="text-secondary">Sign in to view your air quality dashboard.</p>
        <form onSubmit={handleSubmit}>
          <div className="mb-3">
            <label className="form-label" htmlFor="login-email">Email</label>
            <input
              className="form-control"
              id="login-email"
              type="email"
              maxLength={254}
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>
          <div className="mb-3">
            <label className="form-label" htmlFor="login-password">Password</label>
            <input
              className="form-control"
              id="login-password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>
          <button className="btn btn-success w-100" type="submit" disabled={submitting}>
            {submitting ? 'Signing in...' : 'Sign in'}
          </button>
        </form>
        <p className="mt-3 mb-0">
          New here? <Link to="/register">Create a citizen account</Link>
        </p>
      </div>
    </section>
  );
}
