import React, { useCallback, useEffect, useState } from 'react';
import { Navigate, Route, Routes, useNavigate } from 'react-router-dom';
import { apiGet, apiPostJson, clearCsrfCache } from './api.js';
import Navbar from './components/Navbar.jsx';
import LoginPage from './pages/LoginPage.jsx';
import RegisterPage from './pages/RegisterPage.jsx';
import DashboardPage from './pages/DashboardPage.jsx';
import DataPage from './pages/DataPage.jsx';
import ForecastPage from './pages/ForecastPage.jsx';
import ComplaintsPage from './pages/ComplaintsPage.jsx';

export default function App() {
  const navigate = useNavigate();
  const [user, setUser] = useState(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [alert, setAlert] = useState(null);

  const notify = useCallback((category, text) => {
    setAlert({ category, text });
  }, []);

  useEffect(() => {
    let active = true;
    apiGet('/api/me')
      .then((data) => {
        if (active) setUser(data.authenticated ? data.user : null);
      })
      .catch(() => {
        if (active) setUser(null);
      })
      .finally(() => {
        if (active) setCheckingAuth(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleLogout() {
    try {
      await apiPostJson('/api/auth/logout', {});
    } catch {
      // Clear local session state regardless of server error.
    }
    clearCsrfCache();
    setUser(null);
    notify('success', 'You have signed out.');
    navigate('/login');
  }

  function RequireAuth({ children }) {
    if (checkingAuth) {
      return <p className="text-secondary">Checking session...</p>;
    }
    if (!user) {
      return <Navigate to="/login" replace />;
    }
    return children;
  }

  return (
    <>
      <Navbar user={user} onLogout={handleLogout} />
      <main className="container py-4">
        {alert && (
          <div className={`alert alert-${alert.category} d-flex justify-content-between align-items-center`} role="alert">
            <span>{alert.text}</span>
            <button
              type="button"
              className="btn-close"
              aria-label="Close"
              onClick={() => setAlert(null)}
            />
          </div>
        )}

        <Routes>
          <Route path="/" element={<Navigate to={user ? '/dashboard' : '/login'} replace />} />
          <Route
            path="/login"
            element={user ? <Navigate to="/dashboard" replace /> : <LoginPage onLogin={setUser} notify={notify} />}
          />
          <Route
            path="/register"
            element={user ? <Navigate to="/dashboard" replace /> : <RegisterPage notify={notify} />}
          />
          <Route
            path="/dashboard"
            element={(
              <RequireAuth>
                <DashboardPage user={user} notify={notify} />
              </RequireAuth>
            )}
          />
          <Route
            path="/data-view"
            element={(
              <RequireAuth>
                <DataPage notify={notify} />
              </RequireAuth>
            )}
          />
          <Route
            path="/forecast-view"
            element={(
              <RequireAuth>
                <ForecastPage notify={notify} />
              </RequireAuth>
            )}
          />
          <Route
            path="/complaints-view"
            element={(
              <RequireAuth>
                <ComplaintsPage notify={notify} />
              </RequireAuth>
            )}
          />
          <Route path="*" element={<Navigate to={user ? '/dashboard' : '/login'} replace />} />
        </Routes>
      </main>
      <footer className="container pb-4 small text-secondary">
        Weather data: Open-Meteo. Map tiles: &copy; OpenStreetMap contributors. AirGuard forecasts
        and advisories are estimates.
      </footer>
    </>
  );
}
