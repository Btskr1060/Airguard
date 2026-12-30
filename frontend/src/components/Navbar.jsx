import React from 'react';
import { Link } from 'react-router-dom';

export default function Navbar({ user, onLogout }) {
  return (
    <nav className="navbar navbar-expand-lg navbar-dark bg-success">
      <div className="container">
        <Link className="navbar-brand fw-semibold" to={user ? '/dashboard' : '/login'}>
          AirGuard 2.0
        </Link>
        {user && (
          <div className="d-flex flex-wrap align-items-center gap-3 text-white">
            <Link className="text-white text-decoration-none" to="/data-view">
              Observations
            </Link>
            <Link className="text-white text-decoration-none" to="/forecast-view">
              Forecast
            </Link>
            <Link className="text-white text-decoration-none" to="/complaints-view">
              {user.role === 'admin' ? 'Review complaints' : 'My complaints'}
            </Link>
            <span className="small opacity-75">{user.full_name}</span>
            <button type="button" className="btn btn-outline-light btn-sm" onClick={onLogout}>
              Sign out
            </button>
          </div>
        )}
      </div>
    </nav>
  );
}
